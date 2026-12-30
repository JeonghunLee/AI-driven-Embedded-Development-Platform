"""Read the Linux kernel log or state: lnxdev-cli kernel [BOARD].

    lnxdev-cli kernel                         # read warnings and errors on this server
    lnxdev-cli kernel BD-Sim_Linux --state     # read the board's /proc and /sys state

The VS Code task "Board: Kernel Log" starts this command.
"""

import argparse
import sys

from mcp.server.mcpserver.exceptions import ToolError

from sub_mcp.boards.devices import board_job, lock_for, locks
from sub_mcp.profiling.kernel_log import KernelMessage, select
from sub_mcp.profiling.kernel_state import KernelState, parse
from sub_mcp.profiling.profiling_mcp import profiling_job


def show_messages(messages: list[KernelMessage], limit: int) -> None:
    """Show the newest messages and count the older ones."""
    if not messages:
        print("No kernel messages found.")
        return
    for message in messages[-limit:]:
        print(f"{message.seconds:.6f}  {message.level}  {message.text}")
    if len(messages) > limit:
        print(f"Older messages not shown: {len(messages) - limit}")


def state_line(name: str, value: float) -> str:
    """Give a kernel value a short label and its unit."""
    if name == "uptime_s":
        return f"Uptime: {value:g} s"
    if name == "load_1m":
        return f"Load (1 min): {value:g}"
    if name.startswith("temperature_"):
        return f"Temperature ({name.removeprefix('temperature_')}): {value:g} °C"
    if name.endswith("_percent"):
        label = name.removesuffix("_percent").replace("_", " ").capitalize()
        return f"{label}: {value:g}%"
    label = name.replace("_rx_", " RX ").replace("_tx_", " TX ")
    return f"{label}: {value:g} packets"


def show_state(state: KernelState) -> None:
    """Show the kernel values, USB devices, and warnings."""
    if not (state.values or state.usb or state.warnings):
        print("No kernel state found.")
        return
    for name, value in state.values.items():
        print(state_line(name, value))
    for device in state.usb:
        print(f"USB: {device}")
    for warning in state.warnings:
        print(f"Warning: {warning}")


def show_kernel(board: str | None, state: bool, level: str, limit: int) -> None:
    """Read and show the requested kernel data."""
    action = "kernel_state" if state else "kernel_log"
    data = board_job(board, action) if board else profiling_job(action)
    if state:
        show_state(parse(data))
    else:
        show_messages(select([KernelMessage(**entry) for entry in data], level), limit)


def main() -> int:
    """Read the kernel on this server or on a reserved board."""
    parser = argparse.ArgumentParser(prog="lnxdev-cli kernel", description="Read Linux kernel messages or state.")
    parser.add_argument("board", metavar="BOARD", nargs="?", help="the board to read (default: this server)")
    parser.add_argument("-l", "--level", choices=("err", "warn", "info"), default="warn", help="show this level and more important messages (default: warn)")
    parser.add_argument("-n", "--limit", metavar="N", type=int, default=100, help="show at most this many of the newest messages, from 1 to 1000 (default: 100)")
    parser.add_argument("--state", action="store_true", help="show /proc and /sys state (default: show messages)")
    arguments = parser.parse_args()
    try:
        if not 1 <= arguments.limit <= 1000:
            raise ToolError("--limit must be between 1 and 1000.")
        board = arguments.board
        if board:
            lock_for(board, "lnxdev-cli", "read the kernel log", 120)
        try:
            show_kernel(board, arguments.state, arguments.level, arguments.limit)
        finally:
            if board:
                locks.release(board)
    except (ToolError, OSError) as exc:
        print(exc, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
