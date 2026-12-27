"""The places of the parts in a layout of KiCad (.kicad_pcb), for example to name the hot part in a thermal image. KiCad is not needed."""

import math
import re
from dataclasses import dataclass
from pathlib import Path

TOKEN = re.compile(r'"((?:[^"\\]|\\.)*)"|([()])|([^\s()"]+)')
SIDES = {"top": "F.Cu", "bottom": "B.Cu"}


@dataclass(frozen=True)
class Part:
    """The rectangle around the pads of a part, in millimeters from the top left corner of the board as the camera sees it."""

    name: str  # such as U1
    value: str
    left: float
    top: float
    right: float
    bottom: float

    def distance(self, x: float, y: float) -> float:
        """Return how far a point is away from the part, and 0 inside of it."""
        return math.hypot(max(self.left - x, 0, x - self.right), max(self.top - y, 0, y - self.bottom))


@dataclass(frozen=True)
class Layout:
    width: float  # in millimeters
    height: float
    parts: tuple[Part, ...]  # on one side

    def find(self, name: str) -> Part:
        if part := next((part for part in self.parts if part.name == name), None):
            return part
        raise ValueError(f"the layout has no part {name} on this side")

    def nearest(self, x: float, y: float) -> tuple[Part, float] | None:
        """Return the part at a place, or else the nearest one, with its distance. Of two parts at a place, the smaller one counts."""
        near = [(part.distance(x, y), (part.right - part.left) * (part.bottom - part.top), part.name, part) for part in self.parts]
        return (min(near)[3], min(near)[0]) if near else None


def _parse(text: str) -> list:
    """Return the lists of the file, such as ["at", "10", "20"]."""
    stack: list[list] = [[]]
    for quoted, bracket, word in TOKEN.findall(text):
        if bracket == "(":
            stack.append([])
        elif bracket == ")":
            if len(stack) < 2:
                raise ValueError("the layout has a closing bracket too many")
            done = stack.pop()
            stack[-1].append(done)
        else:
            stack[-1].append(word or quoted)
    if len(stack) != 1:
        raise ValueError("the layout is not complete")
    return stack[0]


def _all(entry: list, *names: str) -> list[list]:
    return [item for item in entry if isinstance(item, list) and item and item[0] in names]


def _numbers(entry: list, name: str) -> list[float]:
    found = _all(entry, name)
    return [float(value) for value in found[0][1:] if isinstance(value, str) and re.fullmatch(r"-?[\d.]+", value)] if found else []


def _text(footprint: list, name: str) -> str:
    for item in _all(footprint, "property", "fp_text"):  # fp_text: before KiCad 8
        if len(item) > 2 and str(item[1]).lower() == name:
            return item[2]
    return ""


def _outline(board: list) -> tuple[float, float, float, float]:
    points = []
    for item in _all(board, "gr_line", "gr_rect", "gr_arc", "gr_poly", "gr_circle"):
        if not any(layer[1:] == ["Edge.Cuts"] for layer in _all(item, "layer")):
            continue
        if item[0] == "gr_circle":
            (x, y), end = _numbers(item, "center"), _numbers(item, "end")
            radius = math.dist((x, y), end)
            points += [[x - radius, y - radius], [x + radius, y + radius]]
        points += [point for name in ("start", "mid", "end") if item[0] != "gr_circle" and (point := _numbers(item, name))]
        points += [[float(point[1]), float(point[2])] for corners in _all(item, "pts") for point in _all(corners, "xy")]
    if not points:
        raise ValueError("the layout has no outline on Edge.Cuts")
    xs, ys = zip(*points)
    if min(xs) == max(xs) or min(ys) == max(ys):
        raise ValueError("the outline on Edge.Cuts is not a surface")
    return min(xs), min(ys), max(xs), max(ys)


def read_layout(path: Path, side: str = "top") -> Layout:
    """Read the parts on one side of a board. The bottom is mirrored, because the camera sees it from below."""
    boards = _all(_parse(path.read_text(encoding="utf-8")), "kicad_pcb")
    if not boards:
        raise ValueError(f"{path} is not a layout of KiCad")
    left, top, right, bottom = _outline(boards[0])
    parts = []
    for footprint in _all(boards[0], "footprint", "module"):
        name, place, pads = _text(footprint, "reference"), _numbers(footprint, "at"), _all(footprint, "pad")
        if not name or not pads or not place or not any(layer[1:] == [SIDES[side]] for layer in _all(footprint, "layer")):
            continue  # such as a logo
        angle = math.radians(place[2] if len(place) > 2 else 0)
        xs, ys = [], []
        for pad in pads:
            x, y, *turned = _numbers(pad, "at")
            wide, high = _numbers(pad, "size")
            turn = math.radians(turned[0] if turned else 0)  # of the pad on the board, with the turn of the part in it
            half_x = (abs(wide * math.cos(turn)) + abs(high * math.sin(turn))) / 2
            half_y = (abs(wide * math.sin(turn)) + abs(high * math.cos(turn))) / 2
            pad_x = place[0] + x * math.cos(angle) + y * math.sin(angle) - left  # y counts down, so a turn is the other way round
            pad_y = place[1] - x * math.sin(angle) + y * math.cos(angle) - top
            xs += [pad_x - half_x, pad_x + half_x]
            ys += [pad_y - half_y, pad_y + half_y]
        first, last = min(xs), max(xs)
        if side == "bottom":
            first, last = right - left - last, right - left - first
        parts.append(Part(name, _text(footprint, "value"), first, min(ys), last, max(ys)))
    return Layout(right - left, bottom - top, tuple(parts))
