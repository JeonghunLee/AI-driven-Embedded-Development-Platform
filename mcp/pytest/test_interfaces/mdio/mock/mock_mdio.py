"""A PHY that is simulated at its two pins, so that the real code makes and reads each bit."""

from test_equipments.ftdi.buses import MDIO

from ..mdio import MDIOInterface


class SimulatedPHY:
    """Takes the pin commands of the MPSSE. It is the DP83867 of TI, with a link of 1000 Mbit/s."""

    def __init__(self, address: int) -> None:
        self.address = address
        self.registers = {0: 0x1140, 1: 0x796D, 2: 0x2000, 3: 0xA231, 4: 0x01E1, 5: 0xC1E1, 9: 0x0300, 10: 0x3C00}
        self._clock, self._master, self._own = 0, 1, 1  # levels; the own one is 1 when the PHY releases the line
        self._ones, self._frame, self._answer = 0, [], []

    def use_pins(self, loopback: bool = False) -> None: ...

    def command(self, data: bytes, answer: int = 0) -> bytes:
        levels, position = bytearray(), 0
        while position < len(data):
            if data[position] == 0x81:
                levels.append((self._master & self._own) << 1 | self._clock)
                position += 1
                continue
            value, outputs = data[position + 1 : position + 3]
            self._master = value >> 1 & 1 if outputs & 2 else 1  # released: the pull-up resistor makes it high
            if value & 1 and not self._clock:
                self._rising(self._master & self._own)
            self._clock = value & 1
            position += 3
        if len(levels) != answer:
            raise RuntimeError(f"{len(levels)} levels instead of {answer}")
        return bytes(levels)

    def _rising(self, level: int) -> None:
        if self._answer:
            self._own = self._answer.pop(0)
            return
        self._own = 1
        if not self._frame and (level or self._ones < 32):  # a frame begins only after 32 ones
            self._ones = self._ones + 1 if level else 0
            return
        self._frame.append(level)
        frame = int("".join(map(str, self._frame)), 2)
        if len(self._frame) == 14 and frame >> 10 == 0b0110:  # start, and read
            if frame >> 5 & 31 == self.address:
                value = self.registers.get(frame & 31, 0)
                self._answer = [0, *(value >> bit & 1 for bit in range(15, -1, -1))]
                self._answer.insert(0, 1)  # the first bit of the turn belongs to nobody
                self._own = self._answer.pop(0)
            self._frame, self._ones = [], 0
        elif len(self._frame) == 32:
            if frame >> 28 == 0b0101 and frame >> 23 & 31 == self.address and frame >> 16 & 3 == 0b10:
                self.registers[frame >> 18 & 31] = frame & 0xFFFF
            self._frame, self._ones = [], 0


class MockMDIO(MDIOInterface):
    def __init__(self) -> None:
        self.connected, self.simulated = False, SimulatedPHY(address=3)

    def connect(self) -> None:
        self._bus, self.connected = MDIO(self.simulated), True

    def disconnect(self) -> None:
        self.connected = False
