"""Draw the timing diagrams of the documents: docs/imgs/timing_*.svg.

timing_channels has a row for each run and for each channel; the color says which run uses it.

python scripts/draw_timing.py

Time goes to the right. Each device has its own row, so a pipeline with more devices has more rows. The signal is high
while a step uses the device. The arrows show the time in which nothing runs.
"""

from html import escape
from pathlib import Path

IMAGES = Path(__file__).parents[1] / "docs" / "imgs"
LEFT, SECOND, HEAD, ROW, HIGH, ARROWS, GAP = 104, 25, 34, 42, 28, 48, 14  # pixels
BLUE, PAUSE, INTERVAL, GREY, BLACK = "#1c7ed6", "#e8590c", "#9c36b5", "#495057", "#212529"

# name: pipelines, each with its name, its rows (device, steps with begin and end), its runs, its pauses, and its intervals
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
                  ("BD-A", [("flash", 5, 9), ("boot", 11, 14), ("measure", 17, 20), ("boot", 27, 30), ("measure", 33, 36)]),
                  ("digilent", [("measure", 17, 20), ("measure", 33, 36)])],
         [(0, 20), (25, 36)], [(9, 11), (14, 17), (25, 27), (30, 33)], [(20, 25)]),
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


# Which run uses which channel: the name of each RUN_ID, its color, when it was asked, and its steps
RUNS = [
    ("20260115-100000-PL-ESP32-Full", "#1c7ed6", "#a5d1f5", 0, [("build", 0, 8), ("flash", 8, 12), ("test", 12, 22)]),
    ("20260115-100002-PL-Sim-Linux", "#2f9e44", "#b2e2bd", 2, [("test", 2, 16)]),
    ("20260115-100004-CT-DIGILENT-005", "#9c36b5", "#e3bfec", 4, [("test", 4, 10)]),
    ("20260115-100006-PL-ESP32-Check", "#e8590c", "#ffd0b0", 6, [("test", 22, 31)]),
]
CHANNELS = [  # each with the number of the run, and from when until when it has the channel
    ("CI-ESP32-001", [(0, 0, 8)]),
    ("CD-ESP32-001", [(0, 8, 12)]),
    ("IF-TA-UART-ESP32", [(0, 0, 22), (3, 22, 31)]),
    ("IF-TA-JTAG-ESP32", [(0, 0, 22), (3, 22, 31)]),
    ("IF-EQ-USB-digilent", [(2, 4, 10)]),
    ("- wave generator", [(2, 4, 10)]), ("- oscilloscope", [(2, 4, 10)]),  # functions of the instrument: one job uses both at the same time
    ("IF-MO-UART-Sim-Linux", [(1, 2, 16)]),
]


def text(x: float, y: float, words: str, color: str = BLACK, anchor: str = "middle", weight: str = "normal", size: int = 14) -> str:
    return f'<text x="{x:g}" y="{y:g}" fill="{color}" text-anchor="{anchor}" font-weight="{weight}" font-size="{size}">{escape(words)}</text>'


def at(seconds: float) -> float:
    return LEFT + seconds * SECOND


def arrow(y: float, words: str, color: str, top: float, begin: float, end: float) -> list[str]:
    left, right = at(begin), at(end)
    return [
        *(f'<line x1="{x:g}" y1="{top:g}" x2="{x:g}" y2="{y + 6:g}" stroke="{color}" stroke-dasharray="4 3"/>' for x in (left, right)),
        f'<path d="M{left:g} {y:g} H{right:g} M{left + 7:g} {y - 4:g} L{left:g} {y:g} L{left + 7:g} {y + 4:g} M{right - 7:g} {y - 4:g} L{right:g} {y:g} L{right - 7:g} {y + 4:g}" fill="none" stroke="{color}" stroke-width="2"/>',
        text((left + right) / 2, y + 18, words, color, weight="bold", size=11),
        text((left + right) / 2, y + 32, f"{end - begin} s", color, weight="bold", size=12),
    ]


