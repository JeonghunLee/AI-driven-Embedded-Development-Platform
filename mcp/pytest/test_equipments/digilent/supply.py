"""The power supplies of a Digilent. Each model has others, so the device itself says which, and how much they can give."""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass


@dataclass(frozen=True)
class Supply:
    name: str  # as in WaveForms, such as V+
    lowest: float  # volts
    highest: float
    channel: int = 0  # numbers of the WaveForms SDK
    voltage_node: int = 1
    enable_node: int | None = 0

    def __str__(self) -> str:
        return f"{self.name}: {self.lowest:g} to {self.highest:g} V"


def supply_for(voltage: float, supplies: Iterable[Supply]) -> Supply:
    """Return V+ or V-. Never another one: VIO of a Digital Discovery, for example, also changes the level of its pins."""
    supplies, name = list(supplies), "V+" if voltage > 0 else "V-"
    found = next((supply for supply in supplies if supply.name == name), None)
    if not found:
        raise RuntimeError(f"This model has no supply {name}. It has: {'; '.join(map(str, supplies)) or 'none'}")
    if not found.lowest <= voltage <= found.highest:
        raise ValueError(f"{voltage:g} V is outside of the supply {found}")
    return found
