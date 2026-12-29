from ..gpio import GPIOInterface


class MockGPIO(GPIOInterface):
    """Sixteen pins with pull-up resistors, of which the board holds the third one low."""

    names = [f"A{port}BUS{pin}" for port in "DC" for pin in range(8)]
    _held_low = 1 << 2

    def __init__(self) -> None:
        self.connected = False
        self._value, self._outputs = 0, 0

    def connect(self) -> None:
        self.connected = True

    def disconnect(self) -> None:
        self.connected, self._outputs = False, 0

    def levels(self) -> int:
        if not self.connected:
            raise RuntimeError("GPIO is not connected")
        return (self._value & self._outputs) | (~self._outputs & 0xFFFF & ~self._held_low)

    def drive(self, value: int, outputs: int) -> None:
        if not self.connected:
            raise RuntimeError("GPIO is not connected")
        if outputs & self._held_low:
            raise PermissionError("GPIO would drive a pin that the board drives")
        self._value, self._outputs = value, outputs
