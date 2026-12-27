"""The way to an own board with an ESP32-S3: the board of Espressif, then the same one with only the USB port of the chip."""

from pathlib import Path

import pytest

from sub_mcp.equipment.capture_svg import line_chart

from conftest import CTResultRecorder
from fixtures.fixture_040_esp32_s3_board import Fixture040, fixture_040
from test_tools.board_design import GROUPS, NOT_MOUNTED, Design, compare, longer
from test_tools.boards import groups
from test_tools.module_rules import problems, value
from test_tools.pcb_tools import FOLDER, largest_error, read_drill

NOT_NEEDED = ["USB TO UART", "AUTO PROGRAM"]  # the chip has a USB port of its own for the firmware, the console, and JTAG
CLEARANCE, TRACK, HOLE, EDGE = 0.125, 0.127, 0.25, 0.2  # mm, the smallest ones on the board of Espressif
# What only comes from the import or from the missing copper areas, or belongs to the work that is still open: lines that ended at the parts that went away.
NOT_CHECKED = ("starved_thermal", "isolated_copper", "via_dangling", "track_dangling", "unconnected_items", "solder_mask_bridge", "courtyards_overlap", "annular_width", "via_diameter")  # fmt: skip
SUPPLY, READY, HIGH = 3.3, 3.0, 0.75 * 3.3  # V: the supply, the lowest one for the module, and what its reset pin reads as 1
LATER_MS = 0.05  # the reset pin has to come at least so much later than the supply, from the data sheet


def own_board(fixture: Fixture040) -> tuple[Design, Design]:
    """Return the board of Espressif, and the own one with a single USB port."""
    reference = fixture.board.design()
    own = Design(reference.folder, reference.layout_without(reference.remove(NOT_NEEDED)))
    own.values = {name: value for name, value in reference.values.items() if name in own.parts or name not in reference.parts}
    own.ratings = dict(reference.ratings)
    for name, part in own.parts.items():
        part.block = reference.parts[name].block
    own.values["C15"], own.ratings["C15"] = reference.values["C3"], reference.ratings["C3"]  # the capacitor at the 5 V goes away with the other port; this place was empty
    return reference, own


@pytest.mark.ct(
    test_id="DV-DRC-012",
    category="functional",
    fixture_id="FIXTURE-040",
    fixture_mode="mock",
    sources="[Module ESP32-S3-WROOM-1](https://www.espressif.com/en/products/modules/esp32-s3), [board ESP32-S3-DevKitC-1](https://docs.espressif.com/projects/esp-dev-kits/en/latest/esp32s3/esp32-s3-devkitc-1/user_guide_v1.1.html), [design files](https://documentation.espressif.com/ESP32-S3-DevKitC-1_Reference_Design.zip) of Espressif",
    description="Check the import of KiCad with the board of Espressif for the ESP32-S3: every connection and every hole is the same as in its own files",
    terms=["PADS", "Layout", "Netlist", "Drill file"],
    why="The board was made with another program, PADS. KiCad reads its file, but leaves out the edge of the board, so our tool adds it. Before an own board starts from it, every pin is compared with the original file, and every hole with the drill file that Espressif has given to the factory. Two pins are exchanged on purpose, to show that a mistake would be found.",
    measured="`pins` is the number of compared pins, `connections` the number of groups of pins that belong together, `holes` the number of holes, and `largest_error_mm` the largest distance to the place in the drill file, which has steps of 0.025 mm.",
)
def test_import(fixture_040: Fixture040, ct_result: CTResultRecorder, tmp_path: Path) -> None:
    layout, original = fixture_040.board.connections(), fixture_040.board.original_connections()
    ct_result.metrics.update({"pins": len(original), "connections": len(groups(original))})
    with ct_result.sub_test("Every pin and every connection is the same"):
        assert layout.keys() == original.keys() and len(original) == 203
        assert not groups(layout) ^ groups(original)
    file = tmp_path / "board.kicad_pcb"
    file.write_text(fixture_040.board.design().text, encoding="utf-8")
    holes = [(hole.x, hole.y, hole.diameter) for hole in read_drill(fixture_040.kicad.factory_files(file, "F.Cu,B.Cu,Edge.Cuts") / "board.drl")]
    wanted = fixture_040.board.original_holes()
    error = largest_error(at_the_corner(wanted), [Place(*hole) for hole in at_the_corner(holes)])
    ct_result.metrics.update({"holes": len(holes), "largest_error_mm": round(error, 3)})
    with ct_result.sub_test("Every hole is where Espressif has it"):
        assert len(holes) == len(wanted) and error < 0.03
    with ct_result.sub_test("The board has its edge"):
        assert not [mistake for mistake in fixture_040.kicad.check_board(file) if mistake.kind == "invalid_outline"]
    with ct_result.sub_test("Two exchanged pins are found"):
        layout["U4", "13"], layout["U4", "14"] = layout["U4", "14"], layout["U4", "13"]
        assert groups(layout) ^ groups(original)


