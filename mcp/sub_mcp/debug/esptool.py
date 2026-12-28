"""Write a real ESP32 through its serial port, for a board without a debug probe. esptool of Espressif talks to the ROM of the chip.

The serial port must be closed meanwhile. Afterwards the chip still waits in its ROM: the caller restarts it.
"""

import json
import re
import subprocess
from pathlib import Path

from mcp.server.mcpserver.exceptions import ToolError

from sub_mcp.debug.esp32 import FLASHER_ARGS, build_folder, find_tool, name_of_firmware

SECONDS = 300
SPEEDS = (460800, 115200)  # the second one if the first one loses bytes


def _files(firmware: Path) -> list[str]:
    """Return the address and the path of each file of the firmware."""
    folder = build_folder(firmware)
    try:
        files = json.loads((folder / FLASHER_ARGS).read_text(encoding="utf-8"))["flash_files"]
        return [part for address, name in files.items() for part in (hex(int(address, 16)), str((folder / name).resolve(strict=True)))]
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as exc:
        raise ToolError(f"Cannot read the firmware in {folder}: {exc!r}") from exc


def _run(port: str, chip: str, action: str, files: list[str]) -> str:
    """Run one action of esptool. Return its error, or ""."""
    problem = ""
    for speed in SPEEDS:
        command = [find_tool("esptool"), "--chip", chip, "--port", port, "--baud", str(speed), "--after", "no-reset", action, *files]
        try:
            done = subprocess.run(command, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=SECONDS, check=False)
        except subprocess.TimeoutExpired:
            problem = f"no end within {SECONDS} seconds"
            continue
        except OSError as exc:
            raise ToolError(f"Cannot start esptool: {exc}") from exc
        if not done.returncode:
            return ""
        text = done.stdout.decode(errors="replace")
        errors = re.findall(r"(?m)^.*(?:error|failed|differ).*$", text, re.IGNORECASE)
        problem = " ".join(errors[-2:] or text.strip().splitlines()[-1:]).strip() or f"exit code {done.returncode}"
    return problem


def flash(port: str, chip: str, firmware: Path) -> None:
    """Write all files of the firmware. esptool compares the checksum of each one with the flash."""
    files = _files(firmware)
    name_of_firmware(firmware, chip)  # refuses a build for another chip
    if problem := _run(port, chip, "write-flash", files):
        raise ToolError(f"esptool could not write the flash: {problem}")


def other_firmware(port: str, chip: str, firmware: Path) -> str:
    """Return why the flash does not have this firmware, or ""."""
    files = _files(firmware)
    name_of_firmware(firmware, chip)
    return f"The flash has another firmware: {problem}" if (problem := _run(port, chip, "verify-flash", files)) else ""
