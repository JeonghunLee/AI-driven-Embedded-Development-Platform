"""Draw captured signals as SVG pictures without extra packages. The tests in mcp/pytest can use it as well."""

from __future__ import annotations

import math
from collections.abc import Sequence
from html import escape
from itertools import groupby

COLORS = ("#257de0", "#f47230", "#2f9e44", "#7048e8")
_SURFACE, _INK, _MUTED, _GRID = "#ffffff", "#191919", "#666666", "#e6e6e6"
_WIDTH, _LEFT, _RIGHT, _TOP, _BOTTOM = 900, 72, 24, 56, 48
_FONT = "font-family=\"system-ui, sans-serif\""

Series = tuple[str, Sequence[float], Sequence[float]]

_LEGEND, _LETTER = 40, 7  # the line and the gap before and after a name in the legend, and the width of a letter


def _text(x: float, y: float, value: str, size: int = 12, color: str = _MUTED, anchor: str = "start") -> str:
    return f'<text x="{x:.1f}" y="{y:.1f}" font-size="{size}" fill="{color}" text-anchor="{anchor}">{escape(value)}</text>'


def _ticks(low: float, high: float, count: int = 5) -> list[float]:
    raw = (high - low) / count
    power = 10 ** math.floor(math.log10(raw))
    step = next(factor * power for factor in (1, 2, 5, 10) if factor * power >= raw)
    first = math.ceil(low / step - 1e-9)
    return [index * step for index in range(first, math.floor(high / step + 1e-9) + 1)]


def _thin(xs: Sequence[float], ys: Sequence[float], buckets: int = 400) -> list[tuple[float, float]]:
    """Keep the minimum and maximum of each bucket so that short peaks stay visible."""
    points = list(zip(xs, ys, strict=True))
    if len(points) <= 2 * buckets:
        return points
    size = math.ceil(len(points) / buckets)
    kept: list[tuple[float, float]] = []
    for start in range(0, len(points), size):
        bucket = points[start : start + size]
        kept += sorted({min(bucket, key=lambda point: point[1]), max(bucket, key=lambda point: point[1])})
    return kept


def _document(height: int, title: str, body: list[str]) -> str:
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {_WIDTH} {height}" width="{_WIDTH}" height="{height}" '
        f'role="img" aria-label="{escape(title, quote=True)}" {_FONT}>'
        f'<rect width="{_WIDTH}" height="{height}" fill="{_SURFACE}"/>'
        + _text(_LEFT, 24, title, 15, _INK)
        + "".join(body)
        + "</svg>\n"
    )


def line_chart(title: str, x_label: str, y_label: str, series: Sequence[Series], *, log_x: bool = False) -> str:
    """Draw one series for each color on one axis."""
    if not 1 <= len(series) <= len(COLORS):
        raise ValueError(f"A chart needs 1 to {len(COLORS)} series")
    height = 340
    all_x = [x for _, xs, _ in series for x in xs]
    all_y = [y for _, _, ys in series for y in ys]
    x_low, x_high = min(all_x), max(all_x)
    y_low, y_high = min(all_y), max(all_y)
    # A nearly flat signal keeps a readable scale instead of showing rounding errors.
    margin = max((y_high - y_low) * 0.08, max(abs(y_low), abs(y_high)) * 0.02, 1e-6)
    y_low, y_high = y_low - margin, y_high + margin
    scale = math.log10 if log_x else float
    x_span = scale(x_high) - scale(x_low) or 1

    def px(x: float) -> float:
        return _LEFT + (scale(x) - scale(x_low)) / x_span * (_WIDTH - _LEFT - _RIGHT)

    def py(y: float) -> float:
        return height - _BOTTOM - (y - y_low) / (y_high - y_low) * (height - _TOP - _BOTTOM)

    body = []
    for tick in _ticks(y_low, y_high):
        body.append(f'<path d="M{_LEFT} {py(tick):.1f}H{_WIDTH - _RIGHT}" stroke="{_GRID}"/>')
        body.append(_text(_LEFT - 8, py(tick) + 4, f"{tick:.6g}", anchor="end"))
    if log_x:
        x_ticks = [10.0**power for power in range(math.ceil(math.log10(x_low)), math.floor(math.log10(x_high)) + 1)]
    else:
        x_ticks = _ticks(x_low, x_high, 8)
    for tick in x_ticks:
        body.append(f'<path d="M{px(tick):.1f} {_TOP}V{height - _BOTTOM}" stroke="{_GRID}"/>')
        body.append(_text(px(tick), height - _BOTTOM + 18, f"{tick:.6g}", anchor="middle"))
    body.append(_text((_LEFT + _WIDTH - _RIGHT) / 2, height - 10, x_label, anchor="middle"))
    body.append(_text(_LEFT, 44, y_label))
    for index, (name, xs, ys) in enumerate(series):
        points = " ".join(f"{px(x):.1f},{py(y):.1f}" for x, y in _thin(xs, ys))
        body.append(
            f'<polyline points="{points}" fill="none" stroke="{COLORS[index]}" stroke-width="2" stroke-linejoin="round"/>'
        )
        if len(xs) <= 12:
            body += [
                f'<circle cx="{px(x):.1f}" cy="{py(y):.1f}" r="4" fill="{COLORS[index]}"/>'
                for x, y in zip(xs, ys, strict=True)
            ]
        if len(series) > 1:
            x = _WIDTH - _RIGHT - sum(_LEGEND + _LETTER * len(after) for after, _, _ in series[index:])
            body.append(f'<path d="M{x} 40h18" stroke="{COLORS[index]}" stroke-width="3"/>' + _text(x + 24, 44, name))
    return _document(height, title, body)