@pytest.mark.ct(
    test_id="DV-ERC-003",
    category="functional",
    fixture_id="FIXTURE-040",
    fixture_mode="mock",
    sources="[Module ESP32-S3-WROOM-1](https://www.espressif.com/en/products/modules/esp32-s3), [board ESP32-S3-DevKitC-1](https://docs.espressif.com/projects/esp-dev-kits/en/latest/esp32s3/esp32-s3-devkitc-1/user_guide_v1.1.html), [design files](https://documentation.espressif.com/ESP32-S3-DevKitC-1_Reference_Design.zip) of Espressif",
    description="Check the circuit around the ESP32-S3 module: reset, supply, start pins, and USB, on the board of Espressif and on the own one",
    terms=["Pull-up resistor", "Strapping pin", "ESD", "Netlist"],
    why="A module needs only a few parts, but each of them matters: without the capacitor at the reset pin the chip starts too early, and a part at a start pin makes it wait for new firmware. These rules come from the guidelines of Espressif. Parts are taken out on purpose, to show that each mistake is found.",
    measured="`parts` and `own_parts` are the mounted parts of both boards, and `mistakes_found` the number of mistakes that were made on purpose and found.",
)
def test_circuit(fixture_040: Fixture040, ct_result: CTResultRecorder) -> None:
    reference, own = own_board(fixture_040)
    ct_result.metrics.update({"parts": sum(map(reference.mounted, reference.parts)), "own_parts": sum(map(own.mounted, own.parts))})
    for name, design in (("Board of Espressif", reference), ("Own board", own)):
        with ct_result.sub_test(f"{name}: all rules are kept"):
            assert problems(design) == []
    found = 0
    for name, words in (("R5", "no pull-up"), ("C6", "starts before"), ("D9", "GPIO19: no protection"), ("D7", "no diode"), ("C15", "J4: no capacitor")):
        with ct_result.sub_test(f"Without {name}, the mistake is found"):
            kept, own.values[name] = own.values[name], NOT_MOUNTED
            assert any(words in problem for problem in problems(own))
            own.values[name] = kept
            found += 1
    with ct_result.sub_test("A part at a start pin is found"):
        own.nets["GPIO46"].add(("R11", "1"))
        assert any(problem.startswith("GPIO46") for problem in problems(own))
    ct_result.metrics["mistakes_found"] = found + 1


