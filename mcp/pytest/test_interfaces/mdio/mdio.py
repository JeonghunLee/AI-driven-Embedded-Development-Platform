"""What the registers of an Ethernet PHY mean. They are the same for every maker (IEEE 802.3, clause 22)."""

from __future__ import annotations

from dataclasses import dataclass

from test_equipments.ftdi.buses import MDIO

from ..base import TestInterface

CONTROL, STATUS, ID_HIGH, ID_LOW, OFFER, PARTNER, OFFER_1000, PARTNER_1000 = 0, 1, 2, 3, 4, 5, 9, 10
MODES = ((8, "100 Mbit/s full duplex"), (7, "100 Mbit/s half duplex"), (6, "10 Mbit/s full duplex"), (5, "10 Mbit/s half duplex"))


@dataclass(frozen=True)
class Link:
    up: bool
    negotiated: bool
    mode: str  # what both ends can do best, or ""


class MDIOInterface(TestInterface):
    """The management bus of Ethernet PHYs. write() and read() use the register in phy and register, two bytes each."""

    phy, register = 0, STATUS
    _bus: MDIO

    def read_register(self, phy: int, register: int) -> int:
        value = self._bus.read(phy, register)
        if value is None:
            raise RuntimeError(f"No PHY answers at address {phy}")
        return value

    def write_register(self, phy: int, register: int, value: int) -> None:
        self._bus.write(phy, register, value)

    def read(self, size: int = -1) -> bytes:
        return self.read_register(self.phy, self.register).to_bytes(2, "big")[: None if size < 0 else size]

    def write(self, data: bytes) -> int:
        self.write_register(self.phy, self.register, int.from_bytes(data, "big"))
        return len(data)

    def chip_number(self, phy: int) -> int:
        """Return maker, model, and revision of the PHY as one number of 32 bits."""
        return self.read_register(phy, ID_HIGH) << 16 | self.read_register(phy, ID_LOW)

    def scan(self) -> list[int]:
        """Return the addresses at which a PHY answers. It only reads."""
        return [phy for phy in range(32) if self._bus.read(phy, ID_HIGH) not in (None, 0xFFFF)]

    def link(self, phy: int) -> Link:
        self.read_register(phy, STATUS)  # it remembers a link that was lost, until it is read once
        status = self.read_register(phy, STATUS)
        up, negotiated = bool(status & 1 << 2), bool(status & 1 << 5)
        if not (up and negotiated):
            return Link(up, negotiated, "")
        if status & 1 << 8:  # it has the registers for 1000 Mbit/s
            offer, partner = self.read_register(phy, OFFER_1000), self.read_register(phy, PARTNER_1000)
            if offer & 1 << 9 and partner & 1 << 11:
                return Link(up, negotiated, "1000 Mbit/s full duplex")
        both = self.read_register(phy, OFFER) & self.read_register(phy, PARTNER)
        return Link(up, negotiated, next((name for bit, name in MODES if both & 1 << bit), ""))
