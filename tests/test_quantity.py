"""Part A of SCORING.md: what is read as a quantity."""

import random

import pytest
from spell import decimal, whole

from speechunits.quantity import Bare, Quantity, pieces, read


def short(text: str) -> list[tuple[float, str]]:
    """The usual meaning of every quantity in a text."""
    return [(round(q.value, 6), q.unit.name) for q in read(text)]


def values(quantity: Quantity) -> list[tuple[float, str]]:
    return [(round(a.value, 6), a.unit.name) for a in quantity.amounts]


@pytest.mark.parametrize("text", [
    "The total is 15.", "fifteen", "version 2.5", "It is 8:28.", "Call 555-0142.", "on March 3rd", "order A15",
    "15 bars of chocolate", "15 bar stools", "10 in the drawing", "at 5 p.m.", "a second system", "a bit more",
    "step 4 set the valve", "one of us", "a ticket for a case",
])
def test_a1_a_number_alone_and_a_word_alone_are_no_quantity(text):
    assert read(text) == []


@pytest.mark.parametrize("text", [
    "15 PSI", "15 psi", "15psi", "fifteen psi", "15 P.S.I.", "15 p s i", "fifteen pounds per square inch", "15-psi",
])
def test_a2_the_spelling_does_not_matter(text):
    assert short(f"Hold it at {text} today") == [(15, "psi")]


@pytest.mark.parametrize("text, expected", [
    ("$8.28", 8.28), ("8.28 dollars", 8.28), ("8 dollars and 28 cents", 8.28), ("8 dollars 28 cents", 8.28),
    ("eight dollars twenty eight", 8.28), ("$8 and 28 cents", 8.28), ("$8. And 28 cents.", 8.28), ("USD 8.28", 8.28),
    ("8.28 USD", 8.28), ("US$8.28", 8.28), ("$8.28 dollars", 8.28), ("a $45 fee", 45), ("-$5", -5), ("$-5", -5),
    ("minus $5", -5), ("$.50", 0.5), ("$1.2 million", 1.2e6), ("$1.2M", 1.2e6), ("$3 bn", 3e9), ("$5K", 5000),
    ("5k dollars", 5000), ("1.2 million dollars", 1.2e6), ("half a million dollars", 5e5), ("a dollar fifty", 1.5),
    ("two dollars and a half", 2.5), ("twenty bucks", 20), ("$45 per hour", 45),
])
def test_money_in_all_its_forms(text, expected):
    assert short(f"They paid {text}") == [(expected, "dollar")]


@pytest.mark.parametrize("text, unit, value", [
    ("5'10\"", "foot", 5 + 10 / 12), ("5 ft 10 in", "foot", 5 + 10 / 12), ("5 ft. 10 in.", "foot", 5 + 10 / 12),
    ("five foot ten", "foot", 5 + 10 / 12), ("2 hours 30 minutes", "hour", 2.5), ("2 h 30 min", "hour", 2.5),
    ("an hour and fifteen minutes", "hour", 1.25), ("an hour and a half", "hour", 1.5), ("half an hour", "hour", 0.5),
    ("3 pounds 4 ounces", "pound", 3.25), ("three quarters of an inch", "inch", 0.75),
    ("half of one percent", "percent", 0.5), ("a three quarter inch pipe", "inch", 0.75),
])
def test_a3_parts_that_belong_together_are_one_quantity(text, unit, value):
    assert short(text) == [(round(value, 6), unit)]


@pytest.mark.parametrize("text, expected", [
    ("It ran 2 hours. 30 minutes later it stopped.", [(2, "hour"), (30, "minute")]),
    ("eight dollars and twenty people came", [(8, "dollar"), (20, "person")]),
    ("eight dollars twenty five percent off", [(8, "dollar"), (25, "percent")]),
    ("5 bar and 10 liters", [(5, "bar"), (10, "liter")]),
    ("10 inches and 5 feet", [(10, "inch"), (5, "foot")]),
    ("It took 2 hours, half the usual time", [(2, "hour")]),
    ("It took 2 hours and half the team", [(2, "hour")]),
])
def test_a3_parts_that_do_not_belong_together_stay_apart(text, expected):
    assert short(text) == expected


