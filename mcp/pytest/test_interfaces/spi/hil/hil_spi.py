"""SPI of a chip on a real board, through an FTDI adapter."""

from __future__ import annotations

from test_equipments.ftdi.buses import SPI

from ...ftdi_channel import FTDIChannel
from ..spi import SPIInterface


class HILSPI(FTDIChannel, SPIInterface):
    function, outputs = "spi", 0x0B  # SCK, MOSI, and CS. MISO stays an input.

    def __init__(self) -> None:
        FTDIChannel.__init__(self)
        SPIInterface.__init__(self)
        self._session = self._spi = None

    def connect(self) -> None:
        self._session = self._open()
        self._spi = SPI(self._session, 100_000)

    def set_clock(self, frequency: float) -> float:
        return self._session.set_clock(frequency)

    def transfer(self, data: bytes) -> bytes:
        return self._spi.transfer(data)
