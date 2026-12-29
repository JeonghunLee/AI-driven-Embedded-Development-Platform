"""Reads a recording with tshark, the program of Wireshark for the terminal."""

from __future__ import annotations

import shutil
import subprocess
import tempfile
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

TIMEOUT = 60
FIELDS = ("wlan.ta", "wlan.fc.retry", "_ws.malformed")
YES = ("1", "True")  # tshark 4.2 writes True, older ones write 1


def missing_program() -> str:
    """Return what has to be installed, or ""."""
    return "" if shutil.which("tshark") else "sudo apt install tshark"


@dataclass(frozen=True)
class WiFiReport:
    frames: int
    repeated: int
    damaged: int
    senders: dict[str, int]  # address: frames


class Wireshark:
    """tshark needs no permission here, because it only reads a file and does not record."""

    record_content = False  # packets have addresses

    def connect(self) -> None:
        self._folder = tempfile.TemporaryDirectory(prefix="wireshark-")

    def disconnect(self) -> None:
        self._folder.cleanup()

    def read(self, recording: bytes) -> WiFiReport:
        path = Path(self._folder.name) / "recording.pcap"
        path.write_bytes(recording)
        command = ["tshark", "-n", "-r", str(path), "-T", "fields", *(word for field in FIELDS for word in ("-e", field))]
        done = subprocess.run(command, stdin=subprocess.DEVNULL, capture_output=True, text=True, errors="replace", timeout=TIMEOUT)
        if done.returncode:
            raise RuntimeError(f"tshark could not read the recording: {done.stderr.strip()[-500:]}")
        rows = [(line.split("\t") + [""] * len(FIELDS))[: len(FIELDS)] for line in done.stdout.splitlines()]
        return WiFiReport(
            frames=len(rows),
            repeated=sum(repeated in YES for _, repeated, _ in rows),
            damaged=sum(bool(damaged) for *_, damaged in rows),
            senders=dict(Counter(sender for sender, *_ in rows)),
        )
