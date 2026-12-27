import re

from sub_mcp.equipment.capture_svg import line_chart


def test_names_in_the_legend_do_not_overlap_and_stay_inside():
    names = ["Track of TI, 41 ohm", "Wrong track, 80 ohm", "R1 = 1k"]
    svg = line_chart("Bits", "Time (ns)", "Voltage (V)", [(name, [0, 1], [0, 1]) for name in names])
    lines = [int(x) for x in re.findall(r'M(\d+) 40h18"', svg)]
    texts = [float(re.search(rf'<text x="([\d.]+)"[^>]*>{name}<', svg)[1]) for name in names]
    ends = [text + 6.5 * len(name) for text, name in zip(texts, names)]  # a letter of 12 px is about 6 px wide
    assert all(end < start for end, start in zip(ends, [*lines[1:], 900]))
