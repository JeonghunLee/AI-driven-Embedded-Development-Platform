"""I2C bus of a real board, through an FTDI adapter. It needs pull-up resistors on SCL and SDA."""

from __future__ import annotations

from test_equipments.ftdi.buses import I2C

from ...ftdi_channel import FTDIChannel
from ..i2c import I2CInterface


class HILI2C(FTDIChannel, I2CInterface):
    function, outputs = "i2c", 0x03  # SCL and SDA are only driven low, never high

    def __init__(self) -> None:
        super().__init__()
        self._bus = None

    def connect(self) -> None:
        self._bus = I2C(self._open())

    def is_idle(self) -> bool:
        return self._bus.is_idle()

    def scan(self) -> list[int]:
        return self._bus.scan()

    def answers(self, address: int) -> bool:
        return self._bus.write(address)

    def write(self, data: bytes) -> int:
        if not self._bus.write(self.address, data):
            raise RuntimeError(f"The chip at 0x{self.address:02X} did not take the data")
        return len(data)

    def read(self, size: int = -1) -> bytes:
        return self._bus.read(self.address, 1 if size < 0 else size)
