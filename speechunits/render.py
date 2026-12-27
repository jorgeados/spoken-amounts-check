"""Write numbers, intervals and tables as HTML. Everything that comes from a data file is escaped by the caller."""

from collections.abc import Mapping, Sequence
from typing import Any

Entry = Mapping[str, Any]  # a statistic: "value", "by_speaker" and "by_sentence"
NEVER = 10**6


def percent(share: float | None) -> str:
    if share is None:
        return "no value"
    return f"{100 * share:.1f}%" if 0 < share < 0.1 else f"{100 * share:.0f}%"


def questions(number: float | None) -> str:
    return "no value" if number is None else f"{number:.1f}"


def points(difference: float | None) -> str:
    return "no value" if difference is None else f"{100 * difference:.0f} points better than random"


def factor(value: float | None) -> str:
    """The size of an error in words: "3.3 times too much", "1,000 times too small", "0.4% too much"."""
    if value is None:
        return "not known"
    if value <= 0:
        return "the minus sign is lost or added"
    times, direction = max(value, 1 / value), "much" if value > 1 else "small"
    if times < 1.1:
        return f"{100 * (times - 1):.2g}% too {direction}"
    return f"{times:,.0f} times too {direction}" if times >= 10 else f"{times:.1f} times too {direction}"


def interval(entry: Entry, unit: str, as_percent: bool) -> str:
    """The two ends of a 95% interval: "85 to 95"."""
    low, high = entry[unit]["low"], entry[unit]["high"]
    if low is None or high is None:
        return "no interval"
    if as_percent:
        return f"{percent(low).rstrip('%')} to {percent(high).rstrip('%')}"
    return f"{low:.1f} to {high:.1f}"


def measured(entry: Entry, as_percent: bool = True) -> str:
    """A number with both of its intervals, for a table cell."""
    value = percent(entry["value"]) if as_percent else questions(entry["value"])
    return (f'<span class="value">{value}</span>'
            f'<span class="range">{interval(entry, "by_speaker", as_percent)} by speaker</span>'
            f'<span class="range">{interval(entry, "by_sentence", as_percent)} by sentence</span>')


def table(caption: str, head: Sequence[str], rows: Sequence[Sequence[str]], numbers_from: int = NEVER) -> str:
    """A table. The cell in front names its row. The columns from `numbers_from` on are right aligned."""
    def align(k: int) -> str:
        return " class=n" if k >= numbers_from else ""

    top = "".join(f'<th scope="col"{align(k)}>{cell}</th>' for k, cell in enumerate(head))
    body = "".join(
        f'<tr><th scope="row">{row[0]}</th>'
        + "".join(f"<td{align(k)}>{cell}</td>" for k, cell in enumerate(row[1:], start=1)) + "</tr>" for row in rows)
    return (f'<div class="scroll"><table><caption>{caption}</caption>'
            f"<thead><tr>{top}</tr></thead><tbody>{body}</tbody></table></div>")


def bullets(items: Sequence[str]) -> str:
    return f"<ul>{''.join(f'<li>{item}</li>' for item in items)}</ul>"
