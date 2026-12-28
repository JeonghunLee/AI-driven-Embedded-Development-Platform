"""Take a board that works as the start of an own one: its blocks, what goes away with a block, and its fast tracks.

    pcb-python board_design.py blocks                                   # the blocks, one for each page of the circuit diagram
    pcb-python board_design.py remove "HDMI INTERFACE" --layout new.kicad_pcb
    pcb-python board_design.py circuit                                  # pull-up resistors and capacitors that are missing
    pcb-python board_design.py tracks                                   # what an own layout has to keep
    pcb-python board_design.py tracks --own new.kicad_pcb               # compare an own layout with it

pcb-python comes from "lnxdev-cli install copper", and the board from "lnxdev-cli install boards".
"""

from __future__ import annotations

import argparse
import heapq
import json
import math
import re
import shutil
import subprocess
import sys
import zipfile
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from itertools import count
from pathlib import Path
from xml.etree import ElementTree

POWER = re.compile(r"[AD]?GND|ESP_3V3$|V(CC|DD|BUS|MAIN|PP|IN|HDMI|SYS)|SOC_DVDD|LDO_|CAN_IO_|.*(VBUS|EARTH|SHIELD)")
PASSIVE = re.compile(r"(R|C|L|FB|FL|TP|RA)\d")
ALLOWED = 0.01  # of a bit: how different the lengths of an own board may be, if the reference is not worse; our own choice
NOT_MOUNTED = "not mounted"  # DNI in the list of parts: the place is there, but no part
NOT_BOUGHT = re.compile(r"(ACC|FID|LBL|LOGO|MH|PCB)\d+$|PCB$")  # in the list of parts, but not a part of the circuit
WITH_PULL_UP = ("TPD12S016",)  # chips with pull-up resistors inside, from their data sheets
PS_PER_MM = 5.9  # inside the board, permittivity 3.14; a track outside is faster


@dataclass(frozen=True)
class Group:
    """Tracks that must be equally long. The shorter one bit lasts, the more exact they have to be."""

    name: str
    nets: str  # a pattern for the whole name
    ends: tuple[str, str]  # the parts at both ends
    bit_ps: float


GROUPS = {
    "AM62A7": [
        *(Group(f"LPDDR4 byte {byte}", rf"LPDDR4_(DQ({'|'.join(str(8 * byte + bit) for bit in range(8))})|DMI{byte}|DQS{byte}_[NP])", ("U18", "U26"), 268) for byte in range(4)),
        Group("LPDDR4 clock and commands", r"LPDDR4_(CA\d|CKE\d|CK_[NP])", ("U18", "U26"), 536),
        Group("USB 0", r"SOC_USB0_D[PM]", ("U18", "L7"), 2083),
        Group("USB 1", r"SOC_USB1_D[PM]", ("U18", "L4"), 2083),
        Group("Camera", r"CSI0_RX(CLK)?[NP]\d?", ("U18", "U8"), 400),
        Group("HDMI", r"HDMI_(TX\d|CLK)[+-]", ("U13", "J5"), 673),
    ],
    "ESP32-S3": [Group("USB", r"GPIO(19|20)", ("U4", "J4"), 83333)],  # USB full speed, 12 Mbit/s
}  # fmt: skip

# The frames in the circuit diagram of a small board, which has all of them on one page.
BLOCKS = {
    "ESP32-S3": {
        "MODULE": "U4 R24 C1 C2 R5 C6",
        "USB TO UART": "J2 D1 D2 D3 D4 C3 U3 R7 R9 C11 R14 R16 R18 R19 C12",
        "AUTO PROGRAM": "Q1 Q2 R8 R10 R12 R13",
        "ESP USB": "J4 D7 D8 D9 D10 C15",
        "POWER": "U2 C7 C8 C9 C10 R11 D5",
        "RGB LED": "D6 R17",
        "BUTTONS": "SW1 SW2 C13 C14",
        "PIN HEADERS": "J1 J3",
    }
}