def bar_chart(title: str, x_label: str, y_label: str, ends: Sequence[float], values: Sequence[float]) -> str:
    """Draw one bar for each period of the same length, from 0, and below it the change to the period before as points.

    ends are the ends of the periods. The first one begins at 0.
    """
    if not values or len(ends) != len(values) or min(values) < 0 or max(values) <= 0:
        raise ValueError("A bar chart needs an end for each value, and values from 0")
    height, bottom, upper, lower = 520, 320, 380, 472  # of the bars, and of the points
    starts = [0.0, *ends[:-1]]
    high, average = max(values) * 1.12, sum(values) / len(values)
    changes = [(new - old) / old * 100 if old else 0.0 for old, new in zip(values, values[1:])]
    limit = max([abs(change) for change in changes] + [5.0]) * 1.15

    def px(x: float) -> float:
        return _LEFT + x / ends[-1] * (_WIDTH - _LEFT - _RIGHT)

    def py(y: float) -> float:
        return bottom - y / high * (bottom - _TOP)

    def pc(change: float) -> float:
        return (upper + lower) / 2 - change / limit * (lower - upper) / 2

    body = []
    for tick in _ticks(0, high, 10):
        body.append(f'<path d="M{_LEFT} {py(tick):.1f}H{_WIDTH - _RIGHT}" stroke="{_GRID}"/>' + _text(_LEFT - 8, py(tick) + 4, f"{tick:.6g}", anchor="end"))
    for tick in _ticks(-limit, limit, 4):
        color = _MUTED if abs(tick) < 1e-9 else _GRID
        body.append(f'<path d="M{_LEFT} {pc(tick):.1f}H{_WIDTH - _RIGHT}" stroke="{color}"/>' + _text(_LEFT - 8, pc(tick) + 4, f"{tick:+.6g}" if abs(tick) > 1e-9 else "0", anchor="end"))
    few = len(values) <= 20  # more numbers would lie on each other
    for tick in [0.0, *ends] if few else _ticks(0, ends[-1], 10):
        body.append(f'<path d="M{px(tick):.1f} {_TOP}V{bottom}M{px(tick):.1f} {upper}V{lower}" stroke="{_GRID}"/>')
        body += [_text(px(tick), y + 18, f"{tick:.3g}", anchor="middle") for y in (bottom, lower)]
    for start, end, value in zip(starts, ends, values):
        body.append(f'<rect x="{px(start) + 2:.1f}" y="{py(value):.1f}" width="{max(px(end) - px(start) - 4, 1):.1f}" height="{bottom - py(value):.1f}" fill="{COLORS[0]}"/>')
        if few:
            body.append(_text((px(start) + px(end)) / 2, bottom - 8, f"{value:.3g}", color=_SURFACE, anchor="middle"))
    body.append(f'<path d="M{_LEFT} {bottom}H{_WIDTH - _RIGHT}M{_LEFT} {_TOP}V{bottom}M{_LEFT} {upper}V{lower}" stroke="{_MUTED}"/>')
    body.append(f'<path d="M{_LEFT} {py(average):.1f}H{_WIDTH - _RIGHT}" stroke="{COLORS[2]}" stroke-width="2" stroke-dasharray="6 4"/>')
    body.append(f'<path d="M{_WIDTH - 140} 40h18" stroke="{COLORS[2]}" stroke-width="2" stroke-dasharray="6 4"/>' + _text(_WIDTH - _RIGHT, 44, f"Average: {average:.3g}", color=_INK, anchor="end"))
    places = [((px(start) + px(end)) / 2, pc(change), change) for start, end, change in zip(starts[1:], ends[1:], changes)]
    body.append(f'<polyline points="{" ".join(f"{x:.1f},{y:.1f}" for x, y, _ in places)}" fill="none" stroke="{COLORS[1]}" stroke-width="2"/>')
    for x, y, change in places:
        body.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="4" fill="{COLORS[1]}"/>')
        if few:
            body.append(_text(x + 7, y - 6 if change >= 0 else y + 14, f"{change:+.0f}" if round(change) else "0", color=_INK))
    body.append(_text(_LEFT, 44, y_label) + _text(_LEFT, upper - 10, "Change to the period before (%)"))
    body.append(_text((_LEFT + _WIDTH - _RIGHT) / 2, height - 10, x_label, anchor="middle"))
    return _document(height, title, body)