def draw(pipelines: list) -> str:
    end = max(stop for _, _, runs, _, _ in pipelines for _, stop in runs) + 1
    width = at(end) + 24
    axis = sum(HEAD + ROW * len(rows) + ARROWS + GAP for _, rows, *_ in pipelines)
    height = axis + 30
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width:g} {height}" width="{width:g}" height="{height}" font-family="Roboto, Arial, sans-serif">',
        f'<rect width="{width:g}" height="{height}" rx="6" fill="#ffffff"/>',
    ]
    for seconds in range(0, end + 1, 2):
        parts.append(f'<line x1="{at(seconds):g}" y1="{HEAD}" x2="{at(seconds):g}" y2="{axis + 5}" stroke="#e9ecef"/>')
        parts.append(text(at(seconds), axis + 20, f"{seconds} s", GREY, size=12))
    top = 0
    for name, rows, runs, pauses, intervals in pipelines:
        low = top + HEAD + ROW * len(rows)
        parts.append(text(LEFT - 14, top + 24, name, BLUE, "end", "bold", 15))
        for number, (begin, stop) in enumerate(runs, 1):
            parts.append(f'<rect x="{at(begin):g}" y="{top + 8}" width="{at(stop) - at(begin):g}" height="{low + ARROWS - top - 8}" fill="{BLUE}" fill-opacity="0.08"/>')
            parts.append(text((at(begin) + at(stop)) / 2, top + 25, f"RUN {number}", BLUE, weight="bold"))
        for index, (device, steps) in enumerate(rows):
            base = top + HEAD + ROW * (index + 1) - 6
            path = f"M{LEFT} {base}"
            for step, begin, stop in steps:
                path += f" H{at(begin):g} V{base - HIGH} H{at(stop):g} V{base}"
                parts.append(f'<rect x="{at(begin):g}" y="{base - HIGH}" width="{at(stop) - at(begin):g}" height="{HIGH}" fill="#a5d1f5"/>')
                parts.append(text((at(begin) + at(stop)) / 2, base - 9, step))
            parts.append(f'<path d="{path} H{at(end):g}" fill="none" stroke="{BLUE}" stroke-width="2"/>')
            parts.append(f'<rect x="10" y="{base - HIGH + 1}" width="{LEFT - 22}" height="{HIGH - 2}" rx="4" fill="{GREY}"/>')
            parts.append(text(LEFT / 2 - 1, base - 9, device, "#ffffff", weight="bold"))
        for begin, stop in pauses:
            parts += arrow(low + 8, "PAUSE IN RUN", PAUSE, top + HEAD, begin, stop)
        for begin, stop in intervals:
            parts += arrow(low + 8, "RUN INTERVAL", INTERVAL, top + HEAD, begin, stop)
        top = low + ARROWS + GAP
    parts.append(f'<path d="M{LEFT} {axis} H{at(end) + 10:g} m-8 -5 l8 5 l-8 5" fill="none" stroke="{GREY}" stroke-width="2"/>')
    parts.append(text(LEFT - 14, axis + 5, "Time", GREY, "end", "bold", 13))
    return "\n".join([*parts, "</svg>", ""])


def draw_channels() -> str:
    """Above: each run with its steps and its waiting time. Below: who uses each channel. Both have the same time."""
    left, end, bar, row = 262, 33, 26, 36
    x = lambda seconds: left + seconds * 22  # noqa: E731
    first = 40  # the first row of the runs
    second = first + row * len(RUNS) + 44
    axis = second + row * len(CHANNELS) + 6
    width, height = x(end) + 24, axis + 30
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width:g} {height}" width="{width:g}" height="{height}" font-family="Roboto, Arial, sans-serif">',
        f'<rect width="{width:g}" height="{height}" rx="6" fill="#ffffff"/>',
    ]
    for seconds in range(0, end + 1, 2):
        parts.append(f'<line x1="{x(seconds):g}" y1="{first - 6}" x2="{x(seconds):g}" y2="{axis + 5}" stroke="#e9ecef"/>')
        parts.append(text(x(seconds), axis + 20, f"{seconds} s", GREY, size=12))

    def add(top: float, begin: float, stop: float, words: str, color: str, fill: str, dashes: str = "") -> None:
        parts.append(f'<rect x="{x(begin):g}" y="{top:g}" width="{x(stop) - x(begin):g}" height="{bar}" rx="3" fill="{fill}" stroke="{color}" stroke-width="1.5"{dashes}/>')
        parts.append(text((x(begin) + x(stop)) / 2, top + 18, words, size=13))

    parts.append(text(12, first - 14, "RUN_ID: what runs", BLUE, "start", "bold", 15))
    for index, (name, color, fill, asked, steps) in enumerate(RUNS):
        top = first + row * index
        parts.append(text(left - 12, top + 18, name, color, "end", "bold", 13))
        if steps[0][1] > asked:
            add(top, asked, steps[0][1], "waits: its channels are busy", color, "#ffffff", ' stroke-dasharray="5 4"')
        for step, begin, stop in steps:
            add(top, begin, stop, step, color, fill)
    parts.append(text(12, second - 14, "Channel: its phase, and who uses it", BLUE, "start", "bold", 15))
    for index, (name, uses) in enumerate(CHANNELS):
        top = second + row * index
        parts.append(text(left - 12, top + 18, name, GREY, "end", "bold", 13))
        parts.append(f'<line x1="{left}" y1="{top + bar}" x2="{x(end):g}" y2="{top + bar}" stroke="#ced4da"/>')
        for run, begin, stop in uses:
            words = "busy: " + RUNS[run][0].split("-", 2)[2]
            add(top, begin, stop, "runs" if name.startswith("- ") else words if stop - begin > 7 else "busy", RUNS[run][1], RUNS[run][2])
    parts.append(f'<path d="M{left} {axis} H{x(end) + 10:g} m-8 -5 l8 5 l-8 5" fill="none" stroke="{GREY}" stroke-width="2"/>')
    parts.append(text(left - 12, axis + 5, "Time", GREY, "end", "bold", 13))
    return "\n".join([*parts, "</svg>", ""])


if __name__ == "__main__":
    (IMAGES / "timing_channels.svg").write_text(draw_channels(), encoding="utf-8", newline="\n")
    for name, pipelines in DIAGRAMS.items():
        (IMAGES / f"{name}.svg").write_text(draw(pipelines), encoding="utf-8", newline="\n")
        print(f"docs/imgs/{name}.svg")
