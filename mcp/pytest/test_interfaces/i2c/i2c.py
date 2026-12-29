from __future__ import annotations

from abc import abstractmethod

from ..base import TestInterface


class I2CInterface(TestInterface):
    """An I2C bus with several chips. write() and read() talk to the chip in address."""

    address = 0x50

    @abstractmethod
    def is_idle(self) -> bool:
        """Return whether both lines are high: pull-up resistors are there, and no chip holds a line."""

    @abstractmethod
    def scan(self) -> list[int]:
        """Return the addresses that answer. It sends only addresses, no data."""

    @abstractmethod
    def answers(self, address: int) -> bool: ...
