"""The scorer against 150 invented pairs with known labels, and proof that the pairs can reject a broken scorer.

A test that nothing can fail proves nothing. So eight broken copies of the program run on the same pairs, and
the acceptance rule must reject every one of them.
"""

from collections import Counter
from dataclasses import replace

import pytest

from speechunits import numerals, planted, score, units
from speechunits.align import pair
from speechunits.quantity import Amount, Bare, Quantity
from speechunits.score import HALF_PERCENT, KEPT, SIZE_RULES


@pytest.mark.parametrize("size_rule", SIZE_RULES)
def test_the_scorer_passes_all_planted_pairs(size_rule):
    outcomes = planted.run(size_rule)
    assert [(o.row["id"], o.got) for o in outcomes if not o.right] == []
    assert planted.hidden_errors(outcomes) == 0
    assert planted.accepted(outcomes)


def test_about_half_of_the_pairs_are_equal():
    rows = [o.row for o in planted.run(HALF_PERCENT)]
    assert len(rows) == len({row["id"] for row in rows}) == 150
    assert Counter(row["label"] for row in rows) == {"kept": 75, "silent": 47, "visible": 28}


def ignores_the_decimal_point(monkeypatch):
    original = numerals._digits

    def broken(t, i):
        number = original(t, i)
        digits = t.text(i).replace(",", "").replace(".", "")
        return replace(number, value=float(digits), not_whole=False) if number and "." in t.text(i) else number
    monkeypatch.setattr(numerals, "_digits", broken)


def compares_only_the_numbers(monkeypatch):
    monkeypatch.setattr(score, "_factor", lambda true, found: found.value / true.value)


def guesses_a_missing_unit(monkeypatch):
    original = score.label

    def broken(true, found, size_rule):
        if isinstance(found, Bare):
            found = Quantity((Amount(found.value, true.unit),), (found.value,), False, found.start, found.end)
        return original(true, found, size_rule)
    monkeypatch.setattr(planted, "label", broken)


def hears_teens_as_tens(monkeypatch):
    for word, value in list(numerals.TEENS.items()):
        if word.endswith("teen"):
            monkeypatch.setitem(numerals.TEENS, word, (value - 10) * 10)


def ignores_prefixes(monkeypatch):
    for name, (_, letters) in list(units.PREFIXES.items()):
        monkeypatch.setitem(units.PREFIXES, name, (1.0, letters))


def takes_an_equal_quantity_from_any_place(monkeypatch):
    def broken(reference, transcript):
        partner = pair(reference, transcript)
        for i, true in enumerate(reference.pieces):
            for j, found in enumerate(transcript.pieces):
                if isinstance(true, Quantity) and score.label(true, found, HALF_PERCENT).name == KEPT:
                    partner[i] = j
        return partner
    monkeypatch.setattr(planted, "pair", broken)


def ignores_million_and_thousand(monkeypatch):
    for word in ("thousand", "million", "billion"):
        monkeypatch.setitem(numerals.SCALES, word, 1.0)


def allows_five_percent(monkeypatch):
    monkeypatch.setattr(score, "CLOSE", 0.05)


@pytest.mark.parametrize("break_it", [
    ignores_the_decimal_point, compares_only_the_numbers, guesses_a_missing_unit, hears_teens_as_tens,
    ignores_prefixes, takes_an_equal_quantity_from_any_place, ignores_million_and_thousand, allows_five_percent,
], ids=lambda function: function.__name__)
def test_the_planted_pairs_reject_a_broken_scorer(break_it, monkeypatch):
    units.table.cache_clear()
    break_it(monkeypatch)
    try:
        assert not planted.accepted(planted.run(HALF_PERCENT))
    finally:
        monkeypatch.undo()
        units.table.cache_clear()
    assert planted.accepted(planted.run(HALF_PERCENT)), "the repaired program passes again"
