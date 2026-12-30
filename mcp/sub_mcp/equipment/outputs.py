"""Allow an instrument to drive its pins, or switch that off again: lnxdev-cli outputs

    lnxdev-cli outputs                # choose the instrument by its number, then y or n
    lnxdev-cli outputs digilent       # this one

Without it, an instrument only measures, and the tests that send a signal are left out. Only a person decides this, in a
terminal and with the wires in view: a wrong voltage can damage a board. The task "Equipment: Allow Outputs" of VS Code starts it.
"""

import argparse
import os
import re
import shutil
import sys
import tomllib
from pathlib import Path

from mcp.server.mcpserver.exceptions import ToolError

from main_mcp.config import DeviceEntry, config_path, load_config

FTDI = "0403:"  # USB ID of all FTDI chips


def can_drive(entry: DeviceEntry) -> bool:
    """Only FTDI and Digilent devices have pins that a test can drive."""
    return bool(entry.file and not entry.mock and (entry.digilent or (entry.usb_id or "").startswith(FTDI)))


def set_outputs(file: Path, name: str, allow: bool) -> None:
    """Write allow_outputs of an instrument. Everything else in the file stays, also its comments."""
    lines, line = file.read_text(encoding="utf-8").splitlines(), f"allow_outputs = {str(allow).lower()}"
    header = re.compile(rf"\s*\[\s*equipment\s*\.\s*[\"']?{re.escape(name)}[\"']?\s*\]\s*(#.*)?")
    start = next((index for index, text in enumerate(lines) if header.fullmatch(text)), None)
    if start is None:
        raise ToolError(f"{file} has no [equipment.{name}]. Write {line} there yourself.")
    end = next((index for index in range(start + 1, len(lines)) if lines[index].lstrip().startswith("[")), len(lines))
    place = next((index for index in range(start + 1, end) if re.match(r"\s*allow_outputs\s*=", lines[index])), None)
    if place is None:
        lines.insert(start + 1, line)
    else:
        lines[place] = line
    text = "\n".join(lines) + "\n"
    if tomllib.loads(text)["equipment"][name].get("allow_outputs") is not allow:
        raise ToolError(f"{file} could not be changed. Write {line} into [equipment.{name}] yourself.")
    temporary = file.with_name(f".{file.name}.tmp")
    temporary.write_text(text, encoding="utf-8")
    shutil.copymode(file, temporary)
    os.replace(temporary, file)


def choose(instruments: dict[str, DeviceEntry]) -> str:
    print("Which instrument?\n")
    for number, (name, entry) in enumerate(instruments.items(), 1):
        print(f"  {number}  {name:<16} {'on:  tests may drive its pins' if entry.allow_outputs else 'off: it only measures':<30} {entry.description}")
    print("\nNumber: ", end="", flush=True)
    answer = sys.stdin.readline().strip()
    if answer not in [str(number) for number in range(1, len(instruments) + 1)]:
        raise ToolError("Nothing is chosen, so nothing is changed.")
    return [*instruments][int(answer) - 1]


def change(name: str, entry: DeviceEntry) -> str:
    """Ask, and change it. Return what is next."""
    tests = "CT-DIGILENT-*" if entry.digilent else "CT-FTDI-*"
    if entry.allow_outputs:
        question = f"\nTests may drive the pins of {name} now. Switch it off?"
    else:
        print(f"\nTests can then put a signal or a voltage on the pins of {name}. A wrong one can damage a board.\n\n  1. Disconnect the board, or check that nothing else drives these pins.\n  2. Connect only the wires that the test names.")
        for pin, why in entry.input_only_pins.items():
            print(f"  Never driven: {pin}, {why}")
        question = f"\nAllow the outputs of {name}?"
    print(f"{question} [y/n] ", end="", flush=True)
    if sys.stdin.readline().strip().lower() not in ("y", "yes"):
        raise ToolError("Nothing is changed.")
    set_outputs(config_path().parent / entry.file, name, not entry.allow_outputs)
    if entry.allow_outputs:
        return f"{name} only measures again: allow_outputs = false in {entry.file}."
    return f"allow_outputs = true in {entry.file}, from the next test on.\n\nRun a test:          lnxdev-cli run {tests.replace('*', '005' if entry.digilent else '012')} -m hil\nAll of its tests:    lnxdev-cli list\nAfter it, switch it off again:  lnxdev-cli outputs {name}"


def main() -> int:
    parser = argparse.ArgumentParser(prog="lnxdev-cli outputs", description="Allow an instrument to drive its pins, or switch that off again.")
    parser.add_argument("name", metavar="NAME", nargs="?", help="the instrument, such as digilent (default: choose it by its number)")
    arguments = parser.parse_args()
    try:
        if not sys.stdin.isatty():
            raise ToolError("Only a person can allow outputs, in a terminal and with the wires in view.")
        instruments = {name: entry for name, entry in load_config().devices.items() if can_drive(entry)}
        if not instruments:
            raise ToolError("There is no FTDI or Digilent device in the settings.")
        if arguments.name and arguments.name not in instruments:
            raise ToolError(f"{arguments.name} has no pins to drive. Known: {', '.join(instruments)}.")
        name = arguments.name or choose(instruments)
        print(change(name, instruments[name]))
    except (ToolError, OSError) as exc:
        print(exc, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
