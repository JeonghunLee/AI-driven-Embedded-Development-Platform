"""Connect the GDB of Run and Debug in VS Code with a board. The board is reserved until GDB leaves.

GDB starts this command itself, with miDebuggerServerAddress of launch.json:  | lnxdev-cli debug BD-Sim_1 hello.elf
It talks through stdin and stdout, so there is no network port, and nothing else may be printed there.
"""

import argparse
import ctypes
import os
import shutil
import signal
import sys
import threading
import time
from pathlib import Path

from mcp.server.mcpserver.exceptions import ToolError

from main_mcp.config import DeviceEntry, load_config, load_tools_dir
from main_mcp.process_name import program, show_command
from sub_mcp.boards.qemu import ARM, ESP32, find_qemu, read_firmware
from sub_mcp.debug.esp32 import flash_image, needs_own_openocd
from sub_mcp.debug.openocd import openocd_command

WAIT_SECONDS = 10  # for the session before: Shift+F5 and then F5 is faster than its end


def debug_command(name: str, entry: DeviceEntry, firmware: Path | None) -> list[str]:
    """Return the program that answers GDB: OpenOCD for a real board, or the virtual board itself."""
    if entry.openocd:
        # A reset ends all threads of FreeRTOS, and VS Code then does not find the one that stops. So it sees only the processor.
        no_threads = ["set ESP_RTOS none"] if needs_own_openocd(entry.openocd) else []
        command = openocd_command(entry.openocd, *no_threads, "tcl_port disabled", "gdb_port pipe", "log_output /dev/null")
        # The firmware goes on when GDB leaves. Not with the event gdb-end: then an ESP32 does not stop any more after a reset.
        return [*command, "--command", "[target current] configure -event gdb-detach {resume}"]
    if entry.target not in (ARM, ESP32):
        raise ToolError(f"{name} cannot be debugged in VS Code: it has neither openocd in target_boards.toml, nor is it a virtual board with {ARM} or {ESP32}.")
    if not firmware:
        raise ToolError(f"{name} is a virtual board: name the ELF file that it shall run.")
    firmware = firmware.resolve()
    read_firmware(firmware, entry.target)
    uart = load_tools_dir().parent / "sub_mcp" / "boards" / name / "uart.txt"  # next to the log of the board
    uart.parent.mkdir(parents=True, exist_ok=True)
    machine = ["-machine", "mps2-an385", "-kernel", str(firmware)]
    if entry.target == ESP32:
        flash = uart.with_name("debug-flash.bin")  # written again for each start; only one can debug a board at a time
        flash.write_bytes(flash_image(firmware))
        machine = ["-machine", "esp32", "-drive", f"file={flash},if=mtd,format=raw", "-global", "driver=timer.esp32.timg,property=wdt_disable,value=true"]
    # It ends with this command, and stops before the first instruction, until GDB lets it run.
    return ["setpriv", "--pdeathsig", "KILL", find_qemu(entry.target), *machine, "-nodefaults", "-display", "none",
            "-nic", "none", "-chardev", f"file,id=uart,path={uart}", "-serial", "chardev:uart", "-gdb", "stdio", "-S"]  # fmt: skip


def end_with_gdb() -> None:
    """End this command when GDB is gone, also after a crash of VS Code: otherwise the board would stay reserved."""
    PR_SET_PDEATHSIG = 1
    ctypes.CDLL(None).prctl(PR_SET_PDEATHSIG, signal.SIGTERM)


def parent_of(pid: int) -> int:
    """Return 0 if this process is gone."""
    try:
        return int(Path(f"/proc/{pid}/stat").read_text().rpartition(")")[2].split()[1])
    except OSError:
        return 0


def end_with_vscode(gdb: int, every: float = 0.5) -> None:
    """End this command when VS Code has left GDB behind: while the firmware runs, GDB does not notice Shift+F5, and would keep the board."""
    vscode = parent_of(gdb)
    while parent_of(gdb) == vscode:
        time.sleep(every)
    os.kill(os.getpid(), signal.SIGTERM)


def main() -> int:
    from main_mcp.main_mcp import reserve

    parser = argparse.ArgumentParser(prog=program("lnxdev-cli debug"), description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("board", help="its name in target_boards.toml, such as BD-Sim_1")
    parser.add_argument("firmware", nargs="?", type=Path, help="ELF file, only for a virtual board; a real board goes on with its own")
    arguments = parser.parse_args()
    show_command()
    try:
        entry = load_config().devices.get(arguments.board)
        if not entry:
            raise ToolError(f"Unknown board {arguments.board!r}. lnxdev-cli status shows all of them.")
        command = debug_command(arguments.board, entry, arguments.firmware)
        if not shutil.which(command[0]):
            raise ToolError(f"{command[0]} was not found.")
    except ToolError as exc:
        print(exc, file=sys.stderr)
        return 1
    end_with_gdb()
    threading.Thread(target=end_with_vscode, args=(os.getppid(),), daemon=True).start()
    return reserve(arguments.board, command, "debug in VS Code", WAIT_SECONDS)


if __name__ == "__main__":
    sys.exit(main())
