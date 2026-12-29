from ...base import TestInterface

SIZE = 4096  # bytes that an FT2232H keeps in each direction


class MockFIFO(TestInterface):
    """An FPGA that sends back every byte. Like the chip, it takes no more than fits into its memory."""

    def __init__(self) -> None:
        self.connected = False
        self._waiting = bytearray()

    def connect(self) -> None:
        self.connected = True

    def disconnect(self) -> None:
        self.connected = False
        self._waiting.clear()

    def write(self, data: bytes) -> int:
        if not self.connected:
            raise RuntimeError("The FIFO is not connected")
        if len(self._waiting) + len(data) > SIZE:
            raise RuntimeError("The FIFO is full: read before you write more")
        self._waiting += data
        return len(data)

    def read(self, size: int = -1) -> bytes:
        if not self.connected:
            raise RuntimeError("The FIFO is not connected")
        count = len(self._waiting) if size < 0 else size
        answer = bytes(self._waiting[:count])
        del self._waiting[:count]
        return answer
