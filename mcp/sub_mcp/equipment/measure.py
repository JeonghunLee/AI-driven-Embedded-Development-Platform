"""Measure with an instrument: lnxdev-cli measure [NAME] [WHAT]

    lnxdev-cli measure                              # choose both by their number
    lnxdev-cli measure digilent wave -c 1 -t 1.6    # record a waveform that begins at an edge of 1.6 V

It only measures: it drives no pin, and switches no output on. The task "Equipment: Measure" of VS Code starts it.
"""

import argparse
import re
import sys

from mcp.server.mcpserver.exceptions import ToolError

from main_mcp.config import DeviceEntry, load_config
from main_mcp.locks import DeviceBusy
from sub_mcp.boards.devices import board_job, lock_for, locks, record_logic, record_waveform

VALUE_UNITS = {
    "VOLT": "V", "VOLTAGE": "V", "CURR": "A", "CURRENT": "A",
    "RES": "Ω", "RESISTANCE": "Ω", "FRES": "Ω", "FRESISTANCE": "Ω",
    "FREQ": "Hz", "FREQUENCY": "Hz", "PER": "s", "PERIOD": "s",
    "CAP": "F", "CAPACITANCE": "F",
}  # fmt: skip
LOGIC_UNITS = {"edges": "edges", "first_edge": "s", "hertz": "Hz", "min": "V", "max": "V"}


def measurements(entry: DeviceEntry) -> tuple[str, ...]:
    """Return the measurements supported by this instrument."""
    if entry.digilent:
        return ("voltage", "wave", "logic")
    if entry.logic2:
        return ("logic",)
    if entry.scpi:
        return ("value",) if entry.query else ("voltage", "current")
    return ()


def choose(question: str, choices: dict[str, str]) -> str:
    """Ask for a number and return the chosen name."""
    print(f"{question}\n")
    for number, (name, description) in enumerate(choices.items(), 1):
        print(f"  {number}  {name} {description}".rstrip())
    print("\nNumber: ", end="", flush=True)
    answer = sys.stdin.readline().strip()
    if answer not in [str(number) for number in range(1, len(choices) + 1)]:
        raise ToolError("Nothing is chosen.")
    return list(choices)[int(answer) - 1]


def selection(arguments: argparse.Namespace) -> tuple[str, str, DeviceEntry]:
    """Find the instrument and measurement before taking the lock."""
    if not sys.stdin.isatty():
        if arguments.name is None:
            raise ToolError("Missing NAME: name the instrument.")
        if arguments.what is None:
            raise ToolError("Missing WHAT: name the measurement.")
    instruments = {name: entry for name, entry in load_config().devices.items() if measurements(entry)}
    if not instruments:
        raise ToolError("There is no instrument that can measure in the settings.")
    name = arguments.name
    if name is None:
        name = choose("Which instrument?", {name: entry.description for name, entry in instruments.items()})
    if name not in instruments:
        raise ToolError(f"{name!r} is not an instrument that can measure. Known: {', '.join(instruments)}.")
    entry = instruments[name]
    known = measurements(entry)
    what = arguments.what
    if what is None:
        what = choose(f"What should {name} measure?", dict.fromkeys(known, ""))
    if what not in known:
        raise ToolError(f"{name} cannot measure {what!r}. Choose from {', '.join(known)}.")
    return name, what, entry


def show(label: str, value: float | None, unit: str) -> None:
    """Print a value when the instrument returned one."""
    if value is not None:
        print(f"{label}: {value:g} {unit}".rstrip())


def show_files(result: dict, *keys: str) -> None:
    """Print each available file path on its own line."""
    for key in keys:
        if path := result.get(key):
            print(path)


