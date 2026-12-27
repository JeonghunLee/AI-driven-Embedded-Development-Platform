"""What the circuit around a module ESP32-S3-WROOM-1 needs, read from the layout and the list of parts.

The rules are from the "Hardware Design Guidelines" and the data sheet of Espressif for the ESP32-S3.
"""

from __future__ import annotations

import re

from test_tools.board_design import POWER, Design

MODULE = "U4"
START_PINS = ("GPIO3", "GPIO45", "GPIO46")  # their level at the start selects how the chip starts, so only the pin headers may be there
USB_PINS = ("GPIO19", "GPIO20")  # D- and D+ of the USB controller inside the chip
UNITS = {"": 1.0, "R": 1.0, "K": 1e3, "M": 1e6, "u": 1e-6, "n": 1e-9, "p": 1e-12}


def value(text: str) -> float:
    """Return a value such as 22.1K(1%) or 1uF/16V(10%) in ohm or farad."""
    found = re.match(r"([\d.]+)([RKMunp]?)", text)
    if not found:
        raise ValueError(f"{text!r} is not a value")
    return float(found[1]) * UNITS[found[2]]


def parts_between(design: Design, kind: str, one: str, two: set[str]) -> list[str]:
    """Return the mounted parts, such as "C" for capacitors, from one net to one of the others."""
    names = sorted({name for name, _ in design.nets.get(one, ()) if re.match(rf"{kind}\d", name) and design.mounted(name)})
    return [name for name in names if set(design.parts[name].pads.values()) & two - {one}]


def same_supply(design: Design, net: str) -> set[str]:
    """Return the net with everything that a mounted resistor of 0 ohm connects with it."""
    found, wait = {net}, [net]
    while wait:
        for name, _ in design.nets[wait.pop()]:
            if re.match(r"R\d", name) and design.mounted(name) and value(design.ratings[name]) == 0:
                more = set(design.parts[name].pads.values()) - found - {""}
                found |= more
                wait += more
    return found


def problems(design: Design) -> list[str]:
    """Return what is wrong, or nothing."""
    pins, found = design.parts[MODULE].pads, []
    supply, reset = same_supply(design, pins["2"]), pins["3"]
    if not parts_between(design, "R", reset, supply):
        found.append(f"{reset}: no pull-up resistor at the reset pin")
    if not parts_between(design, "C", reset, {"GND"}):
        found.append(f"{reset}: no capacitor at the reset pin, so the chip starts before its supply is ready")
    if not any(parts_between(design, "C", net, {"GND"}) for net in supply):
        found.append(f"{pins['2']}: no capacitor at the supply of the module")
    for net in START_PINS:
        if others := sorted({name for name, _ in design.nets[net]} - {MODULE, "J1", "J3"}):
            found.append(f"{net}: selects how the chip starts, but {', '.join(others)} is connected")
    for net in USB_PINS:
        if not parts_between(design, "D", net, {"GND"}):
            found.append(f"{net}: no protection against static electricity")
    for name in sorted(name for name, part in design.parts.items() if re.match(r"J\d", name) and re.search(r'"USB_', part.text)):
        net = design.parts[name].pads["1"]
        diodes = [part for part in parts_between(design, "D", net, set(design.nets)) if "GND" not in design.parts[part].pads.values()]
        behind = {other for part in diodes for other in design.parts[part].pads.values()} - {net}
        if not diodes:
            found.append(f"{name}: its 5 V has no diode, so it would feed another USB port")
        near = [part for supply_net in behind | {net} for part in parts_between(design, "C", supply_net, {"GND"}) if "USB" in design.parts[part].block]
        if not near:  # those of the voltage regulator do not count; two ports can share one
            found.append(f"{name}: no capacitor at its 5 V")
    for net in sorted(net for net in design.nets if POWER.match(net) and net != "GND"):
        chips = {name for name, _ in design.nets[net] if re.match(r"U\d", name)}
        if chips and not any(parts_between(design, "C", other, {"GND"}) for other in same_supply(design, net)):
            found.append(f"{net}: no capacitor")
    return found
