from __future__ import annotations

from abc import abstractmethod

from ..base import TestInterface


class GPIOInterface(TestInterface):
    """Pins of a board. read() and write() use two bytes, the lowest pin first: bits 0 to 7 are ADBUS, 8 to 15 ACBUS."""

    names: list[str] = []  # such as ADBUS0

    @abstractmethod
    def levels(self) -> int:
        """Return the level of each pin as one bit."""

    @abstractmethod
    def drive(self, value: int, outputs: int) -> None:
        """Drive the pins in outputs. All others are inputs."""

    def read(self, size: int = -1) -> bytes:
        return self.levels().to_bytes(2, "little")[: None if size < 0 else size]

    def write(self, data: bytes) -> int:
        """Drive the pins of these bytes, all as outputs."""
        self.drive(int.from_bytes(data, "little"), (1 << 8 * len(data)) - 1)
        return len(data)
