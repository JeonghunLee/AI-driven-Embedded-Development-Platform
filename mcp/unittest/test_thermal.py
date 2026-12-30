"""The analysis of thermal images."""

import math
import subprocess
import sys

import pytest

from sub_mcp.equipment.board_parts import read_layout
from sub_mcp.equipment.thermal import Area, ThermalImage, final_temperature, read_csv


def image(hot=80.0):
    rows = [[25.0] * 10 for _ in range(6)]
    rows[2][3], rows[2][4], rows[5][9] = hot, 60.0, 50.0
    return ThermalImage(tuple(map(tuple, rows)))


def test_places_and_areas():
    board = image()
    assert board.hottest() == (80, 3, 2) and board.part(Area("a", 8, 4, 2, 2)).hottest() == (50, 1, 1)
    assert [(spot.x, spot.y, spot.pixels) for spot in board.hot_spots(40)] == [(3, 2, 2), (9, 5, 1)]
    assert board.hot_spots(80) == [] and board.rise_since(image(75)).hottest() == (5, 3, 2)
    with pytest.raises(ValueError, match="outside"):
        board.part(Area("a", 9, 0, 2, 1))
    with pytest.raises(ValueError, match="same number"):
        ThermalImage(((1.0, 2.0), (1.0,)))


def test_final_temperature():
    warm_up = [25 + 40 * (1 - math.exp(-second / 30)) for second in range(0, 60, 2)]
    assert final_temperature(warm_up, 2) == pytest.approx((65, 30))
    for values in ([25.0] * 9, [1.0, 2.0, 3.0]):
        with pytest.raises(ValueError):
            final_temperature(values, 1)


@pytest.mark.parametrize("separator, comma", [(",", "."), (";", ","), ("\t", ".")])
def test_files_of_camera_programs(tmp_path, separator, comma):
    lines = ["Emissivity" + separator + "0" + comma + "95"]
    lines += [separator.join(f"{value:.1f}".replace(".", comma) for value in row) + separator for row in image().rows]
    (tmp_path / "x.csv").write_text("\ufeff" + "\n".join(lines), encoding="utf-8")
    assert read_csv(tmp_path / "x.csv") == image()


def test_command(tmp_path):
    for name, hot in (("before", 30), ("board", 80)):
        (tmp_path / f"{name}.csv").write_text("\n".join(",".join(map(str, row)) for row in image(hot).rows))
    command = [sys.executable, "-m", "sub_mcp.equipment.thermal", "board.csv"]
    options = ["--before", "before.csv", "--area", "cpu=2,1,4,3", "--limit", "40", "--svg", "out/board.svg"]
    result = subprocess.run([*command, *options], cwd=tmp_path, capture_output=True, text=True, check=True)
    lines = result.stdout.splitlines()
    assert "highest 80.00 at x=3 y=2" in lines and "cpu 80.00" in lines and "cpu_rise 50.00" in lines and "hot_spots 2" in lines
    picture = (tmp_path / "out/board.svg").read_text(encoding="utf-8")
    assert picture.startswith("<svg") and ">cpu</text>" in picture and "80.0 °C" in picture
    result = subprocess.run([*command, "--area", "cpu=9,9,9,9"], cwd=tmp_path, capture_output=True, text=True)
    assert result.returncode == 2 and "the area cpu is outside" in result.stderr
    before = (tmp_path / "board.csv").read_bytes()
    result = subprocess.run([*command, "--svg", "out/../board.csv"], cwd=tmp_path, capture_output=True, text=True)
    assert result.returncode == 2 and "would overwrite" in result.stderr and (tmp_path / "board.csv").read_bytes() == before


LAYOUT = """(kicad_pcb (version 20240108)
  (gr_rect (start 100 50) (end 200 110) (layer "Edge.Cuts"))
  (footprint "lib:QFN" (layer "F.Cu") (at 135 75 90)
    (property "Reference" "U1" (at 0 0)) (property "Value" "Regulator \\"5V\\"" (at 0 0))
    (pad "1" smd rect (at -4 0 90) (size 2 1) (layers "F.Cu")) (pad "2" smd rect (at 4 0 90) (size 2 1) (layers "F.Cu")))
  (footprint "lib:R" (layer "F.Cu") (at 195 105) (fp_text reference "R1" (at 0 0)) (pad "1" smd rect (at 0 0) (size 2 2)))
  (footprint "lib:C" (layer "B.Cu") (at 110 60) (property "Reference" "C1" (at 0 0)) (pad "1" smd rect (at 0 0) (size 2 2)))
  (footprint "logo" (layer "F.Cu") (at 110 60) (property "Reference" "G1" (at 0 0))))
"""


def test_parts_of_a_layout(tmp_path):
    (tmp_path / "x.kicad_pcb").write_text(LAYOUT)
    top, below = read_layout(tmp_path / "x.kicad_pcb"), read_layout(tmp_path / "x.kicad_pcb", "bottom")
    assert (top.width, top.height, [part.name for part in top.parts], [part.name for part in below.parts]) == (100, 60, ["U1", "R1"], ["C1"])
    part = top.find("U1")  # turned by 90 degrees: it is high, not wide
    assert (part.left, part.top, part.right, part.bottom) == pytest.approx((34.5, 20, 35.5, 30)) and part.value.startswith("Regulator")
    assert (below.parts[0].left, below.parts[0].right) == (89, 91)  # seen from below
    assert top.nearest(35, 25) == (part, pytest.approx(0)) and top.nearest(38.5, 25) == (part, pytest.approx(3))
    for text, reason in (("(kicad_pcb", "not complete"), ("(x)", "not a layout"), ("(kicad_pcb)", "no outline")):
        (tmp_path / "bad.kicad_pcb").write_text(text)
        with pytest.raises(ValueError, match=reason):
            read_layout(tmp_path / "bad.kicad_pcb")


def test_a_hot_spot_gets_the_name_of_a_part(tmp_path):
    (tmp_path / "x.kicad_pcb").write_text(LAYOUT)
    (tmp_path / "board.csv").write_text("\n".join(",".join(map(str, row)) for row in image().rows))

    def run(*options):
        return subprocess.run([sys.executable, "-m", "sub_mcp.equipment.thermal", "board.csv", *options], cwd=tmp_path, capture_output=True, text=True)

    lines = run("-b", "x.kicad_pcb", "-p", "U1", "--limit", "40").stdout.splitlines()
    assert 'highest 80.00 at x=3 y=2, U1 (Regulator \\"5V\\")' in lines and "U1 80.00" in lines
    assert lines[-1].endswith("1 pixels, R1")
    assert "highest 80.00 at x=3 y=2, outside of the board" in run("-b", "x.kicad_pcb", "-v", "5,0,5,6").stdout
    for options, reason in ((["-p", "U1"], "need --board"), (["-b", "x.kicad_pcb", "-p", "C1"], "no part C1"), (["-b", "x.kicad_pcb", "-v", "5,0,9,6"], "outside")):
        refused = run(*options)
        assert refused.returncode == 2 and reason in refused.stderr


def test_a_hole_in_the_image_is_an_error_but_text_below_it_is_not(tmp_path):
    line = ";".join(["21,5"] * 8)
    file = tmp_path / "x.csv"
    file.write_text(f"Camera A\n{line}\n{line}\n\nhighest;21,5\n")
    assert len(read_csv(file).rows) == 2
    file.write_text(f"{line}\n{line.replace('21,5', 'nan?', 1)}\n{line}\n")
    with pytest.raises(ValueError, match="line 2"):
        read_csv(file)
