import random

import pytest
from spell import decimal, whole

from speechunits.numerals import Number, read_number
from speechunits.tokens import Tokens


def number(text: str, **options) -> Number | None:
    return read_number(Tokens(text), 0, **options)


@pytest.mark.parametrize("text, value", [
    ("1,250.50", 1250.5), ("1250", 1250), (".5", 0.5), ("0.05", 0.05), ("1,200,000", 1_200_000),
    ("fifteen", 15), ("fifty", 50), ("twenty-five", 25), ("one hundred and fifty", 150), ("a hundred", 100),
    ("fifteen hundred", 1500), ("twenty five hundred", 2500), ("15 hundred", 1500), ("two thousand fifteen", 2015),
    ("two million five hundred thousand", 2_500_000), ("5 thousand 250", 5250), ("two dozen", 24),
    ("one fifty", 150), ("twelve fifty", 1250), ("nineteen ninety nine", 1999), ("one oh five", 105),
    ("one two zero", 120), ("2 point 5", 2.5), ("two point five", 2.5), ("point five", 0.5),
    ("zero point zero five", 0.05), ("one point oh five", 1.05), ("twelve point seventy five", 12.75),
    ("two and a half", 2.5), ("three-and-a-half", 3.5), ("one and three quarters", 1.75), ("2 1/2", 2.5),
    ("2-1/2", 2.5), ("2\u00bd", 2.5), ("3/8", 0.375), ("three eighths", 0.375), ("three-eighths", 0.375),
    ("a quarter", 0.25), ("half", 0.5), ("1.2 million", 1_200_000), ("two and a half million", 2_500_000),
    ("half a million", 500_000), ("a quarter of a million", 250_000), ("a million and a half", 1_500_000),
])
def test_reads_a_number_in_digits_and_in_words(text, value):
    found = number(text)
    assert found is not None
    assert found.value == pytest.approx(value)
    assert found.end == len(Tokens(text)), "the whole text belongs to the number"


@pytest.mark.parametrize("text", ["8:28", "1.2.3", "10.0.0.1", "007", "3rd", "A15", "INV-2045", "bar", "", "a second"])
def test_codes_times_and_words_are_no_numbers(text):
    assert number(text) is None


def test_a_spoken_pair_can_also_be_a_price():
    assert number("twelve fifty").as_price == 12.5
    assert number("one hundred fifty").as_price is None
    assert number("1250").as_price is None


def test_a_comma_as_decimal_mark_is_an_odd_form():
    assert number("1,50") == Number(1.5, 1, not_whole=True, broken=True)
    assert not number("1,500").broken


def test_after_between_the_word_and_separates_two_numbers():
    assert number("one hundred and fifty").value == 150
    assert number("one hundred and fifty", allow_and=False).value == 100
    assert number("two hundred and three hundred").value == 200


def test_every_whole_number_is_read_back_from_its_words():
    """All numbers to 2,000, and a sample up to 999,999, in four styles."""
    rng = random.Random(0)
    for n in [*range(2001), *(rng.randrange(1_000_000) for _ in range(3000))]:
        text = whole(n, with_and=bool(rng.getrandbits(1)), hyphen=bool(rng.getrandbits(1)))
        found = number(text)
        assert found is not None and found.value == n, text
        assert found.end == len(Tokens(text)), text


def test_every_decimal_is_read_back_from_its_words():
    for hundredths in range(1, 3000, 7):
        text = f"{hundredths / 100:.2f}"
        assert number(decimal(text)).value == pytest.approx(hundredths / 100), text
        assert number(text).value == pytest.approx(hundredths / 100)
