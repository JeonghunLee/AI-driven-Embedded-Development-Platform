"""Pins of a real board, through an FTDI adapter. After connect() all are inputs."""

from __future__ import annotations

from test_equipments.ftdi.buses import GPIO
from test_equipments.settings import require_outputs

from ...ftdi_channel import FTDIChannel
from ..gpio import GPIOInterface


class HILGPIO(FTDIChannel, GPIOInterface):
    function = "gpio"  # outputs stays 0: reading drives nothing

    def __init__(self) -> None:
        super().__init__()
        self._pins = None

    def connect(self) -> None:
        session = self._open()
        self.names = self._ftdi.pin_names(self.channel)
        self._pins = GPIO(session, self._ftdi._forbidden(self.channel), len(self.names))

    def levels(self) -> int:
        return self._pins.read()

    def drive(self, value: int, outputs: int) -> None:
        if outputs:
            require_outputs("ftdi", "GPIO")  # unlike SPI, nobody knows what is connected to a free pin
        self._pins.write(value, outputs)
