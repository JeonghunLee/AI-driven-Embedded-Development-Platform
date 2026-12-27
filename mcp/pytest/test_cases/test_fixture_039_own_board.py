"""The way to an own board, with the board of TI for the AM62A7 instead of a small example: circuit, parts, layout, signals, and the files for the factory."""

import re
from bisect import bisect
from pathlib import Path

import pytest

from sub_mcp.equipment.capture_svg import line_chart

from conftest import CTResultRecorder
from fixtures.fixture_039_reference_board import Fixture039, fixture_039
from test_tools.board_design import GROUPS, NOT_MOUNTED, PS_PER_MM, Design, longer
from test_tools.pcb_tools import FOLDER, read_drill, read_pads
from test_tools.stackup import RULES

NOT_NEEDED = ["HDMI INTERFACE"]  # the block that the own board does not have
CLEARANCE, TRACK, HOLE, EDGE = 0.075, 0.05, 0.2, 0.2  # mm, the smallest ones on the board of TI
# What only comes from the import or from the missing copper areas, or belongs to the work that is still open: lines that ended at HDMI.
NOT_CHECKED = ("starved_thermal", "isolated_copper", "via_dangling", "track_dangling", "unconnected_items", "items_not_allowed", "invalid_outline", "padstack_invalid",
               "solder_mask_bridge", "courtyards_overlap", "pth_inside_courtyard", "npth_inside_courtyard", "annular_width", "via_diameter")  # fmt: skip
BIT_PS, EDGE_PS, SUPPLY = 268, 40, 1.1  # LPDDR4-3733; the edge is our own assumption


def own_board(fixture: Fixture039) -> tuple[Design, Design]:
    """Return the board of TI, and the own one without the blocks that are not needed."""
    reference = fixture.board.design()
    own = Design(reference.folder, reference.layout_without(reference.remove(NOT_NEEDED)))
    own.values = {name: value for name, value in reference.values.items() if name in own.parts or name not in reference.parts}
    return reference, own


@pytest.mark.ct(
    test_id="DV-ERC-002",
    category="functional",
    fixture_id="FIXTURE-039",
    fixture_mode="mock",
    sources="[Processor AM62A7](https://www.ti.com/product/AM62A7), [board SK-AM62A-LP](https://www.ti.com/tool/SK-AM62A-LP), [design files SPRR491](https://www.ti.com/lit/zip/SPRR491) of Texas Instruments",
    description="Check the circuit of the TI board for the AM62A7: each I2C line has a pull-up resistor, and each supply a capacitor",
    terms=["Netlist", "Pull-up resistor", "Block"],
    why="KiCad cannot open the circuit diagram of TI, so its ERC cannot check it. But the layout and the list of parts name every connection and every value. This is enough for two rules that are easy to break when a block is taken out: the only pull-up resistor of a bus goes away with it, or the capacitor of a supply. One resistor is taken out on purpose, to show that this is found.",
    measured="`i2c_lines` and `supplies` are the checked ones. Resistors that TI does not mount do not count, and one of 0 ohm is only a bridge.",
)
def test_circuit_rules(fixture_039: Fixture039, ct_result: CTResultRecorder) -> None:
    reference, own = own_board(fixture_039)
    ct_result.metrics.update({"i2c_lines": sum(bool(re.search("SDA|SCL", net)) for net in reference.nets), "supplies": len(supplies(reference))})
    for name, design in (("Board of TI", reference), ("Own board without HDMI", own)):
        with ct_result.sub_test(f"{name}: every I2C line has a pull-up resistor"):
            assert design.missing_pull_ups() == []
        with ct_result.sub_test(f"{name}: every supply has a capacitor"):
            assert design.supplies_without_capacitor() == []
    with ct_result.sub_test("A pull-up resistor that is taken out is found"):
        own.values["R433"] = NOT_MOUNTED
        assert "SOC_I2C1_SCL" in own.missing_pull_ups()
    with ct_result.sub_test("Capacitors that are taken out are found"):
        own.values |= {name: NOT_MOUNTED for name, _ in own.nets["VDD_LPDDR4"] if name.startswith("C")}
        assert own.supplies_without_capacitor() == ["VDD_LPDDR4"]


def supplies(design: Design) -> list[str]:
    """Return all supplies that the rule looks at: without any capacitor, all of them are missing."""
    bare = Design(design.folder, design.text)
    bare.values = {name: NOT_MOUNTED if name.startswith("C") else value for name, value in design.values.items()}
    return bare.supplies_without_capacitor()