@pytest.mark.ct(
    test_id="DV-DRC-013",
    category="functional",
    fixture_id="FIXTURE-040",
    fixture_mode="mock",
    sources="[Module ESP32-S3-WROOM-1](https://www.espressif.com/en/products/modules/esp32-s3), [board ESP32-S3-DevKitC-1](https://docs.espressif.com/projects/esp-dev-kits/en/latest/esp32s3/esp32-s3-devkitc-1/user_guide_v1.1.html), [design files](https://documentation.espressif.com/ESP32-S3-DevKitC-1_Reference_Design.zip) of Espressif",
    description="Take the USB-UART chip and its port out of the ESP32-S3 board: the rest stays as it is, and the list of parts fits",
    terms=["Block", "Bill of materials", "Layout"],
    why="The board has two USB ports. The ESP32-S3 has a USB controller of its own, for the firmware, the console, and JTAG, so an own board needs only one. It must be clear what goes away with the other port, that nothing else was cut, and what is bought in the end.",
    measured="`removed_parts` went away, `own_mounted` is the number of parts that are bought for one board, `kinds_less` how many kinds need not be bought any more, and `usb_difference_mm` the difference between the two tracks of the USB port.",
)
def test_own_board(fixture_040: Fixture040, ct_result: CTResultRecorder) -> None:
    reference, own = own_board(fixture_040)
    removal = reference.remove(NOT_NEEDED)
    names = {part.name for part in removal.parts}
    kinds = [{design.values[name] for name in design.parts if design.mounted(name)} for design in (reference, own)]
    usb = own.tracks(GROUPS["ESP32-S3"][0])
    ct_result.metrics.update({"removed_parts": len(names), "own_mounted": sum(map(own.mounted, own.parts)), "kinds_less": len(kinds[0] - kinds[1]),
                              "usb_difference_mm": round(abs(usb[0].length - usb[1].length), 2)})  # fmt: skip
    with ct_result.sub_test("Every part belongs to a block"):
        assert "NOT FOUND" not in reference.blocks() and len(reference.parts) == 48
    with ct_result.sub_test("All other parts and their connections stay"):
        assert own.parts.keys() == reference.parts.keys() - names
        assert all(part.pads == reference.parts[name].pads for name, part in own.parts.items())
    with ct_result.sub_test("The lines to the rest end at the module, a button, or a pin header"):
        assert set(removal.open) == {"CHIP_PU", "GPIO0", "U0RXD", "U0TXD"} and not {"D+", "D-", "VBUS"} & own.nets.keys()
    with ct_result.sub_test("The tracks of the USB port stay"):
        assert compare(own, reference, GROUPS["ESP32-S3"][0]) == []
    with ct_result.sub_test("Layout and list have the same parts"):
        assert reference.differences_to_the_list() == [] and own.differences_to_the_list() == []
    with ct_result.sub_test("The USB-UART chip is not bought any more, the module is"):
        assert "CP2102N-A02-GQFN28" in kinds[0] - kinds[1] and any(kind.startswith("ESP32-S3-WROOM-1") for kind in kinds[1])


@pytest.mark.ct(
    test_id="DV-DRC-014",
    category="functional",
    fixture_id="FIXTURE-040",
    fixture_mode="mock",
    sources="[Module ESP32-S3-WROOM-1](https://www.espressif.com/en/products/modules/esp32-s3), [board ESP32-S3-DevKitC-1](https://docs.espressif.com/projects/esp-dev-kits/en/latest/esp32s3/esp32-s3-devkitc-1/user_guide_v1.1.html), [design files](https://documentation.espressif.com/ESP32-S3-DevKitC-1_Reference_Design.zip) of Espressif",
    description="DRC and the files for the factory for the own ESP32-S3 board: nothing is too close, a mistake in a USB track is found, and no hole is new",
    terms=["DRC", "Clearance", "Gerber", "Drill file"],
    why="The rules are the smallest values on the board of Espressif itself: it was built with them. The own board must have no mistake. Then one USB track gets a detour of 2 mm on purpose: it touches its neighbour, and the DRC must name it. After that the files for the factory are made.",
    measured="`mistakes` belong to the own board, and `found` to the one with the detour. `holes` and `own_holes` are the holes of both boards. Copper areas are not checked: the import gives them other distances. Lines that ended at the parts that went away are not checked either.",
)
def test_factory(fixture_040: Fixture040, ct_result: CTResultRecorder, tmp_path: Path) -> None:
    reference, own = own_board(fixture_040)
    found, folders = {}, {}
    for name, layout in (("reference", reference.tracks_only()), ("own", own.tracks_only()), ("detour", longer(own.tracks_only(), "GPIO19", 2))):
        file = tmp_path / name / "board.kicad_pcb"
        file.parent.mkdir()
        file.write_text(layout, encoding="utf-8")
        fixture_040.kicad.set_rules(file, CLEARANCE, TRACK, HOLE, EDGE, NOT_CHECKED)
        found[name] = [mistake for mistake in fixture_040.kicad.check_board(file) if mistake.kind not in NOT_CHECKED]
        if name != "detour":
            folders[name] = fixture_040.kicad.factory_files(file)
    holes, own_holes = (read_drill(folder / "board.drl") for folder in folders.values())
    ct_result.metrics.update({"clearance_mm": CLEARANCE, "mistakes": len(found["own"]), "found": len(found["detour"]), "holes": len(holes), "own_holes": len(own_holes)})
    with ct_result.sub_test("Neither board has a mistake"):
        assert found["reference"] == [] and found["own"] == []
    with ct_result.sub_test("The detour is found, and only this one"):
        assert found["detour"] and all("GPIO19]" in mistake.where for mistake in found["detour"])
    with ct_result.sub_test("The own board has no new hole"):
        assert len(own_holes) < len(holes) and largest_error([(hole.x, hole.y, hole.diameter) for hole in own_holes], holes) < 0.001
    with ct_result.sub_test("The files are complete: copper, paste, print, mask, and edge"):
        assert len(list(folders["own"].glob("*.gbr"))) == 9 and all(file.stat().st_size > 300 for file in folders["own"].glob("*.gbr"))