def logic_chart(title: str, rows: Sequence[tuple[str, Sequence[int | str]]], sample_rate: float) -> str:
    """Draw digital levels, one row for each pin: 0, 1, "x" (unknown) as a box, and "z" (not driven) as a dashed line in the middle."""
    count = len(rows[0][1])
    row_height = 26
    height = _TOP + row_height * len(rows) + _BOTTOM
    bottom = height - _BOTTOM
    total = count / sample_rate * 1e6

    def px(index: float) -> float:
        return _LEFT + index / count * (_WIDTH - _LEFT - _RIGHT)

    body = []
    for tick in _ticks(0, total, 8):
        x = _LEFT + tick / total * (_WIDTH - _LEFT - _RIGHT)
        body.append(f'<path d="M{x:.1f} {_TOP - 8}V{bottom}" stroke="{_GRID}"/>')
        body.append(_text(x, bottom + 18, f"{tick:.6g}", anchor="middle"))
    body.append(_text((_LEFT + _WIDTH - _RIGHT) / 2, height - 10, "Time (µs)", anchor="middle"))
    for row, (name, levels) in enumerate(rows):
        low = _TOP + row_height * (row + 1) - 8
        y = [low, low - row_height + 12]
        path, marks, index, driven = [], [], 0, False
        for level, same in groupby(levels):
            left, index = px(index), index + sum(1 for _ in same)
            right = px(index)
            if level in ("x", "z"):
                marks.append(_not_a_level(str(level), left, right, *y))
            else:
                path.append(f"{'V' if driven else f'M{left:.1f} '}{y[level]}H{right:.1f}")
            driven = level not in ("x", "z")
        body.append(f'<path d="{"".join(path)}" fill="none" stroke="{COLORS[0]}" stroke-width="2"/>' if path else "")
        body += marks
        body.append(_text(_LEFT - 8, low - 3, name, anchor="end"))
    return _document(height, title, body)


def _not_a_level(level: str, left: float, right: float, low: float, high: float) -> str:
    """Draw a part of a digital signal that is neither 0 nor 1, with its letter if there is space."""
    middle, width = (low + high) / 2, max(right - left, 1.5)  # so that a short one stays visible
    if level == "x":
        mark = f'<rect x="{left:.1f}" y="{high}" width="{width:.1f}" height="{low - high}" fill="{COLORS[1]}" fill-opacity="0.35" stroke="{COLORS[1]}"/>'
    else:
        mark = f'<path d="M{left:.1f} {middle}h{width:.1f}" stroke="{COLORS[3]}" stroke-width="2" stroke-dasharray="5 3"/>'
    return mark + (_label((left + right) / 2, middle + 4, level.upper(), "middle") if width >= 16 else "")


def time_chart(title: str, rows: Sequence[tuple[str, float, float]], end: float) -> str:
    """Draw one bar for each (name, begin, seconds), on an axis from 0 to the end."""
    left, row_height = 250, 24
    height = _TOP + row_height * len(rows) + _BOTTOM
    bottom = height - _BOTTOM
    scale = (_WIDTH - left - _RIGHT - 50) / max(end, 1e-9)  # 50 for the text behind the last bar
    body = []
    for tick in _ticks(0, end, 8):
        x = left + tick * scale
        body.append(f'<path d="M{x:.1f} {_TOP - 8}V{bottom}" stroke="{_GRID}"/>' + _text(x, bottom + 18, f"{tick:.6g}", anchor="middle"))
    body.append(_text((left + _WIDTH - _RIGHT) / 2, height - 10, "Time (s)", anchor="middle"))
    for row, (name, begin, seconds) in enumerate(rows):
        x, y, width = left + begin * scale, _TOP + row_height * row, max(seconds * scale, 2)
        body.append(f'<rect x="{x:.1f}" y="{y}" width="{width:.1f}" height="14" rx="2" fill="{COLORS[0]}"/>')
        body.append(_text(left - 8, y + 11, name if len(name) <= 34 else name[:33] + "…", anchor="end"))
        body.append(_text(x + width + 5, y + 11, f"{seconds:.2f}", color=_INK))
    return _document(height, title, body)


