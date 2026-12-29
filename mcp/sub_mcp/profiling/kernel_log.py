"""Messages of the Linux kernel (dmesg), of this server or of a board. They come first when the kernel or a driver may be the cause."""

import re
import subprocess
from dataclasses import dataclass

from mcp.server.mcpserver.exceptions import ToolError

LEVELS = ("emerg", "alert", "crit", "err", "warn", "notice", "info", "debug")
COMMAND = ["dmesg", "-r"]  # raw: the level is a number, also with the dmesg of BusyBox on a board
# A serial console carries only about 11 KB in a second: all warnings and errors, and then the newest messages.
CONSOLE_COMMAND = ["sh", "-c", "dmesg -r | grep -E '^<([0-4]|[89]|1[0-2])>' | tail -n 300; dmesg -r | tail -n 300"]
# Important although the kernel gives them a low level.
IMPORTANT = re.compile(r"segfault|general protection|traps:|out of memory|oom-kill|i/o error|USB disconnect|vhci_hcd|link is down|hung task|watchdog", re.IGNORECASE)
# USB through the network (usbipd) writes these for each read that a program has ended. They are not important, and there are thousands.
ROUTINE = re.compile(r"vhci_hcd: (?:unlink->seqnum|urb->status -104\b|the urb \(seqnum \d+\) was already given back)")
# WSL looks for the internet again and again, and its graphics driver writes a warning for each question that it does not know.
NOISE = re.compile(r"WSL \(\d+\) ERROR: CheckConnection|misc dxg: dxgk: dxgkio_(?:escape|query_adapter_info): Ioctl failed: -(?:2|22)\b")


@dataclass
class KernelMessage:
    seconds: float  # since the start of the kernel; 0 if a board does not write the time
    level: str
    text: str


def parse(text: str) -> list[KernelMessage]:
    found = []
    for line in text.splitlines():
        if match := re.match(r"<(\d+)>(?:\[\s*(\d+\.\d+)\])?\s?(.*)", line):
            number, seconds, message = match.groups()
            if not NOISE.search(message):
                found.append(KernelMessage(float(seconds or 0), LEVELS[int(number) & 7], message))
    return found


def read_server() -> list[KernelMessage]:
    try:
        done = subprocess.run(COMMAND, stdin=subprocess.DEVNULL, capture_output=True, text=True, errors="replace", timeout=10)
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise ToolError(f"Cannot run dmesg: {exc}") from exc
    if done.returncode:
        raise ToolError("This user may not read the messages of the kernel. On Ubuntu: sudo sysctl kernel.dmesg_restrict=0")
    return parse(done.stdout)


def select(messages: list[KernelMessage], level: str, since: float = -1) -> list[KernelMessage]:
    """Return the messages of this level and the more important ones, after a time."""
    lowest = LEVELS.index(level)
    return [
        entry for entry in messages
        if entry.seconds > since and (LEVELS.index(entry.level) <= lowest or IMPORTANT.search(entry.text) and not ROUTINE.search(entry.text))
    ]  # fmt: skip


def as_text(messages: list[KernelMessage]) -> str:
    return "".join(f"[{entry.seconds:12.6f}] {entry.level}: {entry.text}\n" for entry in messages)


def last_moment() -> float | None:
    """Return the time of the newest message, or None if they cannot be read."""
    try:
        messages = read_server()
    except ToolError:
        return None
    return messages[-1].seconds if messages else -1
