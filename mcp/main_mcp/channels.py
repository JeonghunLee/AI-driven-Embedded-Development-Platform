"""The channels of the server, each with a name: how many UARTs and JTAGs are there, real (HIL) or virtual (MOCK), and who uses one?

They come from the settings and from each channel of the USB, so nobody writes them down. A test with "mock" makes its own while it runs.
"""

import copy
import functools
import ipaddress
import re
import subprocess
from collections import Counter
from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass, field, replace
from pathlib import Path

from mcp.server.mcpserver.exceptions import ToolError

from main_mcp.board_channels import CHIP_CHANNEL, USB, bare
from main_mcp.config import DeviceEntry, is_board
from sub_mcp.equipment.port_users import usb_places
from sub_mcp.equipment.usb import UsbChannel, read_channels

HIL, MOCK = "HIL", "MOCK"
BUSY, MISSING, NEW = "busy", "missing", "new"  # phases: one job uses it, so nobody else can; its hardware is gone; it was just registered or connected again, and its Sub MCP takes it
BOARD, EQUIPMENT = "Target Board", "Equipment"  # the MCP that it belongs to
NETWORK = "network "
SIMULATED = ("UART", "USB", "JTAG", "SPI", "I2C", "MDIO", "GPIO", "FIFO", "NETWORK", "FTDI", "DIGILENT", "SALEAE")  # what a test with "mock" pretends to have


_seen: ContextVar[list | None] = ContextVar("channels of one list", default=None)


@contextmanager
def look_once() -> Iterator[None]:
    """Inside, the USB is read once for all. Only for a list of many jobs: a job that starts always looks again."""
    token = _seen.set([])
    try:
        yield
    finally:
        _seen.reset(token)


@dataclass
class Channel:
    id: str  # IF-<TA: target board, EQ: equipment, or MO: mock>-<kind>-<board without BD-, or instrument>-<USB ID>-<channel of its chip>, such as IF-TA-UART-ESP32-0403:6010-B
    kind: str  # UART, JTAG, or MAC (network) of a board; also SPI, I2C, or FIFO of an FTDI chip that is an instrument, and FTDI for a channel that can do several
    mode: str  # HIL: a real one, MOCK: that of a virtual board
    owner: str  # BOARD: the UART or JTAG of a board; EQUIPMENT: a channel that tests or measures
    device: str  # it is reserved with this board or instrument
    place: str  # its channel on the USB, such as "USB 1-3:1.0, 10c4:ea60, ttyUSB2"
    phase: str = "idle"  # its state: "idle", "busy", "new", or "missing"
    used_by: list[str] = field(default_factory=list)
    usb_id: str = ""  # the end of the ID, for a network its name in ifconfig, such as "eth0"; Linux does not know it any more when the cable is gone
    last_place: str = ""  # where it was, if it has died

    def name(self) -> str:
        """Return the ID without the USB ID. It is always the same, also while the cable is gone."""
        return self.id.replace(f"-{self.usb_id}", "", 1) if self.usb_id else self.id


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


def all_channels(devices: dict[str, DeviceEntry]) -> list[Channel]:
    """Return those of the settings. A port that is connected, but not in the settings, is no channel: get_usb_adapters shows it."""
    if (seen := _seen.get()) is None:
        return _look(devices)
    if not seen:
        seen.append(_look(devices))
    return copy.deepcopy(seen[0])


