"""Reference boards of TI and Espressif. They work, so they show whether the PCB tools are right. Their designs are downloaded and never part of this repository.

lnxdev-cli install boards     # runs: python3 boards.py <workspace>/target_reference
"""

from __future__ import annotations

import io
import json
import math
import re
import shutil
import subprocess
import sys
import urllib.request
import zipfile
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from test_tools.board_design import Design


TENTH_MIL = 0.00254  # mm, the unit of the list for the factory
PADS_UNIT = 1 / 1_500_000  # mm, the unit in a file of PADS
ESPRESSIF = "https://documentation.espressif.com/api"


@dataclass(frozen=True)
class Source:
    title: str
    page: str  # where a person finds it
    address: str  # the file
    layout: str  # its name in the archive, or the name to save it
    license: str
    others: tuple[str, ...] = ()  # more files of the archive
    inside: tuple[str, str] | None = None  # an archive in the archive, and the file that is needed from it


SOURCES = {
    "AM62A7": Source(
        "SK-AM62A-LP, the starter kit of TI for the AM62A7", "https://www.ti.com/tool/SK-AM62A-LP", "https://www.ti.com/lit/zip/SPRR491", "PROC135A_BRD.BRD",
        "Terms of TI: for your own work, do not publish the files", ("PROC135A_BRD.ipc", "PROC135A_FAB.pdf", "PROC135A_SCH.pdf", "PROC135A_BOM.xlsx")),
    "ESP32-S3": Source(
        "ESP32-S3-DevKitC-1 v1.1, the development board of Espressif for the ESP32-S3", "https://docs.espressif.com/projects/esp-dev-kits/en/latest/esp32s3/esp32-s3-devkitc-1/user_guide_v1.1.html",
        "ESP32-S3-DevKitC-1_Reference_Design.zip", "PCB_ESP32-S3-DevKitC-1_V1.1_20220429.asc",
        "Terms of Espressif: for your own work, do not publish the files", ("SCH_ESP32-S3-DevKitC-1_V1.1_20221130.pdf", "BOM(V0.3)_ESP32-S3-DevKitC-1_XX_TTNNVV.xlsx"),
        ("Gerber_ESP32-S3-DevKitC-1_V1.1_20220429.zip", "nc.drl")),
}  # fmt: skip


def install(folder: Path) -> None:
    """Download each design, and let KiCad change it into its own format."""
    for name, source in SOURCES.items():
        target = folder / name
        if all((target / file).is_file() for file in ("board.kicad_pcb", *source.others, *(source.inside or ())[1:])):
            print(f"   {name} is already there")
            continue
        print(f"   {name}: {source.page}", flush=True)
        target.mkdir(parents=True, exist_ok=True)
        download = target / "download"
        with urllib.request.urlopen(_address(source.address), timeout=60) as answer, download.open("wb") as file:
            shutil.copyfileobj(answer, file)
        if zipfile.is_zipfile(download):
            with zipfile.ZipFile(download) as archive:
                for wanted in (source.layout, *source.others):
                    entry = next(entry for entry in archive.namelist() if entry.endswith(f"/{wanted}") and not entry.startswith("__MACOSX"))
                    (target / wanted).write_bytes(archive.read(entry))
                if source.inside:
                    entry = next(entry for entry in archive.namelist() if entry.endswith(f"/{source.inside[0]}") and not entry.startswith("__MACOSX"))
                    with zipfile.ZipFile(io.BytesIO(archive.read(entry))) as inner:
                        entry = next(entry for entry in inner.namelist() if entry.endswith(f"/{source.inside[1]}"))
                        (target / source.inside[1]).write_bytes(inner.read(entry))
            download.unlink()
        else:
            download.rename(target / source.layout)
        (target / "SOURCE.txt").write_text(f"{source.title}\n{source.page}\n{source.address}\nLicense: {source.license}\n", encoding="utf-8")
        if (target / "board.kicad_pcb").is_file():
            continue  # only other files were missing
        subprocess.run(["kicad-cli", "pcb", "import", "-o", "new.kicad_pcb", source.layout], cwd=target, check=True, stdin=subprocess.DEVNULL, capture_output=True, timeout=300)
        if source.layout.endswith(".asc"):
            new = target / "new.kicad_pcb"
            new.write_text(complete_pads(new.read_text(encoding="utf-8"), (target / source.layout).read_text(encoding="latin-1")), encoding="utf-8")
        (target / "new.kicad_pcb").rename(target / "board.kicad_pcb")  # only a complete one gets this name