@dataclass
class Part:
    name: str
    text: str  # as in the layout
    pads: dict[str, str]  # the net of each pin
    places: dict[str, tuple[float, float, float, str]]  # x, y, radius, and layers of each pin
    block: str = ""


@dataclass
class Track:
    net: str
    length: float
    vias: int
    layers: dict[str, float]
    widths: dict[str, float]  # the length of each layer and width


@dataclass
class Removal:
    parts: list[Part]
    gone: list[str]  # nets that nobody needs any more
    free: dict[str, str]  # pins of the processor that are free now, and their nets
    open: dict[str, list[str]] = field(default_factory=dict)  # nets that end in the rest of the board, and the parts there
    power: dict[str, list[str]] = field(default_factory=dict)  # supplies with one chip or none left, which can be the one that makes them


def _numbers(text: str, key: str) -> list[float]:
    return [float(number) for number in re.search(rf"\({key} ([-\d. ]+)\)", text)[1].split()]


def _net(text: str) -> str:
    found = re.search(r'\(net (?:\d+ )?"([^"]*)"', text)
    return found[1] if found else ""


def _items(text: str, kind: str) -> list[str]:
    return re.findall(rf"\n\t\({kind}\n.*?\n\t\)", text, re.DOTALL)


def read_parts(text: str) -> dict[str, Part]:
    parts = {}
    for item in re.findall(r"\n\t\(footprint .*?\n\t\)", text, re.DOTALL):
        name = re.search(r'\(property "Reference" "([^"]*)"', item)[1]
        if not name:
            continue  # a mark or a hole
        x, y, *turned = _numbers(item[: item.index("(property")], "at")
        angle, pads, places = math.radians(turned[0] if turned else 0), {}, {}
        for pad in item.split("\n\t\t(pad ")[1:]:
            pin, (px, py, *_) = re.match(r'"([^"]*)"', pad)[1], _numbers(pad, "at")
            pads[pin] = _net(pad)
            places[pin] = (x + px * math.cos(angle) + py * math.sin(angle), y - px * math.sin(angle) + py * math.cos(angle),
                           max(_numbers(pad, "size")) / 2, re.search(r"\(layers ([^)]*)", pad)[1])  # fmt: skip
        parts[name] = Part(name, item, pads, places)
    return parts


def read_list(file: Path) -> dict[str, tuple[str, str]]:
    """Return the value and the number of the manufacturer of each part, from the list of parts. With several manufacturers, the first one counts."""
    space = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
    with zipfile.ZipFile(file) as archive:
        texts = ["".join(text.text or "" for text in entry.iter(f"{space}t")) for entry in ElementTree.fromstring(archive.read("xl/sharedStrings.xml"))]
        sheet = ElementTree.fromstring(archive.read("xl/worksheets/sheet1.xml"))
    rows = []
    for row in sheet.iter(f"{space}row"):
        cells = {}
        for cell in row.iter(f"{space}c"):
            value = cell.find(f"{space}v")
            if value is not None:
                cells[re.match(r"[A-Z]+", cell.get("r"))[0]] = texts[int(value.text)] if cell.get("t") == "s" else value.text
        rows.append(cells)
    first = next(number for number, row in enumerate(rows) if "Part Reference" in {title.strip() for title in row.values()})
    column = {title.strip(): letter for letter, title in rows[first].items()}
    number_of = column.get("Mfr_part_number") or column["Manufacturer Part #"]
    result = {}
    for row in rows[first + 1 :]:
        for name in row.get(column["Part Reference"], "").replace(",", " ").split():
            result.setdefault(name, (row.get(column["Value"], ""), row.get(number_of, "")))
    return result


def read_values(file: Path) -> dict[str, str]:
    """Return what to buy for each part: the number of the manufacturer, or the value if there is none."""
    return {name: NOT_MOUNTED if value == "DNI" else number or value for name, (value, number) in read_list(file).items()}