def _look(devices: dict[str, DeviceEntry]) -> list[Channel]:
    found, probes, seen, channels = [], set(), set(), read_channels()

    def add_named(name: str, device: str, place: object) -> None:
        """Add a channel with its name from add_channels. The same USB ID twice gets its place too, never a serial number: the names are public."""
        mock, usb_id = devices[device].mock, ""
        if isinstance(place, UsbChannel) and name.endswith(USB):
            twice = len({one.device for one in channels if one.id == place.id}) > 1
            usb_id = f"{place.id}@{place.device}" if twice else place.id
        full = f"{bare(name)}-{usb_id}" if usb_id else bare(name)
        found.append(Channel(full, name.split("-")[2], MOCK if mock else HIL, EQUIPMENT, device, "simulated" if mock else str(place or ""), "idle" if place or mock else MISSING, usb_id=usb_id))

    def add(kind: str, mode: str, device: str, place: object, letter: str = "") -> None:
        """letter is the one of the settings. For a board it comes from the USB, because the settings name only its port."""
        short, owner = ("TA", BOARD) if is_board(devices[device]) else ("EQ", EQUIPMENT)
        usb_id, end = "", letter
        if isinstance(place, UsbChannel):
            several = sum(one.device == place.device for one in channels) > 1 and place.id.startswith("0403:")
            usb_id = place.id if letter or not several else f"{place.id}-{'ABCD'[place.number]}"
        elif isinstance(place, str) and place.startswith(NETWORK):
            usb_id = place.removeprefix(NETWORK)
        name = "-".join(filter(None, ("IF", "MO" if mode == MOCK else short, kind, device.removeprefix("BD-"), usb_id, end)))
        found.append(Channel(name, kind, mode, owner, device, str(place or ""), "idle" if place else MISSING, usb_id=usb_id))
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
            own = next((one for one in entry.add_channels if (chip := CHIP_CHANNEL.fullmatch(bare(one))) and chip[2] == letter), "")
            if own and (name, letter) not in probes:
                add_named(own, name, place)
                seen.add(place)
            elif functions and (name, letter) not in probes and (not place or place not in seen):  # else it is the UART of a board, and is shown there
                add(functions[0].upper() if len(functions) == 1 else "FTDI", HIL, name, place, letter)
    for name, entry in devices.items():
        if is_board(entry) or entry.channels:
            continue
        own = [channel for channel in channels if f"usb/{channel.device}" in usb_places(entry)]
        if entry.add_channels:  # one instrument with several functions, such as the oscilloscope and the generator of a Digilent
            port = Path(entry.scpi).resolve().name if (entry.scpi or "").startswith("/") else ""
            place = next((one for one in channels if port and one.port == port), None) or next((one for one in own if one.port), own[0] if own else None)
            if not place and entry.usb_id and (found_at := usb_places(entry)):  # without a serial port, such as a Saleae
                place = UsbChannel(found_at[0].removeprefix("usb/"), 0, entry.usb_id, "")
            for one in entry.add_channels:
                add_named(one, name, place or ("network" if entry.scpi and not port or entry.logic2 and not entry.usb_id else None))
            continue
        for channel in [one for one in own if one.port] or own[:1]:  # the Wi-Fi sniffer is a serial port itself; a Digilent has none, and is one interface
            if channel not in seen:
                add("USB", HIL, name, channel)
        if (entry.digilent or entry.usb_id) and not own:
            add("USB", HIL, name, None)
    return found


def channel_of_mock(test_id: str) -> list[Channel]:
    """Return the simulated channel of a test that runs with "mock". Each test has its own, so it can be in use only once."""
    kind = test_id.split("-")[1] if test_id.count("-") > 1 else ""
    return [Channel(f"IF-MO-{kind}-{test_id.removesuffix('-*')}", kind, MOCK, EQUIPMENT, test_id, "simulated", BUSY)] if kind in SIMULATED else []


def describe_capacity(entry: DeviceEntry, known: list[Channel]) -> str:
    """Return how many channels an FTDI chip has, how many are free, and what the others are. Other adapters have one, which is itself."""
    places = usb_places(entry) if entry.channels else []
    channels = [one for one in read_channels() if f"usb/{one.device}" in places]
    uses = {place.place: place.name() for place in known if place.place}
    names = [(letter, uses.get(str(one), "free")) for letter, one in zip("ABCD", sorted(channels, key=lambda one: one.number))]
    return f"{len(names)} in all, {sum(use == 'free' for _, use in names)} free: " + ", ".join(f"{letter} {use}" for letter, use in names) if names else ""


def device_of(name: str, devices: dict[str, DeviceEntry]) -> str:
    """Return the board or instrument of a channel. It is reserved as a whole: JTAG stops the processor, so the UART would be silent."""
    known = all_channels(devices)
    found = {one.device for one in known if name == one.id} or {one.device for one in known if name == one.name()}  # the USB ID can be left out
    if len(found) > 1:
        raise ToolError(f"{name!r} is a channel of {' and '.join(sorted(found))}. Write it with the USB ID: {', '.join(one.id for one in known if one.name() == name)}")
    if found:
        return found.pop()
    raise ToolError(f"There is no channel {name!r}. There are: {', '.join(one.id for one in known)}")


PHASES = ("idle", BUSY, NEW, MISSING)


def count_channels(known: list[Channel]) -> str:
    """Return how many there are in each phase, and then of each kind, for example "5 in all: 3 idle, 2 busy. UART 3 HIL (1 busy), 1 MOCK; JTAG 1 HIL"."""
    phases, number = Counter(one.phase for one in known), Counter((one.kind, one.mode, one.phase) for one in known)

    def count(kind: str, mode: str) -> str:
        found = {phase: number[kind, mode, phase] for phase in PHASES}
        notes = ", ".join(f"{found[phase]} {phase}" for phase in PHASES[1:] if found[phase])
        return f"{sum(found.values())} {mode}".rstrip() + (f" ({notes})" if notes else "") if any(found.values()) else ""

    kinds = "; ".join(f"{kind} " + ", ".join(filter(None, (count(kind, mode) for mode in (HIL, MOCK, "")))) for kind in dict.fromkeys(one.kind for one in known))
    return f"{len(known)} in all: " + ", ".join(f"{phases[phase]} {phase}" for phase in PHASES if phases[phase]) + f". {kinds}" if known else "none"