def _address(name: str) -> str:
    """Return the address of a file. Espressif gives each of its files a number, which its web page asks for in the same way."""
    if name.startswith("https://"):
        return name
    with urllib.request.urlopen(f"{ESPRESSIF}/docCenter/getDocumentByFilePath?filePath={name}&requirePDF=true", timeout=60) as answer:
        found = json.load(answer)
    if not found.get("success"):
        raise RuntimeError(f"Espressif does not know {name} any more: {found.get('message')}")
    return f"{ESPRESSIF}/resource/doc/file/{found['result']['id']}/FILE/{name}"


def complete_pads(layout: str, original: str) -> str:
    """Correct what KiCad 10 leaves out when it imports a file of PADS: the edge of the board, and the inner copper of some pads.

    It also puts drawings for the factory on a copper layer that the board does not have. They are taken out.
    """
    layout = re.sub(r"\n\t\((?:gr_\w+|zone|segment)\n(?:(?!\n\t\)).)*?\(layer \"In\d+\.Cu\"\).*?\n\t\)", "", layout, flags=re.DOTALL)
    layout = re.sub(r'\n\t+\(layer "Inner"\n\t+\(shape \w+\)\n\t+\(size 0 0\)\n\t+\)', "", layout)
    name, x, y = re.search(r"(?m)^([A-Z]+\d+) +\S+ (-?\d+) (-?\d+) -?[\d.]+ ", original[original.index("*PART*") :]).groups()
    part = next(part for part in layout.split("\n\t(footprint ")[1:] if f'"Reference" "{name}"' in part)
    placed = [float(number) for number in re.search(r"\(at ([^)]*)\)", part)[1].split()]
    left, top = placed[0] - int(x) * PADS_UNIT, placed[1] + int(y) * PADS_UNIT

    def place(x: float, y: float) -> str:
        return f"{left + x * PADS_UNIT:.6f} {top - y * PADS_UNIT:.6f}"

    header = re.search(r"(?m)^\S+ +BOARD +(-?\d+) +(-?\d+) .*\n(?:CLOSED) +(\d+) .*\n", original)
    x0, y0 = int(header[1]), int(header[2])
    corners = [[int(number) for number in line.split()] for line in original[header.end() :].splitlines()[: int(header[3])]]
    items = []
    for one, two in zip(corners, corners[1:]):
        start, end = (place(x0 + corner[0], y0 + corner[1]) for corner in (one, two))
        middle = ""
        if len(one) > 2:  # an arc: its first angle and its length in tenths of a degree, and the square around its circle
            begin, length, x1, y1, x2, y2 = one[2:]
            angle, radius = math.radians((begin + length / 2) / 10), (x2 - x1) / 2
            middle = f"\n\t\t(mid {place(x0 + (x1 + x2) / 2 + radius * math.cos(angle), y0 + (y1 + y2) / 2 + radius * math.sin(angle))})"
        kind = "gr_arc" if middle else "gr_line"
        items.append(f'\n\t({kind}\n\t\t(start {start}){middle}\n\t\t(end {end})\n\t\t(stroke\n\t\t\t(width 0.05)\n\t\t\t(type solid)\n\t\t)\n\t\t(layer "Edge.Cuts")\n\t)')
    return layout.rstrip().removesuffix(")").rstrip() + "".join(items) + "\n)\n"


def folder_of(name: str) -> Path | None:
    """Return the folder of a board in target_reference of the workspace, if it was downloaded. pcb-python is in mcp/tools there."""
    program = shutil.which("pcb-python")
    folder = Path(program).parents[2] / "target_reference" / name if program else None
    return folder if folder and (folder / "board.kicad_pcb").is_file() else None


