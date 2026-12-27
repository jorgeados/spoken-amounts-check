"""Parts B and C of SCORING.md: when two quantities are the same, and the label of a reading."""

import math
import random

import pytest

from speechunits.quantity import pieces, read
from speechunits.score import EVERY_DIGIT, HALF_PERCENT, SIZE_RULES, Label, combine, label


def judge(true: str, written: str, rule: str = HALF_PERCENT) -> Label:
    [quantity] = read(true)
    return label(quantity, next(iter(pieces(written)), None), rule)


@pytest.mark.parametrize("true, written, factor", [
    ("15 bar", "50 bar", 50 / 15), ("$8.28", "$828", 100), ("40 \u00b5m", "40 mm", 1000), ("100 Mbps", "100 MBps", 8),
    ("60 mph", "60 km/h", 1 / 1.609344), ("68\u00b0F", "68\u00b0C", 154.4 / 68), ("-18\u00b0C", "18\u00b0C", -1),
    ("2.5 tons", "2 tons", 0.8),
])
def test_a_silent_error_keeps_its_factor(true, written, factor):
    for rule in SIZE_RULES:
        result = judge(true, written, rule)
        assert result.name == "silent"
        assert result.factor == pytest.approx(factor, rel=1e-6)


@pytest.mark.parametrize("true, written, reason", [
    ("15 bar", "15 meters", "another kind"), ("15%", "15 cents", "another kind"),
    ("$50", "\u20ac50", "another currency"), ("48 lb", "\u00a348", "another kind"),
    ("15 pallets", "15 boxes", "another kind"), ("68\u00b0F", "68 degrees", "another kind"),
    ("100 Mbps", "100 megabits", "another kind"), ("15 bar", "15", "no unit"), ("120 V", "1 30 volts", "broken"),
    ("15 bar", "", "missing"), ("15 bar", "bar", "missing"),
])
def test_a_visible_error_says_why(true, written, reason):
    assert judge(true, written) == Label("visible", reason=reason)


def test_the_two_size_rules_differ_only_below_half_a_percent():
    assert judge("$4,310.16", "$4,310.60", HALF_PERCENT).name == "kept"
    assert judge("$4,310.16", "$4,310.60", EVERY_DIGIT).name == "silent"
    assert judge("1000 L", "1005 L", HALF_PERCENT).name == "kept", "0.5% itself is still allowed"
    assert judge("1000 L", "1005.1 L", HALF_PERCENT).name == "silent"
    for rule in SIZE_RULES:
        assert judge("15 psi", "1.034 bar", rule).name == "kept", "a converted number is rounded"
        assert judge("$4,310.16", "4310.16 dollars", rule).name == "kept"
        assert judge("15 psi", "1.05 bar", rule).name == "silent"


def test_c1_one_right_meaning_is_enough():
    assert judge("\u00a348", "48 pounds").name == "kept"
    assert judge("48 lb", "48 pounds").name == "kept"
    assert judge("$12.50", "twelve fifty dollars").name == "kept"
    assert judge("5 tonnes", "5 tons").name == "kept"
    assert judge("$13.00", "twelve fifty dollars").factor == pytest.approx(12.5 / 13), "the nearest meaning counts"


def test_c2_a_broken_number_is_kept_or_visible_but_never_silent():
    assert judge("120 V", "1 20 volts").name == "kept"
    assert judge("20 V", "1 20 volts").name == "kept"
    assert judge("$1.25", "$1 25").name == "kept"
    assert judge("121 V", "1 20 volts", EVERY_DIGIT) == Label("visible", reason="broken")


def test_a7_a_rate_counts_only_when_the_truth_has_one():
    assert judge("$45", "$45 per hour").name == "kept"
    assert judge("$45 per hour", "$45").name == "visible"
    assert judge("$45 per hour", "$45 a day").factor == pytest.approx(1 / 24)


def test_zero_can_only_be_kept_by_zero():
    assert judge("0 \u00b0C", "32 \u00b0F").name == "kept"
    assert judge("0 \u00b0C", "1 \u00b0C") == Label("silent", math.inf)


def test_c3_the_worst_part_decides_about_a_range():
    kept, small, big = Label("kept", 1.0), Label("silent", 1.5), Label("silent", 0.1)
    lost = Label("visible", reason="missing")
    assert combine([kept, kept]).name == "kept"
    assert combine([small, kept, big]) == big, "the factor farthest from 1"
    assert combine([big, lost]) == lost


# The sizes stand here a second time, so that the test does not use the table that it checks.
SIZES = {
    "pressure": {"bar": 1e5, "psi": 6894.757293168, "kPa": 1e3, "atm": 101325.0},
    "length": {"mm": 1e-3, "inches": 0.0254, "feet": 0.3048, "m": 1.0, "miles": 1609.344},
    "time": {"ms": 1e-3, "seconds": 1.0, "minutes": 60.0, "hours": 3600.0, "days": 86400.0},
    "data": {"MB": 8e6, "gigabytes": 8e9, "megabits": 1e6}}


def test_random_pairs_get_the_label_that_arithmetic_gives():
    rng = random.Random(3)
    seen = set()
    for _ in range(4000):
        kinds = rng.choices(list(SIZES), k=2) if rng.random() < 0.2 else [rng.choice(list(SIZES))] * 2
        (one, size_1), (two, size_2) = (rng.choice(list(SIZES[kind].items())) for kind in kinds)
        a, b = rng.randrange(1, 2000), rng.randrange(1, 2000)
        if rng.random() < 0.4:  # often almost the same size
            b = max(1, round(a * size_1 / size_2 * rng.choice([1, 1.004, 1.006, 0.996, 0.994])))
        rule = rng.choice(SIZE_RULES)
        result = judge(f"{a} {one}", f"{b} {two}", rule)
        factor = b * size_2 / (a * size_1)
        if abs(abs(factor - 1) - 0.005) < 1e-9:
            continue  # exactly on the limit, where the last digit of the computer decides
        exact = rule == EVERY_DIGIT and one == two
        same = abs(factor - 1) <= (1e-9 if exact else 0.005)
        expected = "visible" if kinds[0] != kinds[1] else "kept" if same else "silent"
        assert result.name == expected, (a, one, b, two, rule, factor)
        if expected == "silent":
            assert result.factor == pytest.approx(factor)
        seen.add((expected, rule))
    assert len(seen) == 6, "every label came up under both rules"
