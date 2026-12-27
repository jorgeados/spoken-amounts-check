"""Part D of SCORING.md: which written quantity belongs to which true one."""

import random
from itertools import pairwise

from speechunits.align import _longest_rising, line, pair
from speechunits.quantity import Quantity


def opposite(true: str, written: str) -> list[tuple[float, float | None]]:
    """For every quantity of one text: the value that stands opposite in the other text."""
    a, b = line(true), line(written)
    partner = pair(a, b)
    return [(piece.value, b.pieces[partner[i]].value if i in partner else None)
            for i, piece in enumerate(a.pieces) if isinstance(piece, Quantity)]


def test_a_quantity_stands_opposite_the_quantity_at_its_place():
    true = "Move fifteen pallets to dock four and fifty pallets to dock nine."
    assert opposite(true, "Move 50 pallets to dock 4 and 50 pallets to dock 9.") == [(15, 50), (50, 50)]
    assert opposite(true, "Move to dock 4 and 50 pallets to dock 9.") == [(15, None), (50, 50)]
    assert opposite(true, "Move 15 pallets to dock 4 and to dock 9.") == [(15, 15), (50, None)]


def test_the_order_never_changes():
    """Two swapped amounts are two errors. A search for equal amounts anywhere in the text would hide them."""
    assert opposite("Raise it from five bar to nine bar in steps.", "Raise it from 9 bar to 5 bar in steps.") == \
        [(5, 9), (9, 5)]


def test_one_written_quantity_stands_for_one_true_quantity_only():
    assert opposite("first five bar then five bar", "first 5 bar then nothing") == [(5, 5), (5, None)]


def test_a_far_away_quantity_is_not_taken():
    middle = "and then the driver went back to the office to sign the form for the new crate with the red label"
    assert opposite(f"It holds five liters today {middle} and it holds two gallons",
                    f"It holds today {middle} and it holds 2 gallons") == [(5, None), (2, 2)]


def test_wrong_words_around_a_quantity_do_not_move_it():
    assert opposite("Please wire forty two dollars to the vendor today, not nine dollars.",
                    "Peas why are $42 two the fender to day, knot $9.") == [(42, 42), (9, 9)]


def test_every_pairing_keeps_the_order_and_uses_each_piece_once():
    """Checked on random texts with many repeated words, because repeats are what can go wrong."""
    rng = random.Random(4)
    words = ["the", "to", "and", "of", "pump", "line", "5 bar", "50 bar", "7", "$3"]
    for _ in range(300):
        a = line(" ".join(rng.choices(words, k=rng.randrange(0, 40))))
        b = line(" ".join(rng.choices(words, k=rng.randrange(0, 40))))
        partner = sorted(pair(a, b).items())
        assert [j for _, j in partner] == sorted({j for _, j in partner})
        assert all(0 <= i < len(a.pieces) and 0 <= j < len(b.pieces) for i, j in partner)


def test_a_text_is_aligned_with_itself_piece_by_piece():
    text = line("Set the pump to 5 bar and the other pump to 50 bar, then set the valve to 5 bar.")
    assert pair(text, text) == {i: i for i in range(len(text.pieces))}


def test_the_longest_rising_row_is_really_the_longest():
    """Compared with trying every subset."""
    rng = random.Random(5)
    for _ in range(200):
        pairs = [(i, rng.randrange(8)) for i in range(rng.randrange(0, 9))]
        best = 0
        for mask in range(1 << len(pairs)):
            row = [pairs[k][1] for k in range(len(pairs)) if mask >> k & 1]
            if all(x < y for x, y in pairwise(row)):
                best = max(best, len(row))
        found = _longest_rising(pairs)
        assert len(found) == best
        assert all(x < y for (_, x), (_, y) in pairwise(found))
