"""The interfaces of the server, each with an ID: how many UARTs and JTAGs are there, real (HIL) or virtual (MOCK), and who uses one?

They come from the settings and from each channel of the USB, so nobody writes them down. An instrument such as a Digilent is no interface.
"""

from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

from main_mcp.config import DeviceEntry, is_board
from sub_mcp.equipment.port_users import usb_places
from sub_mcp.equipment.usb import UsbChannel, read_channels

HIL, MOCK, MISSING = "HIL", "MOCK", "missing"
BOARD, EQUIPMENT = "Target Board", "Equipment"  # the MCP that it belongs to
NOT_IN_SETTINGS = "not in the settings"


@dataclass
class Interface:
    id: str  # IF-<kind>-<board without BD-, or instrument with its channel>, such as IF-UART-ESP32
    kind: str  # UART, JTAG, or NETWORK of a board; also SPI, I2C, or FIFO of an FTDI chip that is an instrument, and FTDI for a channel that can do several
    mode: str  # HIL: a real one, MOCK: that of a virtual board
    owner: str  # BOARD: the UART or JTAG of a board; EQUIPMENT: a channel that tests or measures; "" if it is not in the settings
    device: str  # it is reserved with this board or instrument
    place: str  # its channel on the USB, such as "USB 1-3:1.0, 10c4:ea60, ttyUSB2"
    status: str = "idle"  # that of its device: "idle", "busy", "pipeline", or "missing"
    used_by: list[str] = field(default_factory=list)


def read_interfaces(devices: dict[str, DeviceEntry]) -> list[Interface]:
    """Return those of the settings, and then every serial port of the USB that is not in the settings."""
    found, probes, seen, channels = [], set(), set(), read_channels()

    def add(kind: str, mode: str, device: str, place: object, channel: str = "") -> None:
        name = "-".join(filter(None, (device.removeprefix("BD-"), channel)))
        found.append(Interface(f"IF-{kind}-{name}", kind, mode, BOARD if is_board(devices[device]) else EQUIPMENT, device, str(place or ""), "idle" if place else MISSING))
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
            add("NETWORK", HIL, name, "SSH")
    for name, entry in devices.items():
        for letter, functions in entry.channels.items():
            place = channel_of(entry, letter)
            if functions and (name, letter) not in probes and (not place or place not in seen):  # else it is the UART of a board, and is shown there
                add(functions[0].upper() if len(functions) == 1 else "FTDI", HIL, name, place, letter)
    for channel in channels:
        if channel.port and channel not in seen:
            found.append(Interface(f"IF-UART-{channel.port}", "UART", HIL, "", NOT_IN_SETTINGS, str(channel)))
    return found


def count_interfaces(interfaces: list[Interface]) -> str:
    """Return for example "UART 3 HIL, 1 MOCK; JTAG 1 HIL"."""
    number = Counter((entry.kind, entry.mode) for entry in interfaces)
    kinds = dict.fromkeys(entry.kind for entry in interfaces)
    return "; ".join(f"{kind} " + ", ".join(f"{number[kind, mode]} {mode}" for mode in (HIL, MOCK) if number[kind, mode]) for kind in kinds)
