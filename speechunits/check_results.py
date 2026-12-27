"""What a check caught, what it cost, and whether it beats asking at random. Rules F5 to F7 of SCORING.md."""

from collections import defaultdict
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import astuple, dataclass, fields
from typing import Any

from .intervals import Statistic, ratio, resample, share_interval
from .readings import Reading
from .score import KEPT, SILENT

GROUPS = {"by_speaker": "speaker", "by_sentence": "recording"}  # how the page calls it: the field of a reading


@dataclass(frozen=True)
class Resampling:
    draws: int = 10_000
    seed: int = 0


@dataclass
class Counts:
    """What one check did, for one group of readings."""

    readings: int = 0  # all readings of the system in use
    judged: int = 0  # kept readings and silent errors: a simple program sees nothing wrong there
    silent: int = 0
    caught: int = 0
    needless: int = 0


READINGS, JUDGED, STILL_SILENT, CAUGHT, NEEDLESS = range(5)  # the columns of Counts


def _random_catch(totals: Sequence[float]) -> float | None:
    """A random check catches the same share of the errors as it asks about."""
    return (totals[CAUGHT] + totals[NEEDLESS]) / totals[JUDGED] if totals[JUDGED] else None


def _random_needless(totals: Sequence[float]) -> float | None:
    share = _random_catch(totals)
    kept = totals[JUDGED] - totals[STILL_SILENT]
    return None if share is None else 100 * share * kept / totals[READINGS]


def _better_than_random(totals: Sequence[float]) -> float | None:
    share = _random_catch(totals)
    return totals[CAUGHT] / totals[STILL_SILENT] - share if share is not None and totals[STILL_SILENT] else None


STATISTICS: dict[str, Statistic] = {
    "catch": ratio(CAUGHT, STILL_SILENT),
    "needless_per_100": ratio(NEEDLESS, READINGS, 100),
    "price": ratio(NEEDLESS, CAUGHT),
    "random_catch": _random_catch,
    "random_needless_per_100": _random_needless,
    "better_than_random": _better_than_random,
}


def with_intervals(groups: Mapping[str, Mapping[str, Sequence[float]]], statistics: Mapping[str, Statistic],
                   shares: Iterable[str], how: Resampling) -> dict[str, Any]:
    """Each statistic with two intervals: by speaker, which is the one in the headline, and by sentence."""
    result: dict[str, Any] = {}
    for unit, rows in groups.items():
        for name, interval in resample(rows, statistics, how.draws, how.seed).items():
            if name in shares:
                interval = share_interval(interval)
            entry = result.setdefault(name, {"value": interval.value})
            entry[unit] = {"low": interval.low, "high": interval.high, "groups": interval.groups}
    return result


def verdict(better: Mapping[str, Any]) -> str:
    """Does the check beat asking at random, equally often?"""
    if better["value"] is None:
        return "nothing to catch"
    if better["value"] <= 0:
        return "useless"
    low = better["by_speaker"]["low"]
    return "beats random" if low is not None and low > 0 else "cannot tell"


class Tally:
    """Counts the answers of one check, by speaker and by sentence."""

    def __init__(self) -> None:
        self.groups: dict[str, dict[str, Counts]] = {unit: defaultdict(Counts) for unit in GROUPS}

    def add(self, reading: Reading, asks: bool) -> None:
        name = reading.label.name
        for unit, field in GROUPS.items():
            counts = self.groups[unit][getattr(reading, field)]
            counts.readings += 1
            if name in (KEPT, SILENT):
                counts.judged += 1
                counts.silent += name == SILENT
                counts.caught += name == SILENT and asks
                counts.needless += name == KEPT and asks

    def result(self, how: Resampling) -> dict[str, Any]:
        rows = {unit: {name: astuple(counts) for name, counts in groups.items()}
                for unit, groups in self.groups.items()}
        numbers = with_intervals(rows, STATISTICS, ("catch",), how)
        speakers = self.groups["by_speaker"].values()
        return {"counts": {field.name: sum(getattr(counts, field.name) for counts in speakers)
                           for field in fields(Counts)},
                **numbers, "verdict": verdict(numbers["better_than_random"])}