def find_blocks(parts: dict[str, Part], pages: dict[str, str]) -> None:
    """Give each part the page of the circuit diagram on which it is drawn.

    The balls of a large chip have names such as C5 too. So a name on several pages belongs to the page that also has the nets of the part.
    """
    nets = defaultdict(set)
    for part in parts.values():
        for net in part.pads.values():
            if net and not POWER.match(net):
                nets[net].add(part.name)
    words = {title: set(re.findall(r"[\w+#-]+", text)) for title, text in pages.items()}
    where = {name: [title for title, text in words.items() if any(word in text for word in (name, *(name + letter for letter in "ABCDEFGHIJ")))] for name in parts}
    for name in parts:  # glued to its value in the text, as in R2670E
        if not where[name]:
            where[name] = [title for title, text in pages.items() if re.search(rf"(?<![A-Z\d]){name}(?=\d+[.\d]*[EKMRUNPu]|DNI|[A-Z]{{2}})", text)]
    for name, titles in where.items():
        if len(titles) == 1:
            parts[name].block = titles[0]
    for _ in range(3):  # the neighbours get their pages in turn
        for name, titles in where.items():
            if len(titles) == 1 and parts[name].block:
                continue
            votes: Counter[str] = Counter({title: 0 for title in titles})
            own = [net for net in parts[name].pads.values() if net in nets]
            for net in own:
                for title in titles or words:
                    votes[title] += net in words[title]
                for other in nets[net] - {name}:
                    if parts[other].block and (not titles or parts[other].block in titles):
                        votes[parts[other].block] += 1
            if votes and votes.most_common(1)[0][1]:
                parts[name].block = votes.most_common(1)[0][0]
    for part in parts.values():
        part.block = part.block or "NOT FOUND"


