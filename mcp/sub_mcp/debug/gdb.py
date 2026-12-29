"""Run a limited set of GDB commands against a target."""

import re
import shutil
import signal
import subprocess
import tempfile
from contextlib import suppress
from datetime import datetime
from pathlib import Path

from mcp.server.mcpserver.exceptions import ToolError

from sub_mcp.debug.elf import read_elf
from sub_mcp.debug.esp32 import find_tool, gdb_of, is_esp32

OUTPUT_LIMIT = 1024 * 1024  # in the log of a step; get the part for an agent with shorten()
ANSWER_LIMIT = 32 * 1024
LOG_BYTES = 4 * 1024 * 1024  # a larger gdb.txt becomes gdb.old.txt

# Commands that inspect or control the target. Others can run programs on the server
# (shell, pipe, python, source, target), write files (dump, save), or end the target (kill).
ALLOWED = frozenset(
    "backtrace bt where frame f up down info list l disassemble x print p ptype whatis "
    "break b tbreak hbreak watch rwatch awatch delete "
    "continue c step s next n stepi si nexti ni finish until advance".split()
)
# "frame apply all <command>" would run any other command, also shell. So only what selects a frame.
FRAME = re.compile(r"(frame|f)( +(level +)?\d+| +function +[\w:~]+)?", re.ASCII)


def check_commands(commands: list[str]) -> None:
    for command in commands:
        name = re.match(r"[a-z]+(?=$|[ /])", command)
        if not name or name[0] not in ALLOWED:
            raise ToolError(f"GDB command {command!r} is not allowed. Allowed: {', '.join(sorted(ALLOWED))}.")
        if name[0] in ("frame", "f") and not FRAME.fullmatch(command.rstrip()):
            raise ToolError(f"GDB command {command!r} is not allowed. Allowed: frame, frame <number>, and frame function <name>.")
        # $_shell() runs a program from any expression.
        if "$_shell" in command or not command.isprintable():
            raise ToolError(f"GDB command {command!r} is not allowed.")


def shorten(text: str) -> str:
    """Return the start and the end: a backtrace is usually the last command."""
    if len(text) <= ANSWER_LIMIT:
        return text
    half = ANSWER_LIMIT // 2
    return f"{text[:half]}\n[{len(text) - 2 * half} characters left out]\n{text[-half:]}"


def record(folder: Path, who: str, firmware: str, commands: list[str], output: str) -> None:
    """Keep what an agent has done with GDB, next to the log of the board. A pipeline has it in the log of its step."""
    with suppress(OSError):  # the output is more important
        folder.mkdir(parents=True, exist_ok=True)
        log = folder / "gdb.txt"
        if log.exists() and log.stat().st_size > LOG_BYTES:
            log.replace(folder / "gdb.old.txt")
        with log.open("a", encoding="utf-8") as file:
            file.write(f"===== {datetime.now():%Y-%m-%d %H:%M:%S}, {who}, {firmware} =====\n{''.join(f'(gdb) {command}{chr(10)}' for command in commands)}{output.rstrip()}\n\n")


def run_gdb(address: str, firmware: Path, commands: list[str], timeout_seconds: float) -> tuple[str, bool]:
    """Return the output and whether the time ran out."""
    check_commands(commands)
    read_elf(firmware)
    gdb = find_tool(gdb_of(firmware)) if is_esp32(firmware) else shutil.which("gdb-multiarch") or shutil.which("arm-none-eabi-gdb")
    if not gdb:
        raise ToolError("GDB is not installed. On Ubuntu: sudo apt install gdb-multiarch")

    # Firmware files can carry scripts, and init files can define commands. Load neither.
    arguments = [gdb, "--batch", "--nx", "-iex", "set auto-load off", "-iex", "set debuginfod enabled off"]
    arguments += ["-ex", "set remotetimeout 20"]  # OpenOCD can need more than the usual 2 seconds until it answers
    for command in (f"target remote {address}", *commands, "delete", "detach"):
        arguments += ["-ex", command]

    timed_out = False
    with tempfile.TemporaryFile() as output:
        process = subprocess.Popen(
            [*arguments, str(firmware)], stdin=subprocess.DEVNULL, stdout=output, stderr=subprocess.STDOUT
        )
        try:
            process.wait(timeout_seconds)
        except subprocess.TimeoutExpired:
            timed_out = True
            # Like Ctrl+C: stop the target, then run the remaining commands and detach.
            process.send_signal(signal.SIGINT)
            try:
                process.wait(5)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()
        output.seek(0)
        text = output.read(OUTPUT_LIMIT + 1).decode(errors="replace")
    if len(text) > OUTPUT_LIMIT:
        text = text[:OUTPUT_LIMIT] + "\n[output cut off]"
    return text, timed_out
