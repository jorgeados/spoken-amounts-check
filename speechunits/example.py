"""Pick the example of the page by rule, so that nobody can say it was picked by hand."""

from collections.abc import Sequence
from typing import Any

from .align import Line
from .pairs import SecondSystem
from .readings import Reading
from .score import SILENT, distance
from .source import Dataset, System

AROUND = 60  # characters on each side, so that no page prints a whole transcript


def excerpt(text: str, start: int, end: int) -> str:
    """A short part of a text around a place, cut between words."""
    left, right = max(0, start - AROUND), min(len(text), end + AROUND)
    while 0 < left < start and not text[left - 1].isspace():
        left += 1
    while end < right < len(text) and not text[right].isspace():
        right -= 1
    return ("... " if left else "") + text[left:right].strip() + (" ..." if right < len(text) else "")


def _around(line: Line, places: Sequence[int], text: str) -> str:
    """The words of a transcript around a quantity, or "" when nothing stands there."""
    pieces = [line.pieces[place] for place in sorted(places)]
    return excerpt(text, pieces[0].start, pieces[-1].end) if pieces else ""


def biggest_silent_error(data: Dataset, readings: Sequence[Reading], systems: Sequence[System],
                         check: SecondSystem, size_rule: str) -> dict[str, Any] | None:
    """The silent error with the factor farthest from 1, and what a second system wrote at the same place.

    The second system is the one with the best score among the systems of other companies.
    """
    company = {system.id: system.company for system in systems}
    silent = [r for r in readings if r.label.name == SILENT and r.system in company]
    if not silent:
        return None
    reading = min(silent, key=lambda r: (-distance(r.label.factor or 0.0), r.recording, r.quantity, r.system))
    item = next(item for item in data.items if item.id == reading.recording)
    quantity = next(q for q in item.true_quantities if q.id == reading.quantity)
    line = check.lines[item.id, reading.system]
    others = [s for s in systems if s.company != company[reading.system]]
    second = min(others, key=lambda s: (-data.benchmark_scores[s.id], s.id))
    opposite = check.opposite(item.id, reading.system, second.id)
    mine = [place for _, place in reading.written(line)]
    return {"said": excerpt(item.said, *quantity.spoken_at), "true": quantity.written,
            "written": _around(line, mine, item.transcripts[reading.system]), "factor": reading.label.factor,
            "second": _around(check.lines[item.id, second.id], [opposite[place] for place in mine if place in opposite],
                              item.transcripts[second.id]),
            "second_asks": check.asks(reading, second.id, size_rule), "others": len(others),
            "others_that_disagree": sum(check.asks(reading, s.id, size_rule) for s in others)}