class Board:
    """The layout of a reference board."""

    def __init__(self, name: str) -> None:
        self.name, self._folder = name, folder_of(name)

    def connect(self) -> None:
        self._text = (self._folder / "board.kicad_pcb").read_text(encoding="utf-8")

    def disconnect(self) -> None:
        self._text = ""

    def design(self) -> Design:
        """Return the board with its blocks, as the start of an own one."""
        from test_tools.board_design import Design

        design = Design(self._folder, self._text)
        design.read_diagram()
        return design

    def connections(self) -> dict[tuple[str, str], str]:
        """Return the net of each pin in the layout."""
        found = {}
        for part in self._text.split("\n\t(footprint ")[1:]:
            name = re.search(r'\(property "Reference" "([^"]*)"', part)[1]
            for pad in part.split("\n\t\t(pad ")[1:]:
                pin, net = re.match(r'"([^"]*)"', pad)[1], re.search(r'\(net (?:\d+ )?"([^"]*)"\)', pad)
                if pin and net:
                    found[name, pin] = net[1]
        return found

    def original_connections(self) -> dict[tuple[str, str], str]:
        """Return the net of each pin from the file of PADS, read without KiCad."""
        text, pins = next(self._folder.glob("*.asc")).read_text(encoding="latin-1"), {}
        for signal in text[text.index("*ROUTE*") :].split("*SIGNAL* ")[1:]:
            for pair in re.findall(r"(?m)^([A-Z]+\d+)\.(\w+) +([A-Z]+\d+)\.(\w+) *$", signal):
                pins[pair[:2]] = pins[pair[2:]] = signal.split()[0]
        return pins

    def original_holes(self) -> list[tuple[float, float, float]]:
        """Return x, y, and diameter in mm of every hole in the drill file of Espressif. It has steps of 0.001 inch, so a place is exact to 0.013 mm."""
        found, size = [], 0.0
        for line in (self._folder / "nc.drl").read_text(encoding="ascii").splitlines():
            if tool := re.match(r"T\d+C([\d.]+)", line):
                size = float(tool[1]) * 25.4
            elif line.startswith("X"):  # a long hole has two places, from here to there; zeros at the end are left out
                numbers = [float(f"{number[:2]}.{number[2:]}") * 25.4 for number in re.findall(r"[XY](\d+)", line)]
                found.append((sum(numbers[::2]) / len(numbers[::2]), sum(numbers[1::2]) / len(numbers[1::2]), size))
        return found

    def factory_connections(self) -> dict[tuple[str, str], str]:
        """Return the net of each pin from the IPC-D-356 file, with which the factory tests the empty board."""
        file = next(self._folder.glob("*.ipc"))
        pins = {}
        for line in file.read_text(encoding="latin-1").splitlines():
            part = line[20:26].strip()
            if line[:3] in ("317", "327") and part and part != "VIA":
                pins[part, line[27:31].strip()] = line[3:17].strip()
        return pins

    def factory_holes(self) -> list[tuple[float, float, float]]:
        """Return x, y, and diameter in mm of every hole that TI has given to the factory. A long hole has the place of its middle."""
        text = next(self._folder.glob("*.ipc")).read_text(encoding="latin-1")
        found = re.findall(r"(?m)^3[16]7.{17}.*?D(\d{4})[PU].*?X([+-]\d+)Y([+-]\d+)", text)
        return [(int(x) * TENTH_MIL, int(y) * TENTH_MIL, int(size) * TENTH_MIL) for size, x, y in found]


def groups(pins: dict[tuple[str, str], str], none: str = "N/C") -> set[frozenset[tuple[str, str]]]:
    """Return which pins are connected with each other. The names of the nets do not matter."""
    found = defaultdict(set)
    for pin, net in pins.items():
        if net != none:
            found[net].add(pin)
    return {frozenset(group) for group in found.values() if len(group) > 1}


if __name__ == "__main__":
    install(Path(sys.argv[1]))