class Design:
    def __init__(self, folder: Path, text: str = "") -> None:
        self.folder, self.name, self.values = folder, folder.name, {}
        self.ratings: dict[str, str] = {}  # the value of each part, such as 10K(1%)
        self.text = text or (folder / "board.kicad_pcb").read_text(encoding="utf-8")
        self.parts = read_parts(self.text)
        self.nets: dict[str, set[tuple[str, str]]] = defaultdict(set)
        for part in self.parts.values():
            for pin, net in part.pads.items():
                if net:
                    self.nets[net].add((part.name, pin))
        self.processor = max(self.parts.values(), key=lambda part: len(part.pads)).name
        self._segments, self._vias = defaultdict(list), defaultdict(list)
        for item in _items(self.text, "segment"):
            self._segments[_net(item)].append(item)
        for item in _items(self.text, "via"):
            self._vias[_net(item)].append(item)

    def read_diagram(self) -> None:
        """Read the pages of the circuit diagram, and the values of the parts."""
        command = [shutil.which("pcb-python") or sys.executable, str(Path(__file__).resolve()), "text", str(next(self.folder.glob("*SCH*.pdf")))]
        pages = json.loads(subprocess.run(command, check=True, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=120).stdout)
        bill = next(self.folder.glob("*BOM*.xlsx"))
        self.values = read_values(bill)
        self.ratings = {name: value for name, (value, _) in read_list(bill).items()}
        if self.name in BLOCKS:
            for block, names in BLOCKS[self.name].items():
                for name in names.split():
                    self.parts[name].block = block
            for name in re.findall(r"([A-Z]+\d+)\s+[\d.]+\w*(?:/\w+)?\(\d+%\)\(NC\)", "\n".join(pages)):  # an empty place, which is not in the list
                self.values.setdefault(name, NOT_MOUNTED)
            for part in self.parts.values():
                part.block = part.block or "NOT FOUND"
            return
        titles = read_titles(pages)
        find_blocks(self.parts, {title: pages[number - 1] for number, title in titles.items()})

    def blocks(self) -> dict[str, list[Part]]:
        found = defaultdict(list)
        for part in self.parts.values():
            found[part.block].append(part)
        return dict(found)

    def remove(self, blocks: list[str]) -> Removal:
        """Return what goes away with some blocks, and what has to be looked at in the rest."""
        known = self.blocks()
        if wrong := [block for block in blocks if block not in known]:
            raise ValueError(f"There is no block {wrong[0]!r}. The blocks are: {', '.join(sorted(known))}.")
        parts = [part for block in blocks for part in known[block] if part.name != self.processor]
        names = {part.name for part in parts}
        result = Removal(parts, [], {})
        for net in sorted({net for part in parts for net in part.pads.values() if net}):
            rest = {(name, pin) for name, pin in self.nets[net] if name not in names}
            consumers = sorted({name for name, _ in rest if not PASSIVE.match(name)})
            if not rest or len(rest) < 2 and not POWER.match(net):
                result.gone.append(net)
            if POWER.match(net):
                if len(consumers) < 2:
                    result.power[net] = consumers
                continue
            result.free |= {pin: net for name, pin in rest if name == self.processor and len(rest) == 1}
            if others := sorted({name for name, _ in rest} - ({self.processor} if len(rest) == 1 else set())):
                result.open[net] = others
        return result

    def layout_without(self, removal: Removal) -> str:
        """Return the layout without these parts and without the tracks that nobody needs any more."""
        text, gone = self.text, set(removal.gone)
        drop = {part.text for part in removal.parts}
        for net in gone:
            drop |= {*self._segments[net], *self._vias[net]}
        return re.sub(r"\n\t\((?:footprint |segment\n|via\n).*?\n\t\)", lambda item: "" if item[0] in drop else item[0], text, flags=re.DOTALL)

    def tracks_only(self) -> str:
        """Return the layout without its copper areas. KiCad gives them other distances when it imports them, and needs minutes for them."""
        return re.sub(r"\n\t\(zone\n.*?\n\t\)", "", self.text, flags=re.DOTALL)

    def track(self, net: str, ends: tuple[str, str]) -> Track:
        """Follow the copper from one part to the other. Branches do not count. With several ways, the longest one is taken."""
        ways: dict[tuple, list] = defaultdict(list)

        def join(one: tuple, two: tuple, length: float, layer: str, width: float) -> None:
            ways[one].append((two, length, layer, width))
            ways[two].append((one, length, layer, width))

        for item in self._segments[net]:
            start, end, layer = _numbers(item, "start"), _numbers(item, "end"), re.search(r'layer "([^"]+)"', item)[1]
            join(*((round(x, 3), round(y, 3), layer) for x, y in (start, end)), math.dist(start, end), layer, _numbers(item, "width")[0])
        points = list(ways)
        for number, item in enumerate(self._vias[net]):
            for point in points:
                if math.dist(point[:2], _numbers(item, "at")[:2]) < 0.03:
                    join(point, ("via", number), 0, "via", 0)
        pins = {(name, pin) for name, pin in self.nets[net] if name in ends}
        for name, pin in pins:
            x, y, radius, layers = self.parts[name].places[pin]
            for point in points:
                if f'"{point[2]}"' in layers and (away := math.dist(point[:2], (x, y))) < radius:
                    join(point, (name, pin), away, point[2], 0)
        found = [way for start in pins if start[0] == ends[0] for end in pins if end[0] == ends[1] if (way := _shortest(ways, start, end))]
        if not found:
            raise ValueError(f"{net} does not connect {ends[0]} and {ends[1]}.")
        length, steps = max(found)
        layers, widths = Counter(), Counter()
        for part, layer, width in steps:
            if layer != "via":
                layers[layer] += part
            if width:
                widths[f"{layer} {width:g}"] += part
        return Track(net, length, sum(layer == "via" for _, layer, _ in steps) // 2, dict(layers), dict(widths))

    def mounted(self, name: str) -> bool:
        return self.values.get(name) != NOT_MOUNTED

    def missing_pull_ups(self) -> list[str]:
        """Return the I2C lines between two mounted chips or connectors without a pull-up resistor. A resistor of 0 ohm is only a bridge."""
        missing = []
        for net in sorted(net for net in self.nets if re.search(r"(SDA|SCL)", net)):
            line, wait, chips, pulled = {net}, [net], set(), False
            while wait:
                for name in sorted({name for name, _ in self.nets[wait.pop()]}):
                    if not self.mounted(name) or name.startswith("TP"):
                        continue
                    if not re.match(r"R\d", name):
                        chips.add(name)
                        continue
                    others = set(self.parts[name].pads.values()) - line
                    if re.search(r"0R00|-070RL", self.values.get(name, "")):
                        line |= others
                        wait += others
                    else:
                        pulled = pulled or any(POWER.match(other) for other in others)
            pulled = pulled or any(self.values.get(name, "").startswith(WITH_PULL_UP) for name in chips)
            if len(chips) > 1 and not pulled:
                missing.append(net)
        return missing

    def supplies_without_capacitor(self, pins: int = 10) -> list[str]:
        """Return the supplies with at least so many pins of mounted parts, but no mounted capacitor."""
        mounted = {net: [name for name, _ in found if self.mounted(name)] for net, found in self.nets.items() if POWER.match(net)}
        return sorted(net for net, found in mounted.items() if len(found) >= pins and not any(re.match(r"C\d", name) for name in found))

    def differences_to_the_list(self) -> list[str]:
        """Return the parts that are only in the layout, or only in the list of parts."""
        return sorted(self.parts.keys() ^ {name for name in self.values if not NOT_BOUGHT.match(name)})

    def tracks(self, group: Group) -> list[Track]:
        return [self.track(net, group.ends) for net in sorted(self.nets) if re.fullmatch(group.nets, net)]

    def gap(self, net: str) -> float | None:
        """Return the distance between the two tracks of a pair in mm, on most of their way."""
        other = next((name for name in _partners(net) if name in self.nets), None)
        if not other:
            return None
        found: Counter[float] = Counter()
        for item in self._segments[net]:
            start, end, layer = _numbers(item, "start"), _numbers(item, "end"), re.search(r'layer "([^"]+)"', item)[1]
            middle = ((start[0] + end[0]) / 2, (start[1] + end[1]) / 2)
            beside = [_distance(middle, _numbers(two, "start"), _numbers(two, "end")) - (_numbers(item, "width")[0] + _numbers(two, "width")[0]) / 2
                      for two in self._segments[other] if f'layer "{layer}"' in two]  # fmt: skip
            if beside:
                found[round(min(beside), 3)] += math.dist(start, end)
        return found.most_common(1)[0][0] if found else None


def _partners(net: str) -> list[str]:
    """Return the possible names of the other track of a pair, such as USB_DM for USB_DP."""
    found = re.fullmatch(r"(.*)([P+])(\d*)", net)
    return [f"{found[1]}{other}{found[3]}" for other in ("N", "M", "-")] if found else []


def _distance(point: tuple[float, float], start: list[float], end: list[float]) -> float:
    """Return the distance of a point from a straight piece of track."""
    dx, dy = end[0] - start[0], end[1] - start[1]
    along = ((point[0] - start[0]) * dx + (point[1] - start[1]) * dy) / ((dx * dx + dy * dy) or 1)
    along = min(1.0, max(0.0, along))
    return math.dist(point, (start[0] + along * dx, start[1] + along * dy))


def _shortest(ways: dict, start: tuple, end: tuple) -> tuple[float, list] | None:
    order, seen = count(), set()
    queue = [(0.0, next(order), start, [])]
    while queue:
        length, _, point, steps = heapq.heappop(queue)
        if point == end:
            return length, steps
        if point in seen:
            continue
        seen.add(point)
        for other, part, layer, width in ways[point]:
            if other not in seen:
                heapq.heappush(queue, (length + part, next(order), other, [*steps, (part, layer, width)]))
    return None


def difference(tracks: list[Track]) -> float:
    """Return the largest difference in length in mm."""
    return max(track.length for track in tracks) - min(track.length for track in tracks)


def longer(text: str, net: str, more: float) -> str:
    """Return the layout with a detour in the longest piece of one track."""
    ends = {item: [tuple(map(float, re.search(rf"\({key} ([-\d.]+) ([-\d.]+)\)", item).groups())) for key in ("start", "end")]
            for item in re.findall(r"\n\t\(segment\n.*?\n\t\)", text, re.DOTALL) if f'"{net}"' in item}  # fmt: skip
    piece = max(ends, key=lambda item: sum(abs(one - two) for one, two in zip(*ends[item])))
    (x1, y1), (x2, y2) = ends[piece]
    length = ((x2 - x1) ** 2 + (y2 - y1) ** 2) ** 0.5
    side = (((length + more) / 2) ** 2 - (length / 2) ** 2) ** 0.5  # how far the corner of the detour is away
    corner = f"{(x1 + x2) / 2 - (y2 - y1) / length * side:.6f} {(y1 + y2) / 2 + (x2 - x1) / length * side:.6f}"
    return text.replace(piece, re.sub(r"\(end [^)]*\)", f"(end {corner})", piece) + re.sub(r"\(start [^)]*\)", f"(start {corner})", piece))


def compare(own: Design, reference: Design, group: Group) -> list[str]:
    """Return what is worse in an own layout than in the reference. A group that was removed is not missed."""
    ours, theirs = own.tracks(group), reference.tracks(group)
    if not ours:
        return []
    problems = []
    if missing := sorted({track.net for track in theirs} - {track.net for track in ours}):
        problems.append(f"{group.name}: {', '.join(missing)} missing")
    allowed = max(difference(theirs), ALLOWED * group.bit_ps / PS_PER_MM)
    if difference(ours) > allowed + 0.001:
        longest = max(ours, key=lambda track: track.length)
        problems.append(f"{group.name}: the lengths differ by {difference(ours):.2f} mm, allowed are {allowed:.2f} mm; the longest is {longest.net}")
    if len({track.vias for track in ours}) > len({track.vias for track in theirs}):
        problems.append(f"{group.name}: the tracks do not all have the same number of vias")
    return problems


def read_titles(pages: list[str]) -> dict[int, str]:
    """Return the number and the title of each page, from the field in its corner."""
    titles = {}
    for number, text in enumerate(pages, 1):
        if found := re.search(rf"\n([^\n]+?) *\n[A-E] *\n{number} {len(pages)}", text):
            titles[number] = found[1]
    return titles


def _table(titles: list[str], rows: list[list[object]]) -> str:
    return "\n".join(f"| {' | '.join(map(str, row))} |" for row in [titles, ["---"] * len(titles), *rows])


def describe_blocks(design: Design) -> str:
    rows = [[block, len(parts), " ".join(part.name for part in parts if not PASSIVE.match(part.name))] for block, parts in sorted(design.blocks().items())]
    return _table(["Block", "Parts", "Chips, connectors, and others"], rows)


def describe_removal(design: Design, blocks: list[str], removal: Removal) -> str:
    unknown = " ".join(sorted(part.name for part in design.parts.values() if part.block == "NOT FOUND"))
    return "\n\n".join([
        f"# {design.name} without {', '.join(blocks)}",
        f"## Remove these {len(removal.parts)} parts", _table(["Part", "Value or number"], [[part.name, design.values.get(part.name, "")] for part in removal.parts]),
        f"## Free pins of the processor {design.processor}", _table(["Pin", "Net"], [[pin, net] for pin, net in sorted(removal.free.items())]),
        "Look into the data sheet whether an unused pin stays open or needs a resistor.",
        "## Lines that end in the rest of the board", _table(["Net", "Still there"], [[net, " ".join(parts)] for net, parts in removal.open.items()]),
        "A bus such as I2C goes on without the block. An input that nobody drives any more needs a resistor or has to go too.",
        "## Supplies that may go too", _table(["Net", "Chip that is left"], [[net, " ".join(parts) or "none"] for net, parts in removal.power.items()]),
        "One chip that is left can be the regulator that makes this voltage.",
        "## Look at these parts yourself", f"Their page is not known: {unknown or 'none'}",
    ])  # fmt: skip


def describe_tracks(design: Design) -> str:
    rows = []
    for group in GROUPS[design.name]:
        tracks = design.tracks(group)
        first = tracks[0]
        gaps = {gap for track in tracks if (gap := design.gap(track.net)) is not None}
        rows.append([group.name, len(tracks), f"{min(track.length for track in tracks):.2f} to {max(track.length for track in tracks):.2f}",
                     f"{difference(tracks):.2f} mm = {difference(tracks) * PS_PER_MM:.1f} ps", " ".join(map(str, sorted({track.vias for track in tracks}))),
                     ", ".join(f"{name} mm: {length:.1f}" for name, length in first.widths.items()), " ".join(f"{gap:g}" for gap in sorted(gaps)) or "-"])  # fmt: skip
    titles = ["Tracks", "Number", "Length (mm)", "Largest difference", "Vias", "Layer, width, and length of the first one", "Distance in a pair (mm)"]
    return _table(titles, rows) + "\n\nWithout the length of the vias and of the wires inside the chips."


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--board", default="AM62A7", help="the reference board (default: AM62A7)")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("blocks", help="show the blocks")
    remove = commands.add_parser("remove", help="show what goes away with blocks")
    remove.add_argument("blocks", nargs="+", metavar="block")
    remove.add_argument("--layout", type=Path, help="save the layout without them as this file")
    commands.add_parser("circuit", help="show missing pull-up resistors and capacitors")
    tracks = commands.add_parser("tracks", help="show the fast tracks")
    tracks.add_argument("--own", type=Path, help="compare this layout with the reference")
    commands.add_parser("text", help="only for this program: the text of a PDF").add_argument("file", type=Path)
    args = parser.parse_args()
    if args.command == "text":
        from pypdf import PdfReader  # only in pcb-python

        print(json.dumps([page.extract_text() for page in PdfReader(args.file).pages]))
        return 0
    if not (program := shutil.which("pcb-python")):
        print("pcb-python is missing: lnxdev-cli install copper", file=sys.stderr)
        return 2
    folder = Path(program).parents[2] / "target_reference" / args.board  # it is in mcp/tools of the workspace
    if not (folder / "board.kicad_pcb").is_file():
        print(f"{folder} is missing: lnxdev-cli install boards", file=sys.stderr)
        return 2
    design = Design(folder)
    if args.command == "tracks":
        print(describe_tracks(design))
        if args.own:
            own = Design(folder, args.own.read_text(encoding="utf-8"))
            problems = [problem for group in GROUPS[design.name] for problem in compare(own, design, group)]
            print("\n" + ("\n".join(problems) or "The own layout is as good as the reference in these points."))
            return 1 if problems else 0
        return 0
    design.read_diagram()
    if args.command == "circuit":
        problems = [f"{net}: no pull-up resistor" for net in design.missing_pull_ups()] + [f"{net}: no capacitor" for net in design.supplies_without_capacitor()]
        problems += [f"{name}: only in the layout, or only in the list of parts" for name in design.differences_to_the_list()]
        print("\n".join(problems) or "Every I2C line has its pull-up resistor, every supply its capacitor, and all parts are in the list.")
        return 1 if problems else 0
    if args.command == "blocks":
        print(describe_blocks(design))
        return 0
    try:
        removal = design.remove(args.blocks)
    except ValueError as error:
        print(error, file=sys.stderr)
        return 2
    print(describe_removal(design, args.blocks, removal))
    if args.layout:
        with args.layout.open("x", encoding="utf-8", newline="\n") as file:  # never over an existing one
            file.write(design.layout_without(removal))
    return 0


if __name__ == "__main__":
    sys.exit(main())
