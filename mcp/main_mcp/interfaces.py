"""The interfaces of the server, each with an ID: how many UARTs and JTAGs are there, real (HIL) or virtual (MOCK), and who uses one?

They come from the settings and from each channel of the USB, so nobody writes them down. A test with "mock" makes its own while it runs.
"""

import functools
import ipaddress
import re
import subprocess
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

from mcp.server.mcpserver.exceptions import ToolError

from main_mcp.config import DeviceEntry, is_board
from sub_mcp.equipment.port_users import usb_places
from sub_mcp.equipment.usb import UsbChannel, read_channels

HIL, MOCK, MISSING = "HIL", "MOCK", "missing"
BOARD, EQUIPMENT = "Target Board", "Equipment"  # the MCP that it belongs to
NETWORK = "network "
NOT_IN_SETTINGS = "not in the settings"
SIMULATED = ("UART", "USB", "JTAG", "SPI", "I2C", "MDIO", "GPIO", "FIFO", "NETWORK", "FTDI", "DIGILENT", "SALEAE")  # what a test with "mock" pretends to have


@dataclass
class Interface:
    id: str  # IF-<TA: target board, EQ: equipment, or MO: mock>-<kind>-<board without BD-, or instrument with its channel>-<USB ID>, such as IF-TA-UART-ESP32-0403:6010
    kind: str  # UART, JTAG, or MAC (network) of a board; also SPI, I2C, or FIFO of an FTDI chip that is an instrument, and FTDI for a channel that can do several
    mode: str  # HIL: a real one, MOCK: that of a virtual board
    owner: str  # BOARD: the UART or JTAG of a board; EQUIPMENT: a channel that tests or measures; "" if it is not in the settings
    device: str  # it is reserved with this board or instrument
    place: str  # its channel on the USB, such as "USB 1-3:1.0, 10c4:ea60, ttyUSB2"
    status: str = "idle"  # that of its device: "idle", "pipeline", "busy", or "missing"
    used_by: list[str] = field(default_factory=list)
    usb_id: str = ""  # the end of the ID, for a network its name in ifconfig, such as "eth0"; Linux does not know it any more when the cable is gone
    last_place: str = ""  # where it was, if it has died

    def name(self) -> str:
        """Return the ID without the USB ID. It is always the same, also while the cable is gone."""
        return self.id.removesuffix(f"-{self.usb_id}") if self.usb_id else self.id


@functools.lru_cache
def _address(ssh: str) -> str:
    """Return the address of a board: an entry of ~/.ssh/config can have another name."""
    try:
        done = subprocess.run(["ssh", "-G", "--", ssh], stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=5)
    except (OSError, subprocess.TimeoutExpired):
        return ""
    return next((line.split()[1] for line in done.stdout.splitlines() if line.startswith("hostname ")), "")


def network_of(ssh: str) -> str:
    """Return through which network interface of this server a board is reached, such as "network eth0". Its MAC and IP address stay private."""
    address = _address(ssh)
    try:
        ipaddress.ip_address(address)  # a name would have to be looked up, which can take long
        done = subprocess.run(["ip", "-o", "route", "get", address], stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=5)
    except (ValueError, OSError, subprocess.TimeoutExpired):
        return "SSH"
    found = re.search(r" dev (\S+)", done.stdout)
    return f"{NETWORK}{found[1]}" if found else ""


