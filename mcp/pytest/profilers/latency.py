"""How late Linux wakes a program up, with cyclictest. It runs on this server and needs the permission for real-time programs."""

from __future__ import annotations

import os
import re
import resource
import shutil
import subprocess
from dataclasses import dataclass

from test_record import tool_report

PRIORITY = 80
PERIOD = 1000  # microseconds
MOST = 1000  # microseconds that the histogram has; later ones are only counted


@dataclass(frozen=True)
class Latency:
    average: float  # all in microseconds
    highest: float
    histogram: dict[int, int]  # latency: how often


def missing_program() -> str:
    """Return what has to be installed or allowed, or ""."""
    if not shutil.which("cyclictest"):
        return "sudo apt install rt-tests"
    if os.geteuid() and resource.getrlimit(resource.RLIMIT_RTPRIO)[0] in range(PRIORITY):
        return f'cyclictest needs a permission: echo "$USER - rtprio {PRIORITY}" | sudo tee /etc/security/limits.d/lnxdev.conf, then restart the server'
    return ""


def measure(seconds: int) -> Latency:
    command = ["cyclictest", "-q", "-p", str(PRIORITY), "-i", str(PERIOD), "-l", str(seconds * 1_000_000 // PERIOD), "-h", str(MOST)]
    done = subprocess.run(command, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=seconds + 20)
    if done.returncode:
        raise RuntimeError(f"cyclictest: {(done.stderr or done.stdout).strip()[-300:]}")
    found = read_latency(done.stdout)
    tool_report("cyclictest", [f"{found.average:g} us on average, {found.highest:g} us at most", *(f"{time:5} us: {count}" for time, count in sorted(found.histogram.items()))])
    return found


def read_latency(text: str) -> Latency:
    """Read the histogram, and the lines "# Avg Latencies: 00005" and "# Max Latencies: 00050"."""
    found = {name: re.search(rf"^# {name} Latencies:\s*(\d+)", text, re.MULTILINE) for name in ("Avg", "Max")}
    if not all(found.values()):
        raise RuntimeError(f"cyclictest has no result: {text.strip()[-300:]}")
    histogram = {int(time): int(count) for time, count in re.findall(r"^(\d+)\s+(\d+)\s*$", text, re.MULTILINE) if int(count)}
    return Latency(int(found["Avg"][1]), int(found["Max"][1]), histogram)
