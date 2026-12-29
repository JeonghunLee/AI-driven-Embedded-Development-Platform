"""Parallel FIFO (245) between an FTDI chip and an FPGA: eight data lines, and the FPGA takes and gives the bytes.

The chip does it only if its EEPROM says so. This file reads the EEPROM and never writes it: FT_PROG of FTDI does that.
"""

from __future__ import annotations

from contextlib import AbstractContextManager
from typing import Any

from ...base import TestInterface
from ...ftdi_channel import FTDIChannel

PACKET = 512


class HILFIFO(FTDIChannel, TestInterface):
    function = "fifo"

    def __init__(self) -> None:
        super().__init__()
        self._pipe: Any = None

    def _enter(self) -> AbstractContextManager[Any]:
        return self._ftdi.fifo(self.channel)

    def connect(self) -> None:
        self._pipe = self._open()

    def write(self, data: bytes) -> int:
        self._pipe.write(data)
        return len(data)

    def read(self, size: int = -1) -> bytes:
        return self._pipe.read(PACKET if size < 0 else size)
