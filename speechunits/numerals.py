"""Read one number, written in digits, in words, or in a mix of both.

Handles "1,250.50", "one hundred and fifty", "one fifty", "2 point 5", "two and a half", "3/8", "1.2 million"
and "half a million". It returns where the number ends, so the caller can look for a unit there.
"""

from dataclasses import dataclass, replace

from .tokens import Tokens

ONES = {"zero": 0, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9}
TEENS = {"ten": 10, "eleven": 11, "twelve": 12, "thirteen": 13, "fourteen": 14, "fifteen": 15, "sixteen": 16,
         "seventeen": 17, "eighteen": 18, "nineteen": 19}
TENS = {"twenty": 20, "thirty": 30, "forty": 40, "fifty": 50, "sixty": 60, "seventy": 70, "eighty": 80, "ninety": 90}
SCALES = {"dozen": 12.0, "thousand": 1e3, "million": 1e6, "billion": 1e9, "trillion": 1e12}
PARTS = {"half": 2, "halves": 2, "third": 3, "thirds": 3, "quarter": 4, "quarters": 4, "fourth": 4,
         "fourths": 4, "fifth": 5, "fifths": 5, "sixth": 6, "sixths": 6, "eighth": 8, "eighths": 8,
         "tenth": 10, "tenths": 10, "sixteenth": 16, "sixteenths": 16, "hundredth": 100,
         "hundredths": 100, "thousandth": 1000, "thousandths": 1000}
SINGULAR_AFTER_MANY = ("quarter", "eighth", "sixteenth")  # "a three quarter inch pipe"
FRACTION_SIGNS = {"\u00bc": 1 / 4, "\u00bd": 1 / 2, "\u00be": 3 / 4, "\u2153": 1 / 3, "\u2154": 2 / 3,
                  "\u215b": 1 / 8, "\u215c": 3 / 8, "\u215d": 5 / 8, "\u215e": 7 / 8}
STARTS = frozenset((*ONES, *TEENS, *TENS, "a", "an", "half", "quarter", "point"))  # words that can begin a number


@dataclass(frozen=True)
class Number:
    value: float
    end: int  # index of the token after the number
    as_price: float | None = None  # "twelve fifty" read as a price: 12.50
    not_whole: bool = False  # written with a decimal point or a fraction
    is_part: bool = False  # a fraction alone, which may be followed by "of a": "half an hour"
    scale: float = 1.0  # 1e6 in "1.2 million"
    broken: bool = False  # written with a comma as decimal mark


def _after_and(t: Tokens, i: int) -> int:
    """Step over "and", also inside "three-and-a-half"."""
    j = t.after_hyphen(i)
    return t.after_hyphen(j + 1) if t.word(j) == "and" or t.text(j) == "&" else i


def _below_100(t: Tokens, i: int) -> tuple[int, int] | None:
    """"five", "fifteen", "twenty five" or "twenty-five"."""
    word = t.word(i)
    if word in ONES:
        return ONES[word], i + 1
    if word in TEENS:
        return TEENS[word], i + 1
    if word in TENS:
        j = t.after_hyphen(i + 1)
        if ONES.get(t.word(j), 0) > 0:
            return TENS[word] + ONES[t.word(j)], j + 1
        return TENS[word], i + 1
    return None


def _single_digits(t: Tokens, i: int) -> tuple[str, int]:
    """Digits said one by one: "one two zero" gives "120". "Oh" is a zero, but not at the start."""
    digits = ""
    while t.word(i) in ONES or (digits and t.word(i) in ("oh", "o")):
        digits += str(ONES.get(t.word(i), 0))
        i += 1
    return digits, i


def _second_pair(t: Tokens, i: int) -> tuple[int, int] | None:
    """The "fifty" of "twelve fifty" and the "oh five" of "nineteen oh five"."""
    if t.word(i) in ("oh", "o", "zero") and ONES.get(t.word(i + 1), 0) > 0:
        return ONES[t.word(i + 1)], i + 2
    pair = _below_100(t, i)
    return pair if pair and pair[0] >= 10 and t.word(pair[1]) != "hundred" else None


def _spoken(t: Tokens, i: int, allow_and: bool) -> Number | None:
    """A whole number in words, before any "thousand"."""
    digits, end = _single_digits(t, i)
    if len(digits) > 1 and t.word(end) != "hundred" and not _second_pair(t, end):
        return Number(int(digits), end)
    first = _below_100(t, i)
    if first is None:
        starts_with_a = t.word(i) in ("a", "an") and (t.word(i + 1) == "hundred" or t.word(i + 1) in SCALES)
        if not starts_with_a:
            return None
        first = (1, i + 1)
    value, end = first
    if t.word(end) == "hundred":
        value, end = value * 100, end + 1
        rest = _below_100(t, _after_and(t, end) if allow_and else end)
        if rest and rest[0] > 0 and t.word(rest[1]) != "hundred":
            value, end = value + rest[0], rest[1]
        return Number(value, end)
    pair = _second_pair(t, end) if value > 0 else None
    if pair:
        return Number(value * 100 + pair[0], pair[1], as_price=value + pair[0] / 100)
    return Number(value, end)