@pytest.mark.parametrize("text, expected", [
    ("5 to 10 bar", [(5, "bar"), (10, "bar")]), ("5-10 bar", [(5, "bar"), (10, "bar")]),
    ("5\u201310 bar", [(5, "bar"), (10, "bar")]), ("between 5 and 10 bar", [(5, "bar"), (10, "bar")]),
    ("5 bar to 10 bar", [(5, "bar"), (10, "bar")]), ("5 or 6 liters", [(5, "liter"), (6, "liter")]),
    ("$5-$10", [(5, "dollar"), (10, "dollar")]), ("$5 to 10", [(5, "dollar"), (10, "dollar")]),
    ("12 by 18 inches", [(12, "inch"), (18, "inch")]), ("12x18 inch", [(12, "inch"), (18, "inch")]),
    ("2 by 4 by 8 feet", [(2, "foot"), (4, "foot"), (8, "foot")]),
    ("between one hundred and fifty and two hundred volts", [(150, "volt"), (200, "volt")]),
    ("between one hundred and two hundred volts", [(100, "volt"), (200, "volt")]),
    ("40 to 45 degrees Fahrenheit", [(40, "fahrenheit"), (45, "fahrenheit")]),
])
def test_a4_a_range_or_a_size_gives_single_quantities_that_share_the_unit(text, expected):
    assert short(text) == expected


def test_a4_a_range_of_millions_keeps_both_normal_readings():
    first, second = read("one to two million dollars")
    assert values(first) == [(1e6, "dollar"), (1, "dollar")]
    assert values(second) == [(2e6, "dollar")]


@pytest.mark.parametrize("text, expected", [
    ("48 pounds", [(48, "pound"), (48, "pound sterling")]),
    ("8 ounces", [(8, "ounce"), (8, "fluid ounce")]),
    ("2 tons", [(2, "us ton"), (2, "tonne")]),
    ("25 bps", [(25, "bit per second"), (25, "basis point")]),
    ("twelve fifty dollars", [(1250, "dollar"), (12.5, "dollar")]),
])
def test_a5_words_with_two_meanings_keep_both(text, expected):
    [quantity] = read(text)
    assert values(quantity) == expected
    assert not quantity.broken


@pytest.mark.parametrize("text, expected", [
    ("1 20 volts", [(20, "volt"), (120, "volt"), (1.2, "volt")]),
    ("1 twenty volts", [(20, "volt"), (120, "volt"), (1.2, "volt")]),
    ("$1 25", [(1, "dollar"), (125, "dollar"), (1.25, "dollar")]),
    ("$27 683.49", [(27, "dollar"), (27683.49, "dollar")]),
    ("27 683.49 dollars", [(683.49, "dollar"), (27683.49, "dollar")]),
    ("$27 .49", [(27, "dollar"), (27.49, "dollar")]),
    ("13 .3 inches", [(0.3, "inch"), (13.3, "inch")]),
    ("6 75 percent", [(75, "percent"), (675, "percent"), (6.75, "percent")]),
    ("1,50 dollars", [(1.5, "dollar")]),
    ("$28 cents", [(28, "dollar"), (28, "cent")]),
])
def test_a6_broken_numbers_keep_every_way_to_join_them(text, expected):
    [quantity] = read(text)
    assert quantity.broken
    assert values(quantity) == expected


def test_a7_the_unit_after_per_is_read():
    [rate] = read("60 miles per hour")
    assert rate.kind == "length per time"
    assert rate.base_value == pytest.approx(26.8224)
    assert read("60 mph")[0].kind == "length per time"
    assert read("$45 an hour")[0].amounts[0].per.name == "hour"


def test_a_quantity_knows_its_place_and_its_written_numbers():
    text = "Pay 8 dollars and 28 cents today"
    [quantity] = read(text)
    assert text[slice(*quantity.span)] == "8 dollars and 28 cents"
    assert quantity.written == (8, 28)


def test_the_pieces_of_a_text_come_in_order_and_nothing_is_lost():
    found = pieces("Set line 3 to fifty bar, please!")
    assert [getattr(piece, "text", None) or piece.value for piece in found] == ["set", "line", 3, 50, "please"] or \
        [type(piece).__name__ for piece in found] == ["Word", "Word", "Quantity", "Quantity", "Word"]
    assert [piece.start for piece in found] == sorted(piece.start for piece in found)
    assert isinstance(pieces("dock four")[1], Bare)