def wave(name: str, arguments: argparse.Namespace) -> None:
    """Record and print the oscilloscope measurements."""
    result = record_waveform(
        name, arguments.channel or [1], arguments.rate, arguments.samples, arguments.range,
        arguments.trigger, arguments.edge,
    )  # fmt: skip
    show("Sample rate", result["sample_rate"], "samples/s")
    show("Samples", result["samples"], "samples")
    for channel in result["channels"]:
        label = f"Channel {channel['channel']}"
        show(f"{label} mean", channel["mean"], "V")
        show(f"{label} minimum", channel["minimum"], "V")
        show(f"{label} maximum", channel["maximum"], "V")
        show(f"{label} frequency", channel["frequency_hz"], "Hz")
        if channel["out_of_range"]:
            print(f"{label} is out of range.")
    if result.get("file") and not result.get("svg"):
        print("No picture: the voltage does not change.")
    show_files(result, "svg", "file", "vcd")


def logic(name: str, arguments: argparse.Namespace) -> None:
    """Record and print the logic measurements."""
    result = record_logic(name, arguments.channel or [0], [], arguments.seconds)
    show("Duration", result["seconds"], "s")
    show("Sample rate", result["sample_rate"], "samples/s")
    for label, value in result["values"].items():
        show(label, value, LOGIC_UNITS.get(label.partition("_")[2], ""))
    show_files(result, "svg", "analog_svg", "vcd")


def value_unit(query: str) -> str:
    """Check that the setting sends a single query and return its unit when known."""
    if not re.fullmatch(r"[^ \t\r\n;?]+\?(?:[ \t]+[^\r\n;]*)?", query):
        raise ToolError("The instrument needs a single SCPI query in its settings.")
    parts = query.split("?", 1)[0].upper().lstrip(":").split(":")
    if parts[0] in ("MEAS", "MEASURE") and len(parts) > 1:
        return VALUE_UNITS.get(parts[1], "")
    return ""


def measure(name: str, what: str, entry: DeviceEntry, arguments: argparse.Namespace) -> None:
    """Run the selected measurement and print its result."""
    if what == "wave":
        wave(name, arguments)
        return
    if what == "logic":
        logic(name, arguments)
        return
    if what == "value":
        unit = value_unit(entry.query)
        show("Value", board_job(name, "measure_value"), unit)
        return
    channels = arguments.channel or []
    if len(channels) > 1 or any(channel < 1 for channel in channels):
        raise ToolError(f"Use one positive channel number for {what}.")
    channel = channels[0] if channels else None
    if what == "current":
        show("Current", board_job(name, "measure_current", channel=channel), "A")
        return
    result = board_job(name, "measure_voltage", channel=channel)
    show("Voltage", result["volts"], "V")
    show("Minimum", result["minimum"], "V")
    show("Maximum", result["maximum"], "V")
    if result["out_of_range"]:
        print("Voltage is out of range.")


def main() -> int:
    """Measure with a locked instrument and report errors on stderr."""
    parser = argparse.ArgumentParser(prog="lnxdev-cli measure", description="Measure with an instrument.")
    parser.add_argument("name", metavar="NAME", nargs="?", help="the instrument (default: choose it by number)")
    parser.add_argument("what", metavar="WHAT", nargs="?", help="voltage, current, wave, logic, or value (default: choose by number)")
    parser.add_argument("-c", "--channel", type=int, action="append", help="channel, repeat for wave or logic (default: 1 for wave, 0 for logic, instrument default otherwise)")
    parser.add_argument("-r", "--rate", type=float, default=1_000_000, help="wave samples per second (default: 1000000)")
    parser.add_argument("--samples", type=int, default=8000, help="number of wave samples (default: 8000)")
    parser.add_argument("--range", type=int, choices=(5, 50), default=50, help="wave input range in volts (default: 50)")
    parser.add_argument("-t", "--trigger", type=float, help="wave trigger level in volts (default: none)")
    parser.add_argument("--edge", choices=("rising", "falling"), default="rising", help="wave trigger edge (default: rising)")
    parser.add_argument("--seconds", type=float, help="logic recording time in seconds (default: the Saleae setting or 0.01 for Digilent)")
    try:
        arguments = parser.parse_args()
        name, what, entry = selection(arguments)
        lock_for(name, "lnxdev-cli", "measure", 120)
        try:
            measure(name, what, entry, arguments)
        finally:
            locks.release(name)
    except (ToolError, DeviceBusy, OSError) as exc:
        print(exc, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
