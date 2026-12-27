"""The one chart of the page: silent errors caught against needless questions, one dot for each check.

It is plain SVG without a library. A dashed line shows what asking at random gives, because a check is only
worth something above that line. Every number of the chart also stands in the table below it.
"""

from collections.abc import Mapping
from html import escape
from typing import Any

WIDTH, HEIGHT = 760, 440
LEFT, RIGHT, TOP, BOTTOM = 66, 20, 20, 56
STEPS = range(0, 101, 20)


def _x(needless: float) -> float:
    return round(LEFT + needless / 100 * (WIDTH - LEFT - RIGHT), 1)


def _y(caught: float) -> float:
    return round(HEIGHT - BOTTOM - caught * (HEIGHT - TOP - BOTTOM), 1)


def _axes() -> str:
    parts = []
    for step in STEPS:
        x, y = _x(step), _y(step / 100)
        parts.append(f'<line class="grid" x1="{LEFT}" y1="{y}" x2="{WIDTH - RIGHT}" y2="{y}"/>')
        parts.append(f'<text x="{LEFT - 8}" y="{y + 4}" text-anchor="end">{step}%</text>')
        parts.append(f'<text x="{x}" y="{HEIGHT - BOTTOM + 20}" text-anchor="middle">{step}</text>')
    parts.append(f'<line class="axis" x1="{LEFT}" y1="{_y(0)}" x2="{WIDTH - RIGHT}" y2="{_y(0)}"/>')
    parts.append(f'<text x="{(LEFT + WIDTH - RIGHT) / 2}" y="{HEIGHT - 12}" text-anchor="middle">'
                 "Needless questions per 100 amounts</text>")
    parts.append(f'<text transform="translate(14 {(TOP + HEIGHT - BOTTOM) / 2}) rotate(-90)" text-anchor="middle">'
                 "Silent errors caught</text>")
    return "".join(parts)


def _random_check(most_needless: float, check: Mapping[str, Any]) -> str:
    """Asking at random: a line from no question to all questions, and a dot for "as often as the second system"."""
    line = (f'<line class="random" x1="{_x(0)}" y1="{_y(0)}" x2="{_x(most_needless)}" y2="{_y(1)}"/>'
            f'<text x="{_x(most_needless * 0.55) + 12}" y="{_y(0.55) + 14}">Ask at random</text>')
    caught, needless = check["random_catch"]["value"], check["random_needless_per_100"]["value"]
    if caught is None:
        return line
    x, y = _x(needless), _y(caught)
    name = "Random, as often as the second system"
    return (f'{line}<g class="dot" tabindex="0" role="img" aria-label="{name}: caught {100 * caught:.0f}%">'
            f'<circle cx="{x}" cy="{y}" r="16" fill="transparent"/>'
            f'<circle class="ring" cx="{x}" cy="{y}" r="6" fill="var(--card)" stroke="var(--quiet)" stroke-width="2"/>'
            f'<text x="{x + 14}" y="{y + 16}">{name}</text>{_tip(x, y, name, _facts(caught, needless))}</g>')


def _facts(caught: float, needless: float) -> list[str]:
    return [f"caught {100 * caught:.0f}% of the silent errors", f"{needless:.1f} needless questions per 100 amounts"]


def _tip(x: float, y: float, name: str, lines: list[str]) -> str:
    """The box that shows on hover and on keyboard focus. It stays inside the picture."""
    width = 8 * max(len(line) for line in [name, *lines]) + 16
    height = 20 * (len(lines) + 1) + 12
    left = min(max(x - width / 2, 4), WIDTH - width - 4)
    top = y + 18 if y - height - 14 < 0 else y - height - 14
    rows = "".join(f'<text x="{left + 10}" y="{top + 20 * (k + 1) + 2}"{style}>{escape(line)}</text>'
                   for k, (line, style) in enumerate([(name, ' class="strong"')] + [(line, "") for line in lines]))
    return f'<g class="tip"><rect x="{left}" y="{top}" width="{width}" height="{height}" rx="6"/>{rows}</g>'


def _dot(name: str, color: str, check: Mapping[str, Any]) -> str:
    """A check with its 95% intervals by speaker."""
    caught, needless = check["catch"], check["needless_per_100"]
    if caught["value"] is None:
        return ""
    x, y = _x(needless["value"]), _y(caught["value"])
    bars = ""
    up, across = caught["by_speaker"], needless["by_speaker"]
    if up["low"] is not None:
        bars += f'<line x1="{x}" y1="{_y(up["low"])}" x2="{x}" y2="{_y(up["high"])}"/>'
    if across["low"] is not None:
        bars += f'<line x1="{_x(across["low"])}" y1="{y}" x2="{_x(across["high"])}" y2="{y}"/>'
    # The dashed line runs below and to the right, so the name stands where the line cannot be.
    label_x, label_y, anchor = (x - 14, y - 12, "end") if needless["value"] > 50 else (x + 14, y + 26, "start")
    text = _facts(caught["value"], needless["value"])
    return (f'<g class="dot" tabindex="0" role="img" aria-label="{escape(name)}: {escape("; ".join(text))}">'
            f'<g stroke="{color}" stroke-width="2" opacity="0.65">{bars}</g>'
            f'<circle cx="{x}" cy="{y}" r="16" fill="transparent"/>'
            f'<circle class="ring" cx="{x}" cy="{y}" r="7" fill="{color}" stroke="var(--card)" stroke-width="2"/>'
            f'<text class="name" x="{label_x}" y="{label_y}" text-anchor="{anchor}">{escape(name)}</text>'
            f"{_tip(x, y, name, text)}</g>")


def chart(second_system: Mapping[str, Any], risk_list: Mapping[str, Any]) -> str:
    counts = risk_list["counts"]
    kept = counts["judged"] - counts["silent"]
    most = 100 * kept / counts["readings"] if counts["readings"] else 100.0
    return (f'<svg viewBox="0 0 {WIDTH} {HEIGHT}" role="group" '
            'aria-label="Silent errors caught against needless questions, one dot for each check">'
            f"{_axes()}{_random_check(most, second_system)}{_dot('Risk list', 'var(--risk)', risk_list)}"
            f"{_dot('Second system', 'var(--second)', second_system)}</svg>")