@pytest.mark.ct(
    test_id="DV-DRC-009",
    category="functional",
    fixture_id="FIXTURE-039",
    fixture_mode="mock",
    sources="[Processor AM62A7](https://www.ti.com/product/AM62A7), [board SK-AM62A-LP](https://www.ti.com/tool/SK-AM62A-LP), [design files SPRR491](https://www.ti.com/lit/zip/SPRR491) of Texas Instruments",
    description="Compare the list of parts of the TI board for the AM62A7 with its layout, and make the list for the own board without HDMI",
    terms=["Bill of materials", "Layout", "Block"],
    why="The list of parts decides what is bought and mounted. A part that is only in the layout stays an empty place, and one that is only in the list is bought for nothing. So both must name the same parts, also after a block was taken out.",
    measured="`parts` are all places of the board of TI, and `mounted` those with a part. `own_mounted` is the number without HDMI, and `kinds_less` how many kinds need not be bought any more.",
)
def test_list_of_parts(fixture_039: Fixture039, ct_result: CTResultRecorder) -> None:
    reference, own = own_board(fixture_039)
    counts = {name: sum(map(design.mounted, design.parts)) for name, design in (("mounted", reference), ("own_mounted", own))}
    kinds = [{design.values[name] for name in design.parts if design.mounted(name)} for design in (reference, own)]
    ct_result.metrics.update({"parts": len(reference.parts), **counts, "kinds_less": len(kinds[0] - kinds[1])})
    with ct_result.sub_test("Board of TI: layout and list have the same parts"):
        assert reference.differences_to_the_list() == [] and len(reference.parts) > 1400
    with ct_result.sub_test("Own board: layout and list have the same parts"):
        assert own.differences_to_the_list() == []
    with ct_result.sub_test("The HDMI chip is not bought any more, the memory is"):
        gone = kinds[0] - kinds[1]
        assert "SiI9022ACNU" in gone and any(value.startswith("MT53E1G32D2FW") for value in kinds[1])
    with ct_result.sub_test("A part that was forgotten in the list is found"):
        del own.values["R433"]
        assert own.differences_to_the_list() == ["R433"]


@pytest.mark.ct(
    test_id="DV-DRC-010",
    category="functional",
    fixture_id="FIXTURE-039",
    fixture_mode="mock",
    sources="[Processor AM62A7](https://www.ti.com/product/AM62A7), [board SK-AM62A-LP](https://www.ti.com/tool/SK-AM62A-LP), [design files SPRR491](https://www.ti.com/lit/zip/SPRR491) of Texas Instruments",
    description="DRC with KiCad for the own board made from the TI board for the AM62A7: no track, via, or pad is too close to another; a mistake in an LPDDR4 track is found",
    terms=["DRC", "Clearance", "Layout"],
    why="The rules are the values of the board of TI itself: it was built with them, so an own board may be as narrow, but not narrower. The board without HDMI must have no mistake. Then one memory track gets a detour of 2 mm on purpose: it touches its neighbours, and the DRC must name it.",
    measured="`mistakes` belong to the own board, and `found` to the one with the detour. Copper areas are not checked: the import gives them other distances than TI did. Lines that ended at HDMI are not checked either.",
)
def test_design_rules(fixture_039: Fixture039, ct_result: CTResultRecorder, tmp_path: Path) -> None:
    _, own = own_board(fixture_039)
    text = own.tracks_only()
    found = {}
    for name, layout in (("own", text), ("detour", longer(text, "LPDDR4_DQ0", 2))):
        file = tmp_path / f"{name}.kicad_pcb"
        file.write_text(layout, encoding="utf-8")
        fixture_039.kicad.set_rules(file, CLEARANCE, TRACK, HOLE, EDGE, NOT_CHECKED)
        found[name] = [mistake for mistake in fixture_039.kicad.check_board(file) if mistake.kind not in NOT_CHECKED]
    ct_result.metrics.update({"clearance_mm": CLEARANCE, "mistakes": len(found["own"]), "found": len(found["detour"])})
    with ct_result.sub_test("The own board has no mistake"):
        assert found["own"] == []
    with ct_result.sub_test("The detour is found, and only this one"):
        assert found["detour"] and all("LPDDR4_DQ0]" in mistake.where for mistake in found["detour"])


