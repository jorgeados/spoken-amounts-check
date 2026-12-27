"""Label one reading: kept, silent error or visible error. Parts B and C of SCORING.md.

The scorer sees two quantities and nothing else. It never learns which system wrote the transcript.
"""

import math
from collections.abc import Sequence
from dataclasses import dataclass

from .quantity import Amount, Bare, Piece, Quantity, Word

KEPT, SILENT, VISIBLE = "kept", "silent", "visible"
# The two rules for "the same size" (rule B2). The one that counts stands in experiment.toml.
HALF_PERCENT, EVERY_DIGIT = "half_percent", "every_digit"
SIZE_RULES = (HALF_PERCENT, EVERY_DIGIT)
CLOSE = 0.005  # the largest difference that still counts as the same, as a share of the true quantity
NOISE = 1e-9  # what computer arithmetic adds to equal numbers
MISSING, NO_UNIT, BROKEN = "missing", "no unit", "broken"
ANOTHER_KIND, ANOTHER_CURRENCY = "another kind", "another currency"


@dataclass(frozen=True)
class Label:
    name: str
    factor: float | None = None  # written size divided by true size, for kept readings and silent errors
    reason: str = ""  # for visible errors


def _factor(true: Amount, found: Amount) -> float | None:
    """How many times the true size was written, or None when the two do not measure the same thing.

    Both are converted, and the comparison happens in the unit of the true quantity. That matters for
    temperatures only, because their scales do not start at zero.
    """
    true_kind = f"{true.unit.kind} per {true.per.kind}" if true.per else true.unit.kind
    found_kind = f"{found.unit.kind} per {found.per.kind}" if found.per else found.unit.kind
    base = found.unit.to_base(found.value)
    if true_kind == found_kind:
        base /= found.per.size if found.per else 1.0
    elif true.per or found.unit.kind != true.unit.kind:  # rule A7: an extra "per hour" does not count
        return None
    value = true.unit.from_base(base * (true.per.size if true.per else 1.0))
    if true.value == 0:
        return 1.0 if abs(value) < 1e-9 else math.inf
    return value / true.value


def distance(factor: float) -> float:
    """How far a factor is from 1. Three times too much and three times too small are equally far."""
    return abs(math.log(factor)) if 0 < factor < math.inf else math.inf


def label(true: Quantity, found: Piece | None, size_rule: str) -> Label:
    """Compare what was written with the truth."""
    if found is None or isinstance(found, Word):
        return Label(VISIBLE, reason=MISSING)
    if isinstance(found, Bare):
        return Label(VISIBLE, reason=NO_UNIT)
    pairs = [(t, f) for t in true.amounts for f in found.amounts]
    in_one_unit = [(t, f) for t, f in pairs if t.unit == f.unit and t.per == f.per]  # "tons" means the same twice
    factors = [factor for t, f in in_one_unit or pairs if (factor := _factor(t, f)) is not None]
    if not factors:
        both_money = true.unit.is_money and found.unit.is_money
        return Label(VISIBLE, reason=ANOTHER_CURRENCY if both_money else ANOTHER_KIND)
    nearest = min(factors, key=distance)
    # A converted number is rounded, so there a small difference is allowed under both rules.
    allowed = NOISE if size_rule == EVERY_DIGIT and in_one_unit else CLOSE
    if abs(nearest - 1) <= allowed:
        return Label(KEPT, nearest)
    return Label(VISIBLE, reason=BROKEN) if found.broken else Label(SILENT, nearest)


def combine(labels: Sequence[Label]) -> Label:
    """One label for a range or a size, from the labels of its parts (rule C3)."""
    for name in (VISIBLE, SILENT, KEPT):
        same = [part for part in labels if part.name == name]
        if same:
            return same[0] if name == VISIBLE else max(same, key=lambda part: distance(part.factor or 0.0))
    raise ValueError("a quantity needs at least one part")
