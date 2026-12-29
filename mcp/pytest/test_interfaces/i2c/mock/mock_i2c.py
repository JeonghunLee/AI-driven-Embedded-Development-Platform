from ..i2c import I2CInterface


class MockI2C(I2CInterface):
    """A bus with a temperature sensor at 0x48 and an EEPROM at 0x50, which keeps what is written to it."""

    def __init__(self) -> None:
        self.connected = False
        self._memory = {0x48: bytearray(b"\x19\x00"), 0x50: bytearray(256)}
        self._place = 0

    def connect(self) -> None:
        self.connected = True

    def disconnect(self) -> None:
        self.connected = False

    def _chip(self) -> bytearray:
        if not self.connected:
            raise RuntimeError("I2C is not connected")
        if self.address not in self._memory:
            raise RuntimeError(f"No I2C device answered at 0x{self.address:02X}")
        return self._memory[self.address]

    def is_idle(self) -> bool:
        return self.connected

    def scan(self) -> list[int]:
        return [address for address in range(0x08, 0x78) if self.answers(address)]

    def answers(self, address: int) -> bool:
        return self.connected and address in self._memory

    def write(self, data: bytes) -> int:
        """The first byte is the place in the chip."""
        memory, self._place = self._chip(), data[0]
        memory[self._place : self._place + len(data) - 1] = data[1:]
        return len(data)

    def read(self, size: int = -1) -> bytes:
        count = 1 if size < 0 else size
        return bytes(self._chip()[self._place : self._place + count])