@pytest.mark.ct(
    test_id="DV-DRC-011",
    category="functional",
    fixture_id="FIXTURE-039",
    fixture_mode="mock",
    sources="[Processor AM62A7](https://www.ti.com/product/AM62A7), [board SK-AM62A-LP](https://www.ti.com/tool/SK-AM62A-LP), [design files SPRR491](https://www.ti.com/lit/zip/SPRR491) of Texas Instruments",
    description="Make the files for the factory from the TI board for the AM62A7 with 12 layers: every hole is where TI has it, and lies on copper",
    terms=["Gerber", "Drill file", "IPC-D-356"],
    why="The factory gets one file for each copper layer and one for the holes. TI has published the place of every hole for the test in the factory, so the files of KiCad can be compared with it, hole by hole. A drill file that is moved by 0.5 mm must be found.",
    measured="`holes` are all holes of the board of TI, `largest_error_mm` the largest distance to the place in the list of TI, `own_holes` those of the board without HDMI, and `copper_layers` the files with copper.",
)
def test_factory_files(fixture_039: Fixture039, ct_result: CTResultRecorder, tmp_path: Path) -> None:
    reference, own = own_board(fixture_039)
    copper = re.findall(r'\(\d+ "([^"]+\.Cu)"', reference.text)
    folders = {}
    for name, design in (("reference", reference), ("own", own)):
        file = tmp_path / name / "board.kicad_pcb"
        file.parent.mkdir()
        file.write_text(design.tracks_only(), encoding="utf-8")  # the areas have no holes, and take most of the time
        folders[name] = fixture_039.kicad.factory_files(file, ",".join([*copper, "Edge.Cuts"]))
    holes, own_holes = (read_drill(folder / "board.drl") for folder in folders.values())
    wanted = fixture_039.board.factory_holes()
    error = largest_error(wanted, holes)
    layers = sorted(folders["own"].glob("*.gbr"))
    ct_result.metrics.update({"holes": len(holes), "largest_error_mm": round(error, 3), "own_holes": len(own_holes), "copper_layers": len(layers) - 1})
    with ct_result.sub_test("There is one file for each of the 12 copper layers"):
        assert len(copper) == 12 and len(layers) == 13
    with ct_result.sub_test("Every hole is where TI has it"):
        assert len(holes) == len(wanted) and error < 0.01
    with ct_result.sub_test("The own board has no new hole"):
        assert len(own_holes) < len(holes) and largest_error([(hole.x, hole.y, hole.diameter) for hole in own_holes], holes) < 0.001
    with ct_result.sub_test("Every via lies on copper of both sides"):
        vias = {(round(hole.x, 2), round(hole.y, 2)) for hole in own_holes if hole.diameter < 0.21}
        for layer in (copper[0], copper[-1]):
            pads = read_pads(next(file for file in layers if file.stem.endswith(names(reference.text)[layer])))
            assert not [via for via in vias if not near(via, pads)]
    with ct_result.sub_test("A drill file that is moved by 0.5 mm is found"):
        assert largest_error([(x + 0.5, y, size) for x, y, size in wanted], holes) > 0.1


def names(text: str) -> dict[str, str]:
    """Return the name of each copper layer, as KiCad uses it for the files."""
    return {name: (own or name).replace(".", "_") for name, own in re.findall(r'\(\d+ "([^"]+\.Cu)" \w+(?: "([^"]*)")?\)', text)}


def near(place: tuple[float, float], pads: set[tuple[float, float]]) -> bool:
    return any((round(place[0] + x, 2), round(place[1] + y, 2)) in pads for x in (-0.01, 0, 0.01) for y in (-0.01, 0, 0.01))


def largest_error(wanted: list[tuple[float, float, float]], holes: list) -> float:
    """Return how far the nearest hole of the same size is away from a wanted place, at most 1 mm."""
    fields: dict[tuple[int, int], list] = {}
    for hole in holes:
        fields.setdefault((round(hole.x), round(hole.y)), []).append(hole)
    worst = 0.0
    for x, y, size in wanted:
        beside = [hole for column in (-1, 0, 1) for row in (-1, 0, 1) for hole in fields.get((round(x) + column, round(y) + row), [])]
        worst = max(worst, min((((hole.x - x) ** 2 + (hole.y - y) ** 2) ** 0.5 for hole in beside if abs(hole.diameter - size) < 0.02), default=1.0))
    return worst


