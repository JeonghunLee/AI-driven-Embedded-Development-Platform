import re
import shutil
import subprocess
from pathlib import Path

import pytest

from sub_mcp.equipment.capture_svg import line_chart

from conftest import CTResultRecorder
from fixtures.fixture_039_reference_board import Fixture039, fixture_039
from test_tools.board_design import GROUPS, PS_PER_MM, Design, compare, difference
from test_tools.boards import groups
from test_tools.stackup import RULES


@pytest.mark.ct(
    test_id="DV-SIM-010",
    category="functional",
    fixture_id="FIXTURE-039",
    fixture_mode="mock",
    sources="[Processor AM62A7](https://www.ti.com/product/AM62A7), [board SK-AM62A-LP](https://www.ti.com/tool/SK-AM62A-LP), [design files SPRR491](https://www.ti.com/lit/zip/SPRR491) of Texas Instruments",
    description="Check our impedance calculation with the reference board of TI for the AM62A7: USB, HDMI, camera, and LPDDR4 tracks",
    picture="Each point is one kind of track of the reference board. The calculated impedance should lie on the line of the value that TI has ordered. The board works, so a point far away means that our calculation is wrong.",
    terms=["Impedance", "Cross section", "Differential pair", "LPDDR4"],
    why="The small examples show only that a tool works, not that it is right for a real board. TI has built this board, it works, and TI has published which impedance it ordered from the factory. So it is a yardstick for **our calculation**. The board itself is not judged. If our calculation is right here, it can be used for an own board.",
    measured="`largest_difference_percent` is the largest difference between our calculation and the value of TI, over 9 kinds of tracks. The factory itself allows about 10 %.",
)
def test_reference_impedance(fixture_039: Fixture039, ct_result: CTResultRecorder) -> None:
    rules = sorted(RULES, key=lambda rule: (rule.ohm, rule.outside))
    ohms = fixture_039.section.impedances(rules)
    wanted = [rule.ohm for rule in rules]
    ct_result.metrics["largest_difference_percent"] = round(max(abs(ohm / rule.ohm - 1) * 100 for ohm, rule in zip(ohms, rules)), 1)
    picture = line_chart("Tracks of the AM62A7 board of TI", "Ordered by TI (ohm)", "Impedance (ohm)", [("Ordered by TI", wanted, wanted), ("Calculated", wanted, ohms)])
    with ct_result.sub_test("All kinds of tracks are calculated", picture):
        assert len(ohms) == len(RULES)
    for rule, ohm in zip(rules, ohms):
        with ct_result.sub_test(f"{rule.use}: {rule.ohm} ohm"):
            assert ohm == pytest.approx(rule.ohm, abs=rule.tolerance)


@pytest.mark.ct(
    test_id="DV-DRC-006",
    category="functional",
    fixture_id="FIXTURE-039",
    fixture_mode="mock",
    sources="[Processor AM62A7](https://www.ti.com/product/AM62A7), [board SK-AM62A-LP](https://www.ti.com/tool/SK-AM62A-LP), [design files SPRR491](https://www.ti.com/lit/zip/SPRR491) of Texas Instruments",
    description="Check the import of KiCad with the reference board of TI for the AM62A7: every connection is the same as in the list of TI",
    terms=["Allegro", "Layout", "Netlist", "IPC-D-356"],
    why="To start with a board that works and change it, KiCad must first read it without a mistake. The board of TI was made with another program, Allegro. TI also publishes a list of all connections for the test in the factory, so every single pin can be compared. Two pins are exchanged on purpose, to show that a mistake would be found.",
    measured="`pins` is the number of compared pins, and `connections` the number of groups of pins that belong together.",
)
def test_reference_import(fixture_039: Fixture039, ct_result: CTResultRecorder) -> None:
    layout, original = fixture_039.board.connections(), fixture_039.board.factory_connections()
    ct_result.metrics.update({"pins": len(original), "connections": len(groups(original))})
    with ct_result.sub_test("No pin is lost"):
        assert layout.keys() == original.keys() and len(original) > 5000
    with ct_result.sub_test("Every connection is the same"):
        assert not groups(layout) ^ groups(original)
    with ct_result.sub_test("Two exchanged pins are found"):
        one, two = (next(pin for pin, net in layout.items() if net == name) for name in ("SOC_USB0_DP", "SOC_USB0_DM"))
        layout[one], layout[two] = layout[two], layout[one]
        assert groups(layout) ^ groups(original)


