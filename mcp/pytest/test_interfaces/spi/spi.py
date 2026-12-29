from __future__ import annotations

from abc import abstractmethod

from ..base import TestInterface

READ_CHIP_NUMBER = 0x9F  # every SPI flash memory knows this command


class SPIInterface(TestInterface):
    """SPI mode 0. It receives one byte for each byte that it sends, so read() returns what came during write()."""

    def __init__(self) -> None:
        self._received = bytearray()

    @abstractmethod
    def set_clock(self, frequency: float) -> float:
        """Return the clock that is really used, in hertz."""

    @abstractmethod
    def transfer(self, data: bytes) -> bytes: ...

    def write(self, data: bytes) -> int:
        self._received += self.transfer(data)
        return len(data)

    def read(self, size: int = -1) -> bytes:
        count = len(self._received) if size < 0 else size
        answer = bytes(self._received[:count])
        del self._received[:count]
        return answer

    def chip_number(self) -> bytes:
        """Return maker, type, and size of a flash memory. It changes nothing in it."""
        return self.transfer(bytes([READ_CHIP_NUMBER, 0, 0, 0]))[1:]