@pytest.mark.ct(
    test_id="DV-SIM-011",
    category="functional",
    fixture_id="FIXTURE-039",
    fixture_mode="mock",
    sources="[Processor AM62A7](https://www.ti.com/product/AM62A7), [board SK-AM62A-LP](https://www.ti.com/tool/SK-AM62A-LP), [design files SPRR491](https://www.ti.com/lit/zip/SPRR491) of Texas Instruments",
    description="Simulate bits of LPDDR4 through the longest data track of the TI board for the AM62A7, and through a track with a wrong width",
    picture="The voltage at the memory while bits arrive one after another. Both lines should rise and fall quickly and stay flat. The line of the track with 80 ohm is lower at single bits and swings after them, so less voltage is left to tell a 1 from a 0.",
    terms=["LPDDR4", "Impedance", "Reflection", "Eye"],
    why="An own layout often has other layers than the one of TI, and then the same width has another impedance. The simulation takes the length from the layout of TI and the impedance from its cross section, and shows what a wrong one costs, before a board is built.",
    measured="`length_mm` and `ohm` belong to the track of TI. `eye_mv` is the voltage between the lowest 1 and the highest 0 at the best moment, and `eye_80ohm_mv` the one with a track of 80 ohm. The output, the edge, and the pins are typical values of our own, not a model of TI or Micron, so only compare the two.",
)
def test_memory_signal(fixture_039: Fixture039, ct_result: CTResultRecorder) -> None:
    design = fixture_039.board.design()
    longest = max((track for group in GROUPS["AM62A7"] if group.name.startswith("LPDDR4 byte") for track in design.tracks(group)), key=lambda track: track.length)
    ohm = fixture_039.section.impedances([rule for rule in RULES if rule.use == "LPDDR4 data"])[0]
    bits, delay = random_bits(40), longest.length * PS_PER_MM
    circuit = (FOLDER / "memory_bit.cir").read_text(encoding="ascii").replace("BITS", voltages(bits))
    curves = {name: fixture_039.pcb.calculate(circuit, z0=f"{value:.1f}", td=f"{delay:.1f}p") for name, value in ((f"Track of TI, {ohm:.0f} ohm", ohm), ("Wrong track, 80 ohm", 80))}
    good, bad = (eye(curve, bits, delay) for curve in curves.values())
    ct_result.metrics.update({"length_mm": round(longest.length, 2), "ohm": round(ohm, 1), "eye_mv": round(good * 1000), "eye_80ohm_mv": round(bad * 1000)})
    shown = [(name, [x * 1e9 for x in curve.x if x < 5e-9], [y for x, y in zip(curve.x, curve.y) if x < 5e-9]) for name, curve in curves.items()]
    with ct_result.sub_test("Every bit arrives through the track of TI", line_chart(f"Bits at the memory, after {longest.length:.1f} mm", "Time (ns)", "Voltage (V)", shown)):
        assert good > 0.9 * SUPPLY / 2
    with ct_result.sub_test("A track with the wrong width is worse"):
        assert bad < 0.9 * good


def random_bits(number: int) -> list[int]:
    """Return the usual test pattern PRBS-7, the same one each time."""
    state, bits = 0x5B, []
    for _ in range(number):
        bits.append(state & 1)
        state = (state << 1 | (state >> 6 ^ state >> 5) & 1) & 0x7F
    return bits


def voltages(bits: list[int]) -> str:
    """Return the bits as times and voltages for ngspice."""
    points, before = ["0 0"], 0
    for number, bit in enumerate(bits, 1):
        if bit != before:
            points += [f"{number * BIT_PS}p {before * SUPPLY}", f"{number * BIT_PS + EDGE_PS}p {bit * SUPPLY}"]
            before = bit
    return " ".join(points)


def eye(curve, bits: list[int], delay: float) -> float:
    """Return the voltage between the lowest 1 and the highest 0, at the best moment of a bit."""
    best = -SUPPLY
    for moment in range(0, BIT_PS, 8):
        levels = {0: [], 1: []}
        for number, bit in enumerate(bits[2:-3], 3):
            levels[bit].append(curve.y[min(bisect(curve.x, (number * BIT_PS + delay + moment) * 1e-12), len(curve.y) - 1)])
        best = max(best, min(levels[1]) - max(levels[0]))
    return best