@pytest.mark.ct(
    test_id="DV-DRC-007",
    category="functional",
    fixture_id="FIXTURE-039",
    fixture_mode="mock",
    sources="[Processor AM62A7](https://www.ti.com/product/AM62A7), [board SK-AM62A-LP](https://www.ti.com/tool/SK-AM62A-LP), [design files SPRR491](https://www.ti.com/lit/zip/SPRR491) of Texas Instruments",
    description="Take a block out of the reference board of TI for the AM62A7: HDMI goes, and the rest stays as it is",
    terms=["Block", "Circuit diagram", "Layout", "Netlist"],
    why="An own board starts with the board of TI, and what is not needed is taken out. Then it must be clear which parts belong to a block, which pins of the processor become free, and that nothing else was cut. The pages of the circuit diagram of TI give the blocks, and the layout gives the connections.",
    measured="`parts_with_block_percent` is the share of parts whose page in the circuit diagram was found. `removed_parts` and `free_pins` belong to HDMI, and `lines_to_check` are its lines that end in the rest of the board.",
)
def test_reference_without_block(fixture_039: Fixture039, ct_result: CTResultRecorder, tmp_path: Path) -> None:
    design = fixture_039.board.design()
    blocks = design.blocks()
    known = 100 * (1 - len(blocks.get("NOT FOUND", [])) / len(design.parts))
    removal = design.remove(["HDMI INTERFACE"])
    names = {part.name for part in removal.parts}
    ct_result.metrics.update({"blocks": len(blocks.keys() - {"NOT FOUND"}), "parts_with_block_percent": round(known, 1), "removed_parts": len(names),
                              "free_pins": len(removal.free), "lines_to_check": len(removal.open)})  # fmt: skip
    with ct_result.sub_test("The parts are found in the circuit diagram"):
        assert known > 95
        assert [design.parts[name].block for name in ("U13", "J5", "U26", "U28")] == ["HDMI INTERFACE", "HDMI INTERFACE", "SOC LPDDR4 INTERFACE", "eMMC FLASH INTERFACE"]
    with ct_result.sub_test("The picture lines of the processor become free"):
        assert design.processor not in names and {f"SOC_VOUT0_DATA{bit}" for bit in range(16)} <= set(removal.free.values())
    file = tmp_path / "own.kicad_pcb"
    file.write_text(design.layout_without(removal), encoding="utf-8")
    own = Design(design.folder, file.read_text(encoding="utf-8"))
    with ct_result.sub_test("All other parts and their connections stay"):
        assert own.parts.keys() == design.parts.keys() - names
        assert all(part.pads == design.parts[name].pads for name, part in own.parts.items())
    with ct_result.sub_test("The other fast tracks stay"):
        assert not [problem for group in GROUPS["AM62A7"] for problem in compare(own, design, group)]
    with ct_result.sub_test("KiCad reads the smaller board"):
        command = [shutil.which("kicad-cli"), "pcb", "export", "pos", "--format", "csv", "-o", str(tmp_path / "parts.csv"), str(file)]
        subprocess.run(command, check=True, stdin=subprocess.DEVNULL, capture_output=True, timeout=120)
        listed = set(re.findall(r'^"?([A-Z]+\d+)"?,', (tmp_path / "parts.csv").read_text(), re.MULTILINE))
        assert "U18" in listed and not listed & names


@pytest.mark.ct(
    test_id="DV-DRC-008",
    category="functional",
    fixture_id="FIXTURE-039",
    fixture_mode="mock",
    sources="[Processor AM62A7](https://www.ti.com/product/AM62A7), [board SK-AM62A-LP](https://www.ti.com/tool/SK-AM62A-LP), [design files SPRR491](https://www.ti.com/lit/zip/SPRR491) of Texas Instruments",
    description="Measure the fast tracks of the reference board of TI for the AM62A7: LPDDR4, USB, camera, and HDMI",
    terms=["LPDDR4", "Skew", "Via", "Differential pair"],
    why="Signals that belong together must arrive together, so their tracks are equally long. These lengths are the values that an own layout has to keep, and TI has already solved them. One track is made 2 mm longer on purpose, to show that a mistake in an own layout would be found.",
    measured="The largest difference between the tracks of each group in ps, from pin to pin. The vias and the wires inside the chips are not included. LPDDR4 sends one bit in 268 ps.",
)
def test_reference_tracks(fixture_039: Fixture039, ct_result: CTResultRecorder) -> None:
    design = fixture_039.board.design()
    for group in GROUPS["AM62A7"]:
        tracks = design.tracks(group)
        ct_result.metrics[f"{group.name.lower().replace(' ', '_')}_ps"] = round(difference(tracks) * PS_PER_MM, 2)
        with ct_result.sub_test(f"{group.name}: all tracks are followed from pin to pin"):
            assert len(tracks) == {"USB 0": 2, "USB 1": 2, "HDMI": 8, "Camera": 10, "LPDDR4 clock and commands": 10}.get(group.name, 11)
    with ct_result.sub_test("A track that is 2 mm longer is found"):
        own = Design(design.folder, longer(design.text, "LPDDR4_DQ0", 2))
        problems = [problem for group in GROUPS["AM62A7"] for problem in compare(own, design, group)]
        assert len(problems) == 1 and problems[0].startswith("LPDDR4 byte 0") and problems[0].endswith("LPDDR4_DQ0")


def longer(text: str, net: str, more: float) -> str:
    """Return the layout with a detour in one track."""
    pieces = [item for item in re.findall(r"\n\t\(segment\n.*?\n\t\)", text, re.DOTALL) if f'"{net}"' in item]
    piece = max(pieces, key=lambda item: abs(_ends(item)[0][0] - _ends(item)[1][0]) + abs(_ends(item)[0][1] - _ends(item)[1][1]))
    (x1, y1), (x2, y2) = _ends(piece)
    length = ((x2 - x1) ** 2 + (y2 - y1) ** 2) ** 0.5
    side = (((length + more) / 2) ** 2 - (length / 2) ** 2) ** 0.5  # how far the corner of the detour is away
    corner = f"{(x1 + x2) / 2 - (y2 - y1) / length * side:.6f} {(y1 + y2) / 2 + (x2 - x1) / length * side:.6f}"
    first, second = re.sub(r"\(end [^)]*\)", f"(end {corner})", piece), re.sub(r"\(start [^)]*\)", f"(start {corner})", piece)
    return text.replace(piece, first + second)


def _ends(piece: str) -> list[tuple[float, float]]:
    return [tuple(map(float, re.search(rf"\({key} ([-\d.]+) ([-\d.]+)\)", piece).groups())) for key in ("start", "end")]
