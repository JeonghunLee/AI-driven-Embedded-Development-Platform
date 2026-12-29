from ..spi import READ_CHIP_NUMBER, SPIInterface


class MockSPI(SPIInterface):
    """A flash memory of 4 MB (W25Q32) that answers with its number."""

    number = bytes([0xEF, 0x40, 0x16])

    def __init__(self) -> None:
        super().__init__()
        self.connected = False

    def connect(self) -> None:
        self.connected = True

    def disconnect(self) -> None:
        self.connected = False
        self._received.clear()

    def set_clock(self, frequency: float) -> float:
        return float(frequency)

    def transfer(self, data: bytes) -> bytes:
        if not self.connected:
            raise RuntimeError("SPI is not connected")
        if data[0] != READ_CHIP_NUMBER:
            return b"\xff" * len(data)
        return (b"\xff" + self.number + bytes(len(data)))[: len(data)]
