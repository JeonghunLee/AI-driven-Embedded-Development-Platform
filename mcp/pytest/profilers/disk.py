"""How fast a disk or a flash memory is, with fio. It works in a small file of its own and deletes it."""

from __future__ import annotations

import json
import shutil
import subprocess
import tempfile
from dataclasses import dataclass
from pathlib import Path

from test_record import tool_report

FOLDER = "/var/tmp"  # on the disk, while /tmp is often in the memory
MEGABYTES = 32


@dataclass(frozen=True)
class DiskSpeed:
    bytes_per_second: float
    operations_per_second: float
    average_us: float  # of one operation
    slowest_us: float


def missing_program() -> str:
    """Return what has to be installed, or ""."""
    return "" if shutil.which("fio") else "sudo apt install fio"


def measure(mode: str, block: str, seconds: int) -> DiskSpeed:
    """mode is that of fio: write is one block after another, and randread reads at random places."""
    with tempfile.TemporaryDirectory(prefix="fio-", dir=FOLDER) as folder:
        command = [
            "fio", "--name=disk", f"--filename={Path(folder, 'data')}", f"--size={MEGABYTES}M", f"--rw={mode}", f"--bs={block}",
            "--direct=1", f"--runtime={seconds}", "--time_based", "--output-format=json",
        ]  # fmt: skip
        done = subprocess.run(command, cwd=folder, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=seconds + 60)
    if done.returncode:
        raise RuntimeError(f"fio: {(done.stderr or done.stdout).strip()[-300:]}")
    speed = read_speed(done.stdout, "write" if "write" in mode else "read")
    tool_report(f"fio, {mode} with blocks of {block},", [f"{speed.bytes_per_second / 1e6:.1f} MB/s, {speed.operations_per_second:.0f} operations/s, {speed.average_us:.0f} us on average, {speed.slowest_us:.0f} us at most"])
    return speed


def read_speed(text: str, direction: str) -> DiskSpeed:
    """Read the answer of fio --output-format=json. Notes of fio can stand before it."""
    try:
        [job] = json.loads(text[text.index("{") :])["jobs"]
        part = job[direction]
        times = part["clat_ns"]
        return DiskSpeed(part["bw_bytes"], part["iops"], times["mean"] / 1000, times["max"] / 1000)
    except (ValueError, KeyError) as exc:
        raise RuntimeError(f"fio has no result: {text.strip()[:300]}") from exc