UNITS = [  # the name in the table, singular, plural, symbols
    ("bar", "bar", "bar", ["bar"]), ("psi", "pound per square inch", "pounds per square inch", ["psi", "PSI"]),
    ("kilopascal", "kilopascal", "kilopascals", ["kPa"]), ("percent", "percent", "percent", ["%"]),
    ("volt", "volt", "volts", ["V"]), ("milliampere", "milliamp", "milliamps", ["mA"]),
    ("kilowatt", "kilowatt", "kilowatts", ["kW"]), ("gigabyte", "gigabyte", "gigabytes", ["GB"]),
    ("megabit", "megabit", "megabits", ["Mb"]), ("millisecond", "millisecond", "milliseconds", ["ms"]),
    ("minute", "minute", "minutes", ["min"]), ("day", "day", "days", []),
    ("millimeter", "millimeter", "millimeters", ["mm"]),
    ("micrometer", "micrometer", "micrometers", ["\u00b5m", "um"]), ("inch", "inch", "inches", ["in"]),
    ("foot", "foot", "feet", ["ft"]), ("mile", "mile", "miles", ["mi"]), ("kilogram", "kilogram", "kilograms", ["kg"]),
    ("pound", "pound", "pounds", ["lb", "lbs"]), ("liter", "liter", "liters", ["L"]),
    ("milliliter", "milliliter", "milliliters", ["mL", "ml"]), ("gallon", "gallon", "gallons", ["gal"]),
    ("celsius", "degree Celsius", "degrees Celsius", ["\u00b0C", " \u00b0C"]), ("hertz", "hertz", "hertz", ["Hz"]),
    ("rpm", "rpm", "rpm", ["RPM"]), ("square foot", "square foot", "square feet", ["sq ft"]),
]


def spellings(rng: random.Random) -> tuple[str, str, float]:
    """A random quantity: its text, the name of its unit, its value."""
    name, one, many, symbols = rng.choice(UNITS)
    if rng.random() < 0.5:
        value = float(rng.choice([rng.randrange(2, 100), rng.randrange(2, 5000), rng.randrange(2, 200) * 100]))
        said = whole(int(value), with_and=rng.random() < 0.5, hyphen=rng.random() < 0.5)
        written = rng.choice([f"{value:.0f}", f"{value:,.0f}"])
    else:
        text = f"{rng.randrange(0, 300)}.{rng.choice(['5', '25', '05', '75', '9'])}"
        value, said, written = float(text), decimal(text), text
        if rng.random() < 0.2:
            written = text.replace(".", " point ") if text.partition(".")[2][0] != "0" else text
    number = said if rng.random() < 0.5 else written
    unit = rng.choice([f" {many}", f" {many}", f"-{one}", *(symbols if number == written else [])])
    return f"{number}{unit}", name, value


def test_random_quantities_are_read_back_from_many_spellings():
    """The texts come from code that knows nothing about the reader."""
    rng = random.Random(1)
    for _ in range(6000):
        text, name, value = spellings(rng)
        sentence = rng.choice(["Set it to {} now.", "it was {} yesterday", "About {}, we think.", "{}"]).format(text)
        found = read(sentence)
        assert len(found) == 1, (sentence, found)
        assert (pytest.approx(value), name) in [(a.value, a.unit.name) for a in found[0].amounts], (sentence, found)
        assert not found[0].broken, sentence


def test_random_money_is_read_back_from_many_spellings():
    rng = random.Random(2)
    for _ in range(3000):
        dollars, cents = rng.randrange(1, 50_000), rng.randrange(1, 100)
        total = dollars + cents / 100
        both = whole(cents) + (" cent" if cents == 1 else " cents")
        noun = "dollar" if dollars == 1 else "dollars"
        text = rng.choice([
            f"${total:,.2f}", f"${total:.2f}", f"{total:.2f} dollars", f"{dollars} dollars and {cents} cents",
            f"{whole(dollars, with_and=True)} {noun} and {both}", f"{whole(dollars)} {noun} {both}",
            f"${dollars:,} and {cents} cents"])
        assert short(f"The bill is {text}, thanks") == [(round(total, 6), "dollar")], text
