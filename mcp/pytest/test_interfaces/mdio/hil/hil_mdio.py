"""Ethernet PHY of a real board, through an FTDI adapter. The processor of the board must not use the bus at the same time."""

from __future__ import annotations

from test_equipments.ftdi.buses import MDIO

from ...ftdi_channel import FTDIChannel
from ..mdio import MDIOInterface


class HILMDIO(FTDIChannel, MDIOInterface):
    function, outputs = "mdio", 0x03  # MDC, and MDIO only low

    def connect(self) -> None:
        self._bus = MDIO(self._open())
