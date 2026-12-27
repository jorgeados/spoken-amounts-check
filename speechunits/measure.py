"""Turn the labelled readings into the numbers of the page. Parts E, G and H of SCORING.md."""

import statistics
from collections import Counter, defaultdict
from collections.abc import Sequence
from typing import Any

from .check_results import GROUPS, Resampling, Tally, with_intervals
from .checks import risk_list_asks
from .example import biggest_silent_error
from .intervals import ratio
from .pairs import SecondSystem, all_pairs
from .readings import Reading
from .score import CLOSE, KEPT, SILENT
from .source import Dataset, System

GATE = 12  # different quantities with a silent error that step 1 needs (rule H1)
MIN_RIGHT = 0.5  # a system below this share is shown but not averaged (rule E3)
WIDEST = 0.5  # a wider interval of the headline catch rate means that there is no finding (rule H2)
TEN = 10
TYPES = ("all", "money", "percentage", "measurement")
SIZE_STEPS = ((1 + CLOSE, "off by up to 0.5%"), (1.1, "off by 0.5% to 10%"), (2.0, "1.1 to 2 times"),
              (10.0, "2 to 10 times"), (float("inf"), "more than 10 times"))
SIGN_CHANGED = "minus sign lost or added"


def gate(different_quantities: int) -> dict[str, Any]:
    """The stop rule after step 1, as the plan states it. It counts different quantities, not readings."""
    go = different_quantities >= GATE
    return {"different_quantities": different_quantities, "limit": GATE, "go": go,
            "what_happens": "Go on. The owner gets the step 1 table, and decides about the real calls." if go
            else "Stop. Record nothing. Keep a half-page private note."}


def finding(second_system: dict[str, Any]) -> dict[str, Any]:
    """Is there something to publish?"""
    interval = second_system["catch"]["by_speaker"]
    known = interval["low"] is not None and interval["high"] is not None
    width = interval["high"] - interval["low"] if known else None
    why_not = []
    if second_system["verdict"] != "beats random":
        why_not.append("the second system is not shown to beat asking at random")
    if width is None or width > WIDEST:
        why_not.append("the interval of the catch rate is wider than 50 points")
    return {"finding": not why_not, "width": width, "why_not": why_not}


def _count_labels(readings: Sequence[Reading], how: Resampling) -> dict[str, Any]:
    """Readings, wrong readings and silent errors, for every type of quantity."""
    result = {}
    for type_ in TYPES:
        chosen = [r for r in readings if type_ in ("all", r.type)]
        groups: dict[str, dict[str, list[int]]] = {unit: {} for unit in GROUPS}
        for r in chosen:
            for unit, field in GROUPS.items():
                row = groups[unit].setdefault(getattr(r, field), [0, 0, 0])
                row[0] += 1
                row[1] += r.label.name != KEPT
                row[2] += r.label.name == SILENT
        wrong = [r for r in chosen if r.label.name != KEPT]
        silent = [r for r in wrong if r.label.name == SILENT]
        shares = {"wrong_share": ratio(1, 0), "silent_share": ratio(2, 1)}
        result[type_] = {
            "readings": len(chosen), "wrong": len(wrong), "silent": len(silent), "visible": len(wrong) - len(silent),
            "quantities": len({r.key for r in chosen}), "quantities_wrong": len({r.key for r in wrong}),
            "quantities_silent": len({r.key for r in silent}), **with_intervals(groups, shares, shares, how)}
    return result


def _sizes(readings: Sequence[Reading]) -> dict[str, Any]:
    """How big the silent errors are. 3 times too much and 3 times too small count as the same size."""
    factors = [r.label.factor or 0.0 for r in readings if r.label.name == SILENT]
    times = [max(factor, 1 / factor) for factor in factors if factor > 0]
    steps = Counter(next(name for top, name in SIZE_STEPS if t <= top) for t in times)
    steps[SIGN_CHANGED] = len(factors) - len(times)
    return {"steps": {name: steps[name] for name in [*(name for _, name in SIZE_STEPS), SIGN_CHANGED]},
            "middle": statistics.median(times) if times else None}


def _group(readings: Sequence[Reading], systems: Sequence[System], check: SecondSystem, size_rule: str,
           how: Resampling) -> dict[str, Any]:
    """All numbers for one group of systems."""
    ids = {system.id for system in systems}
    chosen = [r for r in readings if r.system in ids]
    risk = Tally()
    for r in chosen:
        risk.add(r, any(risk_list_asks(quantity) for quantity, _ in r.written(check.lines[r.recording, r.system])))
    reasons = Counter(r.label.reason for r in chosen if r.label.reason)
    return {"systems": len(systems), "companies": len({system.company for system in systems}),
            "labels": _count_labels(chosen, how), "sizes": _sizes(chosen),
            "kept_not_exact": sum(r.label.name == KEPT and abs((r.label.factor or 1) - 1) > 1e-6 for r in chosen),
            "visible_reasons": dict(sorted(reasons.items())),
            "second_system": all_pairs(chosen, systems, check, size_rule, how), "risk_list": risk.result(how)}


def measure(data: Dataset, readings: Sequence[Reading], check: SecondSystem, size_rule: str,
            how: Resampling) -> dict[str, Any]:
    """Everything that the page shows about the readings and the checks, under one size rule."""
    names: dict[str, Counter[str]] = defaultdict(Counter)
    for r in readings:
        names[r.system][r.label.name] += 1
    averaged = [s for s in data.systems if names[s.id][KEPT] >= MIN_RIGHT * names[s.id].total()]
    main = [s for s in averaged if s.group == "main"]
    ten = sorted(main, key=lambda s: (-data.benchmark_scores[s.id], s.id))[:TEN]
    everything = _group(readings, averaged, check, size_rule, how)
    return {
        "all": everything,
        "main": _group(readings, main, check, size_rule, how),
        "ten_best": _group(readings, ten, check, size_rule, how),
        "gate": gate(everything["labels"]["all"]["quantities_silent"]),
        "finding": finding(everything["second_system"]),
        "example": biggest_silent_error(data, readings, averaged, check, size_rule),
        "by_system": [{"id": s.id, "company": s.company, "group": s.group, "averaged": s in averaged,
                       "readings": names[s.id].total(), "kept": names[s.id][KEPT], "silent": names[s.id][SILENT],
                       "visible": names[s.id].total() - names[s.id][KEPT] - names[s.id][SILENT]}
                      for s in data.systems],
    }
