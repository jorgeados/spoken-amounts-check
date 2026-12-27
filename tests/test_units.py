import pytest

from speechunits.quantity import read
from speechunits.score import EVERY_DIGIT, KEPT, label
from speechunits.tokens import Tokens
from speechunits.units import find, table


def names(text: str) -> list[str]:
    """The meanings of the unit that stands behind the number 5."""
    found = find(Tokens(text), 1)
    return [unit.name for unit in found[0]] if found else []


@pytest.mark.parametrize("text, expected", [
    ("5 PSI", ["psi"]), ("5 P.S.I. today", ["psi"]), ("5 p s i", ["psi"]), ("5 pounds per square inch", ["psi"]),
    ("5 k Pa at", ["kilopascal"]), ("5 kilo pascals", ["kilopascal"]), ("5KPA", ["kilopascal"]),
    ("5 mW", ["milliwatt"]), ("5 MW", ["megawatt"]), ("5 mw", ["megawatt", "milliwatt"]),
    ("5 GB", ["gigabyte"]), ("5 Gb", ["gigabit"]), ("5 gb", ["gigabyte", "gigabit"]), ("5 GiB", ["gibibyte"]),
    ("5 \u00b5m", ["micrometer"]), ("5 \u03bcm", ["micrometer"]), ("5 um", ["micrometer"]),
    ("5 ft\u00b2", ["square foot"]), ("5 sq. ft.", ["square foot"]), ("5 cubic meters", ["cubic meter"]),
    ("5 kilowatt-hours", ["kilowatt hour"]), ("5 \u00b0F", ["fahrenheit"]), ("5 degrees C", ["celsius"]),
    ("5 pounds", ["pound", "pound sterling"]), ("5 ounces", ["ounce", "fluid ounce"]), ("5 per cent", ["percent"]),
    ("5 bars of pressure", ["bar"]), ("5 us", []), ("5us", ["microsecond"]),
])
def test_finds_a_unit_in_all_its_spellings(text, expected):
    assert names(text) == expected


@pytest.mark.parametrize("text", [
    "5 bars of chocolate", "5 bar stools", "5 in the drawing", "5 p.m.", "5 pm", "5 AM", "5 a day",
    "5 dolls", "5 bolts", "5 B", "5",
])
def test_a_word_that_only_looks_like_a_unit_is_none(text):
    assert names(text) == []


@pytest.mark.parametrize("one, other", [
    ("1 mile", "5280 feet"), ("1 yard", "36 inches"), ("1 nautical mile", "1852 m"), ("1 inch", "25.4 mm"),
    ("1 gallon", "4 quarts"), ("1 gallon", "8 pints"), ("1 gallon", "16 cups"), ("1 gallon", "128 fluid ounces"),
    ("1 gallon", "231 cubic inches"), ("1 cubic foot", "28.316846592 L"), ("1 cup", "16 tablespoons"),
    ("1 tablespoon", "3 teaspoons"), ("1 lb", "16 oz"), ("1 short ton", "2000 lb"), ("1 metric ton", "1000 kg"),
    ("1 acre", "43560 sq ft"), ("1 hectare", "10000 m2"), ("1 square mile", "640 acres"),
    ("1 bar", "100 kPa"), ("1 atm", "14.6959488 psi"), ("1 atm", "760 mmHg"), ("60 mph", "88 feet per second"),
    ("1 knot", "1.852 km/h"), ("1 gpm", "3.785411784 liters per minute"), ("60 rpm", "1 revolution per second"),
    ("1 cfm", "28.316846592 lpm"), ("1 byte", "8 bits"), ("1 GiB", "1024 mebibytes"),
    ("8 Mbps", "1 megabyte per second"),
    ("1 kWh", "3.6 megajoules"), ("1 btu", "1055.05585262 J"), ("1 hp", "745.69987 W"),
    ("32 \u00b0F", "0 \u00b0C"), ("212 \u00b0F", "100 \u00b0C"), ("0 \u00b0C", "273.15 kelvin"),
    ("1 year", "365.25 days"), ("1 week", "168 hours"), ("1%", "100 basis points"), ("1 foot pound", "1.3558179 Nm"),
])
def test_the_sizes_in_the_table_agree_with_known_conversions(one, other):
    """Checked against the definitions, not against the table itself."""
    first, second = read(one)[0], read(other)[0]
    result = label(first, second, EVERY_DIGIT)
    assert result.name == KEPT
    assert result.factor == pytest.approx(1, abs=2e-6)


def test_no_symbol_is_a_common_english_word_by_accident():
    """Prefixes make many symbols. "pm" for picometer or "as" for attosecond would turn times into lengths."""
    words = {"am", "pm", "as", "at", "no", "my", "me", "mad", "cat", "dam", "pal", "map", "do", "go", "us", "in"}
    assert words & {symbol.lower() for symbol in table().symbols} == {"us", "in"}  # both have their own rule
