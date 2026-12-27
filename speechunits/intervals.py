"""95% intervals that respect the groups in the data. Rules G5 and G6 of SCORING.md.

All systems hear the same recording, and one person reads several recordings. So the readings are not independent,
and an interval that treats them as independent would be too narrow. The program resamples whole groups: the
speakers, or the sentences.
"""

import math
import random
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass

Z = 1.959963984540054  # 95% of a normal distribution lie within this many standard deviations
MOST_EMPTY_DRAWS = 0.05  # more draws without a value than this: no interval is given
Counts = Sequence[float]
Statistic = Callable[[Counts], float | None]


@dataclass(frozen=True)
class Interval:
    low: float | None
    value: float | None
    high: float | None
    groups: int  # speakers or sentences that had something to count

    @property
    def width(self) -> float:
        return math.inf if self.low is None or self.high is None else self.high - self.low


def wilson(successes: float, n: int) -> tuple[float, float]:
    """The Wilson interval for a share. Unlike resampling, it also works when the share is 0% or 100%."""
    if n == 0:
        return 0.0, 1.0
    p, z2 = successes / n, Z * Z
    center = (p + z2 / (2 * n)) / (1 + z2 / n)
    radius = Z * math.sqrt(p * (1 - p) / n + z2 / (4 * n * n)) / (1 + z2 / n)
    return max(0.0, center - radius), min(1.0, center + radius)


def ratio(above: int, below: int, scale: float = 1.0) -> Statistic:
    """The statistic "column `above` divided by column `below`". It has no value when the divisor is 0."""
    return lambda totals: scale * totals[above] / totals[below] if totals[below] else None


def _quantile(ordered: Sequence[float], share: float) -> float:
    position = (len(ordered) - 1) * share
    low = math.floor(position)
    high = min(low + 1, len(ordered) - 1)
    return ordered[low] + (ordered[high] - ordered[low]) * (position - low)


def resample(groups: Mapping[str, Counts], statistics: Mapping[str, Statistic], draws: int,
             seed: int) -> dict[str, Interval]:
    """Intervals for several statistics from the same draws.

    `groups` holds one row of counts for each group. The same draws serve all statistics, so a difference between
    two of them is paired.
    """
    rows = [list(groups[name]) for name in sorted(groups)]
    columns = list(zip(*rows, strict=True))
    totals = [sum(column) for column in columns]
    rng = random.Random(seed)
    results: dict[str, list[float]] = {name: [] for name in statistics}
    for _ in range(draws if rows else 0):
        picked = rng.choices(range(len(rows)), k=len(rows))
        drawn = [sum(map(column.__getitem__, picked)) for column in columns]
        for name, statistic in statistics.items():
            value = statistic(drawn)
            if value is not None:
                results[name].append(value)
    intervals = {}
    for name, statistic in statistics.items():
        value = statistic(totals) if rows else None
        used = sum(statistic(row) is not None for row in rows)
        found = sorted(results[name])
        if value is None or len(found) < (1 - MOST_EMPTY_DRAWS) * draws:
            intervals[name] = Interval(None, value, None, used)
        else:
            intervals[name] = Interval(_quantile(found, 0.025), value, _quantile(found, 0.975), used)
    return intervals


def share_interval(interval: Interval) -> Interval:
    """Use the Wilson interval for a share when every group gave the same answer (rule G6)."""
    if interval.value in (0.0, 1.0) and interval.groups:
        low, high = wilson(interval.value * interval.groups, interval.groups)
        return Interval(low, interval.value, high, interval.groups)
    return interval
