"""The UART of the virtual ESP32 of a pipeline. Unlike MockBoardUART, it talks to the firmware that CD has started in QEMU."""

from __future__ import annotations

import os
import socket

from test_record import LoggedPort

from ..hil.hil_board_uart import HILBoardUART

ADDRESS = "BOARD_UART"  # the Pipeline Runner sets it for a virtual ESP32


class SocketPort:
    """The part of serial.Serial that HILBoardUART needs."""

    def __init__(self, address: str) -> None:
        self._socket = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        self._socket.connect(address)
        self._socket.settimeout(0.01)

    def read(self, size: int) -> bytes:
        try:
            data = self._socket.recv(size)
        except TimeoutError:
            return b""
        if not data:
            raise RuntimeError("The virtual board has stopped.")
        return data

    def write(self, data: bytes) -> int:
        self._socket.settimeout(5)
        try:
            self._socket.sendall(data)
        finally:
            self._socket.settimeout(0.01)
        return len(data)

    def reset_input_buffer(self) -> None:
        while self.read(4096):
            pass

    def close(self) -> None:
        self._socket.close()


class VirtualBoardUART(HILBoardUART):
    period_ms, jitter_ms = 50, 250  # QEMU shares its processor with everything else on the server

    def connect(self) -> None:
        self._port = LoggedPort(SocketPort(os.environ[ADDRESS]))

    def restart(self) -> None:
        raise RuntimeError("The virtual board has no reset line.")