def read_interfaces(devices: dict[str, DeviceEntry]) -> list[Interface]:
    """Return those of the settings, and then every serial port of the USB that is not in the settings."""
    found, probes, seen, channels = [], set(), set(), read_channels()

    def add(kind: str, mode: str, device: str, place: object, channel: str = "") -> None:
        name = "-".join(filter(None, (device.removeprefix("BD-"), channel)))
        short, owner = ("TA", BOARD) if is_board(devices[device]) else ("EQ", EQUIPMENT)
        short = "MO" if mode == MOCK else short
        usb_id = place.id if isinstance(place, UsbChannel) else place.removeprefix(NETWORK) if isinstance(place, str) and place.startswith(NETWORK) else ""
        found.append(Interface("-".join(filter(None, ("IF", short, kind, name, usb_id))), kind, mode, owner, device, str(place or ""), "idle" if place else MISSING, usb_id=usb_id))
        seen.add(place)

    def channel_of(entry: DeviceEntry, letter: str) -> UsbChannel | None:
        places = [place.removeprefix("usb/") for place in usb_places(entry)]
        return next((one for one in channels if one.device in places and one.number == "ABCD".find(letter)), None)

    for name, entry in devices.items():
        if not is_board(entry):
            continue
        if entry.target:
            add("UART", MOCK, name, entry.target)
        elif entry.serial:
            port = Path(entry.serial)
            add("UART", HIL, name, next((one for one in channels if one.port == port.resolve().name), None) or (port.resolve() if port.exists() else None))
        if entry.openocd:
            chips = [(other, letter) for other in entry.equipments if other in devices for letter, functions in devices[other].channels.items() if functions == ["jtag"]]
            probes.update(chips[:1])  # this channel is the JTAG of the board, so it is counted only once
            add("JTAG", HIL, name, channel_of(devices[chips[0][0]], chips[0][1]) if chips else "the debug probe of its OpenOCD file")
        if entry.ssh:
            add("MAC", HIL, name, network_of(entry.ssh))
    for name, entry in devices.items():
        for letter, functions in entry.channels.items():
            place = channel_of(entry, letter)
            if functions and (name, letter) not in probes and (not place or place not in seen):  # else it is the UART of a board, and is shown there
                add(functions[0].upper() if len(functions) == 1 else "FTDI", HIL, name, place, letter)
    for name, entry in devices.items():
        if is_board(entry) or entry.channels:
            continue
        own = [channel for channel in channels if f"usb/{channel.device}" in usb_places(entry)]
        for channel in [one for one in own if one.port] or own[:1]:  # the Wi-Fi sniffer is a serial port itself; a Digilent has none, and is one interface
            if channel not in seen:
                add("USB", HIL, name, channel)
        if (entry.digilent or entry.usb_id) and not own:
            add("USB", HIL, name, None)
    for channel in channels:
        if channel.port and channel not in seen:
            found.append(Interface(f"IF-NEW-UART-{channel.port}-{channel.id}", "UART", HIL, "", NOT_IN_SETTINGS, str(channel), usb_id=channel.id))
    return found


def interface_of_mock(test_id: str) -> list[Interface]:
    """Return the simulated interface of a test that runs with "mock". Each test has its own, so it can be in use only once."""
    kind = test_id.split("-")[1] if test_id.count("-") > 1 else ""
    return [Interface(f"IF-MO-{kind}-{test_id.removesuffix('-*')}", kind, MOCK, EQUIPMENT, test_id, "simulated", "busy")] if kind in SIMULATED else []


def describe_channels(entry: DeviceEntry, interfaces: list[Interface]) -> str:
    """Return how many channels an FTDI chip has, how many are free, and what the others are. Other adapters have one, which is its interface."""
    places = usb_places(entry) if entry.channels else []
    channels = [one for one in read_channels() if f"usb/{one.device}" in places]
    uses = {place.place: place.name() for place in interfaces if place.place}
    names = [(letter, uses.get(str(one), "free")) for letter, one in zip("ABCD", sorted(channels, key=lambda one: one.number))]
    return f"{len(names)} in all, {sum(use == 'free' for _, use in names)} free: " + ", ".join(f"{letter} {use}" for letter, use in names) if names else ""


def device_of(name: str, devices: dict[str, DeviceEntry]) -> str:
    """Return the board or instrument of an IF_ID. It is reserved as a whole: JTAG stops the processor, so the UART would be silent."""
    known = [one for one in read_interfaces(devices) if one.device != NOT_IN_SETTINGS]
    for one in known:
        if name in (one.id, one.name()):  # the USB ID can be left out
            return one.device
    raise ToolError(f"There is no interface {name!r}. There are: {', '.join(one.id for one in known)}")


def count_interfaces(interfaces: list[Interface]) -> str:
    """Return for example "UART 3 HIL (1 in use), 1 MOCK; JTAG 1 HIL"."""
    number = Counter((entry.kind, entry.mode) for entry in interfaces)
    used = Counter((entry.kind, entry.mode) for entry in interfaces if entry.status in ("pipeline", "busy"))
    kinds = dict.fromkeys(entry.kind for entry in interfaces)
    return "; ".join(f"{kind} " + ", ".join(f"{number[kind, mode]} {mode}" + (f" ({used[kind, mode]} in use)" if used[kind, mode] else "") for mode in (HIL, MOCK) if number[kind, mode]) for kind in kinds)