def _digits(t: Tokens, i: int) -> Number | None:
    """A number in digits. A zero in front ("007") marks a code, not a number."""
    if not t.is_number(i):
        return None
    text = t.text(i)
    if len(text) > 1 and text[0] == "0" and text[1].isdigit():
        return None
    if "," in text and len(text.partition(",")[2]) < 3:
        return Number(float(text.replace(",", ".")), i + 1, not_whole=True, broken=True)
    value = float(text.replace(",", ""))
    if t.word(i + 1) == "hundred":
        return Number(value * 100, i + 2)
    return Number(value, i + 1, not_whole=value != int(value))


def _decimals(t: Tokens, i: int) -> tuple[str, int] | None:
    """What follows "point": "five", "oh five", "seventy five" or the digits "05"."""
    if t.is_number(i) and t.text(i).isdigit():
        return t.text(i), i + 1
    lead = ""
    while t.word(i) in ("oh", "o"):
        lead, i = lead + "0", i + 1
    digits, end = _single_digits(t, i)
    if digits:
        return lead + digits, end
    tens = _below_100(t, i)
    return (lead + str(tens[0]), tens[1]) if tens else None


def _fraction(t: Tokens, i: int) -> tuple[float, int] | None:
    """"1/2", the sign for one half, "a half", "three quarters", "three-eighths"."""
    if t.text(i) in FRACTION_SIGNS:
        return FRACTION_SIGNS[t.text(i)], i + 1
    if t.is_number(i) and t.text(i + 1) == "/" and t.is_number(i + 2) and t.glued(i + 1) and t.glued(i + 2):
        above, below = t.text(i), t.text(i + 2)
        if above.isdigit() and below.isdigit() and 0 < int(above) < int(below) <= 64:
            return int(above) / int(below), i + 3
        return None
    if t.word(i) in ("half", "quarter"):
        return 1 / PARTS[t.word(i)], i + 1
    above_and_end = (1, i + 1) if t.word(i) in ("a", "an") else _below_100(t, i)
    if above_and_end is None and t.is_number(i) and t.text(i).isdigit():
        above_and_end = (int(t.text(i)), i + 1)
    if above_and_end is None or above_and_end[0] == 0:
        return None
    above_value, j = above_and_end
    word = t.word(t.after_hyphen(j))
    if word not in PARTS or ((above_value > 1) != word.endswith("s") and word not in SINGULAR_AFTER_MANY):
        return None
    return above_value / PARTS[word], t.after_hyphen(j) + 1


def _without_scale(t: Tokens, i: int, allow_and: bool) -> Number | None:
    """Digits or words, with their decimals or their fraction."""
    fraction = _fraction(t, i)
    if fraction:
        return Number(fraction[0], fraction[1], not_whole=True, is_part=True)
    whole = _digits(t, i) or _spoken(t, i, allow_and)
    point = whole.end if whole else i
    if t.word(point) == "point" and not (whole and whole.not_whole):
        decimals = _decimals(t, point + 1)
        if decimals:
            return Number(float(f"{int(whole.value) if whole else 0}.{decimals[0]}"), decimals[1], not_whole=True)
    if whole is None or whole.not_whole:
        return whole
    after_and = _after_and(t, whole.end) if allow_and else whole.end
    in_digits = t.is_number(i) and after_and == whole.end
    if after_and > whole.end or in_digits:
        fraction = _fraction(t, t.after_hyphen(after_and))
        if fraction:
            return Number(whole.value + fraction[0], fraction[1], not_whole=True)
    return whole


def read_number(t: Tokens, i: int, allow_and: bool = True, below: float = float("inf")) -> Number | None:
    """Read the number that starts at token i, or return None.

    `allow_and` is False after "between", where "and" separates two numbers. `below` is the scale of the words
    before: after "five thousand" only something smaller than a thousand can follow.
    """
    number = _without_scale(t, i, allow_and)
    if number is None:
        return None
    end = number.end
    if number.is_part:  # "half a million", "a quarter of a million"
        after_of = end + 1 if t.word(end) == "of" else end
        if t.word(after_of) in ("a", "an") and t.word(after_of + 1) in SCALES:
            end = after_of + 1
    scale = SCALES.get(t.word(end), 0.0)
    if not scale or scale >= below:
        return number
    end += 1
    value = number.value * scale
    fraction = _fraction(t, end + 1) if t.word(end) == "and" and t.word(end + 1) in ("a", "one") else None
    if fraction:  # "a million and a half"
        return Number(value + fraction[0] * scale, fraction[1], not_whole=True, scale=scale)
    rest = read_number(t, _after_and(t, end) if allow_and else end, allow_and, below=scale)
    if rest and rest.value < scale and not (rest.not_whole or rest.is_part or rest.broken):
        value, end = value + rest.value, rest.end
    return replace(number, value=value, end=end, as_price=None, is_part=False, scale=scale)