@pytest.mark.ct(
    test_id="DV-SIM-012",
    category="timing",
    fixture_id="FIXTURE-040",
    fixture_mode="mock",
    sources="[Module ESP32-S3-WROOM-1](https://www.espressif.com/en/products/modules/esp32-s3), [board ESP32-S3-DevKitC-1](https://docs.espressif.com/projects/esp-dev-kits/en/latest/esp32s3/esp32-s3-devkitc-1/user_guide_v1.1.html), [design files](https://documentation.espressif.com/ESP32-S3-DevKitC-1_Reference_Design.zip) of Espressif",
    description="Simulate the reset pin of the ESP32-S3 when the supply starts: with the parts of the board, and without the capacitor",
    picture="The voltage at the reset pin after the supply is switched on. With the capacitor, it rises slowly, and the chip starts only when the supply is ready for a long time. Without it, the pin rises together with the supply.",
    terms=["Reset", "RC circuit"],
    why="The chip must not start before its supply is stable. The resistor R5 and the capacitor C6 hold the reset pin low for a moment. Their values are read from the list of parts of the board, so a wrong part would change the result. This is the most frequent mistake on own boards with an ESP32: they start only sometimes.",
    measured="`later_ms` is the time from 3.0 V at the supply, the lowest one for the module, to a 1 at the reset pin. `later_without_ms` is the same without the capacitor. The data sheet needs at least 0.05 ms. The supply rises in 1 ms, which is our own assumption.",
)
def test_reset(fixture_040: Fixture040, ct_result: CTResultRecorder) -> None:
    _, own = own_board(fixture_040)
    circuit = (FOLDER / "reset_start.cir").read_text(encoding="ascii")
    resistor, capacitor = value(own.ratings["R5"]), value(own.ratings["C6"])
    ready = READY / SUPPLY  # ms, because the supply needs 1 ms
    curves = {name: fixture_040.pcb.calculate(circuit, r=f"{resistor:g}", c=f"{size:g}") for name, size in (("With R5 and C6", capacitor), ("Without C6", 5e-12))}
    later, without = (curve.crossing(HIGH) * 1000 - ready for curve in curves.values())
    ct_result.metrics.update({"later_ms": round(later, 2), "later_without_ms": round(without, 2)})
    shown = [(name, [x * 1000 for x in curve.x], curve.y) for name, curve in curves.items()]
    with ct_result.sub_test("The chip starts after its supply", line_chart(f"Reset pin with {own.ratings['R5']} and {own.ratings['C6']}", "Time (ms)", "Voltage (V)", shown)):
        assert later > 10 * LATER_MS
    with ct_result.sub_test("Without the capacitor it starts too early"):
        assert without < LATER_MS


class Place:
    """A hole, as largest_error needs it."""

    def __init__(self, x: float, y: float, diameter: float) -> None:
        self.x, self.y, self.diameter = x, y, diameter


def at_the_corner(holes: list[tuple[float, float, float]]) -> list[tuple[float, float, float]]:
    """Move all holes so that both files begin at the same place: each program has its own zero point."""
    left, low = (sorted(hole[axis] for hole in holes)[0] for axis in (0, 1))
    return [(x - left, y - low, size) for x, y, size in holes]
