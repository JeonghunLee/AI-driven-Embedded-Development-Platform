"""The network of a real board with Linux: its SSH port, which greets without a login. Nothing is changed on the board."""

from __future__ import annotations

import os
import socket
import subprocess
import time

from main_mcp.config import load_config

from ...base import TestInterface


def address_of_board() -> tuple[str, int]:
    """Return host and port of the board of this test, as ~/.ssh/config gives them. Without a board, that of the only one with ssh."""
    found = {name: entry.ssh for name, entry in load_config().devices.items() if entry.ssh}
    if (board := os.environ.get("DEVICE")) in found:
        found = {board: found[board]}
    if len(found) != 1:
        raise PermissionError(f"These tests need one board with ssh in target_boards.toml. Found: {', '.join(found) or 'none'}.")
    settings = subprocess.run(["ssh", "-G", "--", next(iter(found.values()))], capture_output=True, text=True, timeout=10, check=True)
    values = dict(line.split(" ", 1) for line in settings.stdout.splitlines() if " " in line)
    return values["hostname"], int(values["port"])


class HILBoardNetwork(TestInterface):
    record_content = False  # the address of the board

    def __init__(self) -> None:
        self.host, self.port = address_of_board()
        self.latencies_ms: list[float] = []
        self._socket: socket.socket | None = None

    def connect(self) -> None:
        begin = time.monotonic()
        self._socket = socket.create_connection((self.host, self.port), timeout=5)
        self.latencies_ms.append(1000 * (time.monotonic() - begin))

    def disconnect(self) -> None:
        if self._socket:
            self._socket.close()
        self._socket = None

    def write(self, data: bytes) -> int:
        self._socket.sendall(data)
        return len(data)

    def read(self, size: int = -1) -> bytes:
        return self._socket.recv(4096 if size < 0 else size)