_HEAT = ((255, 243, 232), (247, 178, 122), (214, 96, 28), (92, 28, 4))  # one hue, from light (cold) to dark (hot)


def _heat(part: float) -> str:
    position = min(max(part, 0), 1) * (len(_HEAT) - 1)
    index = min(int(position), len(_HEAT) - 2)
    share = position - index
    red, green, blue = (round(low + (high - low) * share) for low, high in zip(_HEAT[index], _HEAT[index + 1]))
    return f"#{red:02x}{green:02x}{blue:02x}"


def heat_map(
    title: str, rows: Sequence[Sequence[float]], areas: Sequence[tuple[str, int, int, int, int]] = (), unit: str = "°C"
) -> str:
    """Draw a thermal image with its scale, its hottest pixel, and named areas (name, x, y, width, height)."""
    across, down = len(rows[0]), len(rows)
    low, high = min(map(min, rows)), max(map(max, rows))
    span = max(high - low, 5)  # so that the noise of a cold board does not look like a hot spot
    size = math.ceil(max(across / 160, down / 120))  # a cell can stand for several pixels and shows the hottest one
    scale = min((_WIDTH - _LEFT - 110) / across, 560 / down)
    left, top, height = _LEFT, _TOP, _TOP + down * scale + _BOTTOM
    body = [f'<g shape-rendering="crispEdges" transform="translate({left} {top}) scale({scale:.5f})">']
    for y in range(0, down, size):
        row = [max(max(line[x : x + size]) for line in rows[y : y + size]) for x in range(0, across, size)]
        colors, start = [_heat(round((value - low) / span, 2)) for value in row], 0
        for index in range(1, len(colors) + 1):  # neighbors of the same color are one rectangle
            if index == len(colors) or colors[index] != colors[start]:
                width = min(index * size, across) - start * size
                body.append(f'<path d="M{start * size} {y}h{width}v{min(size, down - y)}h-{width}z" fill="{colors[start]}"/>')
                start = index
    body.append("</g>")
    for name, x, y, width, tall in areas:
        px, py = left + x * scale, top + y * scale
        body.append(f'<rect x="{px:.1f}" y="{py:.1f}" width="{width * scale:.1f}" height="{tall * scale:.1f}" fill="none" stroke="{_SURFACE}" stroke-width="4"/>')
        body.append(f'<rect x="{px:.1f}" y="{py:.1f}" width="{width * scale:.1f}" height="{tall * scale:.1f}" fill="none" stroke="{_INK}" stroke-width="1.5"/>')
        body.append(_label(px + 2, py - 5 if py > top + 16 else py + tall * scale + 15, name))
    value, y, x = max((value, -y, -x) for y, row in enumerate(rows) for x, value in enumerate(row))
    px, py = left + (0.5 - x) * scale, top + (0.5 - y) * scale
    for color, thick in ((_SURFACE, 5), (_INK, 2)):
        body.append(f'<path d="M{px - 9:.1f} {py:.1f}h18M{px:.1f} {py - 9:.1f}v18" stroke="{color}" stroke-width="{thick}"/>')
    near_edge = px > left + across * scale - 80
    body.append(_label(px - 14 if near_edge else px + 14, py + 4, f"{value:.1f} {unit}", "end" if near_edge else "start"))
    bar, tall = left + across * scale + 24, down * scale
    for index in range(50):
        body.append(f'<rect x="{bar:.1f}" y="{top + tall * index / 50:.1f}" width="14" height="{tall / 50 + 0.5:.1f}" fill="{_heat(1 - index / 49)}"/>')
    for tick in _ticks(low, low + span):
        body.append(_text(bar + 20, top + tall * (1 - (tick - low) / span) + 4, f"{tick:.6g}"))
    body.append(_text(bar, top - 10, unit))
    body.append(_text(left, height - 20, f"{across} x {down} pixels, + marks the hottest one"))
    return _document(round(height), title, body)


def _label(x: float, y: float, value: str, anchor: str = "start") -> str:
    """A text that can be read on every color."""
    text = _text(x, y, value, 13, _INK, anchor)
    return text.replace("<text ", f'<text stroke="{_SURFACE}" stroke-width="3" paint-order="stroke" ', 1)
