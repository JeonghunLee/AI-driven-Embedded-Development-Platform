"""Draw the timing diagrams of the documents: docs/imgs/timing_*.svg.

python scripts/draw_timing.py

Time goes down. Each device has its own lane, so a pipeline with more devices has more lanes. A box shows that a step
uses the device. The arrows show the time in which nothing runs.
"""

from html import escape
from pathlib import Path

IMAGES = Path(__file__).parents[1] / "docs" / "imgs"
AXIS, LANE, GUTTER, GAP, TOP, SECOND = 64, 130, 165, 24, 78, 15  # pixels
BLUE, PAUSE, INTERVAL, GREY, BLACK = "#1c7ed6", "#e8590c", "#9c36b5", "#495057", "#212529"

# name: pipelines, each with its name, its lanes (device, steps with begin and end), its runs, its pauses, and its intervals
DIAGRAMS = {
    "timing_pause": [
        ("PL-A", [("Server", [("build", 0, 5)]), ("BD-A", [("flash", 5, 9), ("boot", 11, 14), ("echo", 19, 21)])],
         [(0, 21)], [(9, 11), (14, 19)], []),
    ],
    "timing_interval": [
        ("PL-A", [("Server", [("build", 0, 5), ("build", 19, 21)]),
                  ("BD-A", [("flash", 5, 9), ("boot", 11, 14), ("flash", 21, 25), ("boot", 27, 30)])],
         [(0, 14), (19, 30)], [(9, 11), (25, 27)], [(14, 19)]),
    ],
    "timing_continuous": [
        ("PL-A", [("Server", [("build", 0, 5)]),
                  ("BD-A", [("flash", 5, 9), ("boot", 11, 14), ("boot", 21, 24), ("boot", 31, 34)])],
         [(0, 14), (19, 24), (29, 34)], [(9, 11), (19, 21), (29, 31)], [(14, 19), (24, 29)]),
    ],
    "timing_instrument": [
        ("PL-A", [("Server", [("build", 0, 5)]),
                  ("BD-A", [("flash", 5, 9), ("boot", 11, 14), ("measure", 14, 17), ("boot", 24, 27), ("measure", 27, 30)]),
                  ("digilent", [("measure", 14, 17), ("measure", 27, 30)])],
         [(0, 17), (22, 30)], [(9, 11), (22, 24)], [(17, 22)]),
    ],
    "timing_two_pipelines": [
        ("PL-A", [("Server", [("build", 0, 5)]),
                  ("BD-A", [("flash", 5, 9), ("boot", 11, 14), ("measure", 14, 17), ("boot", 24, 27), ("measure", 27, 30)]),
                  ("digilent", [("measure", 14, 17), ("measure", 27, 30)])],
         [(0, 17), (22, 30)], [(9, 11), (22, 24)], [(17, 22)]),
        ("PL-B", [("Server", [("build", 0, 4)]), ("BD-B", [("flash", 4, 9), ("boot", 9, 13), ("boot", 16, 20), ("boot", 23, 27)])],
         [(0, 13), (16, 20), (23, 27)], [], [(13, 16), (20, 23)]),
    ],
}  # fmt: skip


def text(x: float, y: float, words: str, color: str = BLACK, anchor: str = "middle", weight: str = "normal", size: int = 14) -> str:
    return f'<text x="{x:g}" y="{y:g}" fill="{color}" text-anchor="{anchor}" font-weight="{weight}" font-size="{size}">{escape(words)}</text>'


def at(seconds: float) -> float:
    return TOP + seconds * SECOND


def arrow(x: float, words: str, color: str, begin: float, end: float) -> list[str]:
    top, low = at(begin), at(end)
    return [
        f'<path d="M{x:g} {top:g} V{low:g} M{x - 4:g} {top + 7:g} L{x:g} {top:g} L{x + 4:g} {top + 7:g} M{x - 4:g} {low - 7:g} L{x:g} {low:g} L{x + 4:g} {low - 7:g}" fill="none" stroke="{color}" stroke-width="2"/>',
        text(x + 10, (top + low) / 2 + 5, f"{words} {end - begin} s", color, "start", "bold", 13),
    ]


def draw(pipelines: list) -> str:
    end = max(stop for _, _, runs, _, _ in pipelines for _, stop in runs) + 1
    width = AXIS + sum(LANE * len(lanes) + GUTTER + GAP for _, lanes, *_ in pipelines)
    height = at(end) + 14
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height:g}" width="{width}" height="{height:g}" font-family="Roboto, Arial, sans-serif">',
        f'<rect width="{width}" height="{height:g}" rx="6" fill="#ffffff"/>',
        text(AXIS - 12, TOP - 12, "Time", GREY, "end", "bold", 13),
    ]
    for seconds in range(0, end + 1, 2):
        parts.append(f'<line x1="{AXIS}" y1="{at(seconds):g}" x2="{width - GAP}" y2="{at(seconds):g}" stroke="#e9ecef"/>')
        parts.append(text(AXIS - 12, at(seconds) + 4, f"{seconds} s", GREY, "end", size=12))
    left = AXIS
    for name, lanes, runs, pauses, intervals in pipelines:
        gutter = left + LANE * len(lanes)
        parts.append(text((left + gutter) / 2, 24, name, BLUE, weight="bold", size=15))
        for number, (begin, stop) in enumerate(runs, 1):
            parts.append(f'<rect x="{left}" y="{at(begin):g}" width="{LANE * len(lanes) + GUTTER}" height="{at(stop) - at(begin):g}" fill="{BLUE}" fill-opacity="0.08"/>')
            parts.append(text(gutter + GUTTER - 8, at(begin) + 20, f"RUN {number}", BLUE, "end", "bold"))
        for index, (device, steps) in enumerate(lanes):
            x = left + LANE * index
            parts.append(f'<rect x="{x + 12}" y="38" width="{LANE - 24}" height="28" rx="4" fill="{GREY}"/>')
            parts.append(text(x + LANE / 2, 57, device, "#ffffff", weight="bold"))
            parts.append(f'<line x1="{x + LANE / 2:g}" y1="66" x2="{x + LANE / 2:g}" y2="{at(end):g}" stroke="#adb5bd" stroke-width="2"/>')
            for step, begin, stop in steps:
                parts.append(f'<rect x="{x + 22}" y="{at(begin):g}" width="{LANE - 44}" height="{at(stop) - at(begin):g}" fill="#a5d1f5" stroke="{BLUE}" stroke-width="2"/>')
                parts.append(text(x + LANE / 2, (at(begin) + at(stop)) / 2 + 5, step))
        for begin, stop in pauses:
            parts += arrow(gutter + 12, "PAUSE", PAUSE, begin, stop)
        for begin, stop in intervals:
            parts += arrow(gutter + 12, "INTERVAL", INTERVAL, begin, stop)
        left = gutter + GUTTER + GAP
    parts.append(f'<path d="M{AXIS} {TOP} V{at(end):g} m-5 -8 l5 8 l5 -8" fill="none" stroke="{GREY}" stroke-width="2"/>')
    return "\n".join([*parts, "</svg>", ""])


if __name__ == "__main__":
    for name, pipelines in DIAGRAMS.items():
        (IMAGES / f"{name}.svg").write_text(draw(pipelines), encoding="utf-8", newline="\n")
        print(f"docs/imgs/{name}.svg")
