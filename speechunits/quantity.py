"""Find the quantities in a text: money, percentages, and numbers with a unit.

This is part A of SCORING.md. The reader never guesses. A number without a unit comes back as `Bare`, a word with
two normal meanings comes back with both, and an odd form such as "1 20 volts" comes back marked as broken.
"""

from collections.abc import Sequence
from dataclasses import dataclass, replace

from . import units
from .numerals import STARTS, Number, read_number
from .tokens import Tokens
from .units import Unit

MINUS_SIGNS = ("-", "\u2212")
DASHES = ("-", "\u2212", "\u2013", "\u2014")
RANGE_WORDS = ("to", "or", "through")
SIZE_WORDS = ("by", "x", "\u00d7")
THOUSAND_LETTERS = {"k": 1e3, "K": 1e3}
MONEY_LETTERS = THOUSAND_LETTERS | {"m": 1e6, "M": 1e6, "MM": 1e6, "mil": 1e6, "b": 1e9, "B": 1e9, "bn": 1e9}


@dataclass(frozen=True)
class Amount:
    """One normal meaning of the words: a value, its unit, and the unit after "per"."""

    value: float
    unit: Unit
    per: Unit | None = None


@dataclass(frozen=True)
class Quantity:
    """A quantity in a text. `amounts` holds every normal meaning, the most usual one first."""

    amounts: tuple[Amount, ...]
    written: tuple[float, ...]  # the numbers in the text, for example 8 and 28 for "8 dollars and 28 cents"
    not_whole: bool  # a decimal point or a fraction was written
    start: int  # place in the text
    end: int
    broken: bool = False

    @property
    def value(self) -> float:
        return self.amounts[0].value

    @property
    def unit(self) -> Unit:
        return self.amounts[0].unit

    @property
    def kind(self) -> str:
        per = self.amounts[0].per
        return f"{self.unit.kind} per {per.kind}" if per else self.unit.kind

    @property
    def base_value(self) -> float:
        per = self.amounts[0].per
        return self.unit.to_base(self.value) / (per.size if per else 1.0)

    @property
    def span(self) -> tuple[int, int]:
        return self.start, self.end


@dataclass(frozen=True)
class Bare:
    """A number without a unit. It is no quantity, but it says why a quantity was not found."""

    value: float
    start: int
    end: int


@dataclass(frozen=True)
class Word:
    text: str
    start: int
    end: int


Piece = Quantity | Bare | Word
Found = tuple[list[Quantity], int]  # the quantities, and the token after them


def _number(t: Tokens, i: int, allow_and: bool = True) -> Number | None:
    """A number with its sign: "-18", "minus eighteen"."""
    sign = t.text(i) in MINUS_SIGNS and t.glued(i + 1) and not t.glued(i)
    minus = sign or t.word(i) in ("minus", "negative")
    number = read_number(t, i + 1 if minus else i, allow_and)
    return replace(number, value=-number.value) if number and minus else number


def _one(t: Tokens, i: int) -> Number | None:
    """The "an" of "an hour" is the number 1. In "a second system", "a bit" and "a ticket" it is not."""
    noun = t.word(i + 1)
    no_unit = units.table().not_after_a | units.table().singular_nouns
    return Number(1, i + 1) if t.word(i) in ("a", "an") and len(noun) >= 3 and noun not in no_unit else None


def _per(t: Tokens, i: int) -> tuple[Unit | None, int]:
    """The unit after "per", "/" or "an": "per hour", "/h", "an hour"."""
    with_article = t.word(i) in ("a", "an", "each", "every")
    if t.word(i) == "per" or t.text(i) == "/" or with_article:
        found = units.find(t, i + 1)
        if found and (found[0][0].kind == "time" or not with_article):
            return found[0][0], found[1]
    return None, i


def _amounts(number: Number, meanings: Sequence[Unit]) -> tuple[Amount, ...]:
    amounts = [Amount(number.value, unit) for unit in meanings]
    if number.as_price is not None:
        amounts += [Amount(number.as_price, unit) for unit in meanings if unit.is_money]
    return tuple(amounts)


def _joined(number: Number, digits: str) -> list[float]:
    """Rule A6: two numbers side by side, joined as one number and joined with a decimal point."""
    digits = digits.replace(",", "")
    joined = [float(f"{number.value:.0f}{digits}")]
    return joined + ([float(f"{number.value:.0f}.{digits}")] if digits.isdigit() else [])


def _number_without_unit(t: Tokens, i: int, highest: int) -> Number | None:
    """A whole number from 0 to `highest` that belongs to the unit before it, because no unit of its own follows."""
    number = read_number(t, i)
    if number is None or number.not_whole or number.is_part or not 0 <= number.value <= highest:
        return None
    own_unit = units.find(t, t.after_hyphen(number.end)) or read_number(t, number.end)
    return None if own_unit else number


def _smaller_part(t: Tokens, q: Quantity, i: int) -> tuple[Quantity, int] | None:
    """Rule A3: add the "and 28 cents", the "10 inches", or the "and a half" that follows a quantity."""
    dot = t.text(i) == "." and (t.word(i + 1) == "and" or t.word(i - 1) not in units.table().names)
    if dot:  # "5 ft. 10 in." and "$8. And 28 cents", but not "2 hours. 30 minutes later"
        i += 1
    j = i + 1 if t.word(i) == "and" or t.text(i) == "," else i
    more = read_number(t, t.after_hyphen(j))
    after_and = t.word(j - 1) == "and" and t.word(j) not in ("half", "quarter")
    if more and more.is_part and after_and and not units.find(t, more.end):  # "an hour and a half"
        amounts = tuple(replace(a, value=a.value + more.value) for a in q.amounts)
        return replace(q, amounts=amounts, not_whole=True), more.end

    found = units.find(t, t.after_hyphen(more.end)) if more and not more.is_part else None
    if more and found:  # "8 dollars and 28 cents"
        amounts = tuple(
            replace(a, value=a.value + more.value * small.size / a.unit.size)
            for a in q.amounts for small in found[0]
            if small.kind == a.unit.kind and not a.unit.zero and more.value * small.size < a.unit.size)
        if amounts:
            return replace(q, amounts=amounts, written=(*q.written, more.value),
                           not_whole=q.not_whole or more.not_whole), found[1]
        return None

    last_word = "" if dot else t.word(i - 1)
    if last_word in ("foot", "feet"):  # "5 foot 10"
        more = _number_without_unit(t, t.after_hyphen(i), highest=11)
        share = 1 / 12
    elif last_word and q.unit.is_money and q.unit.size == 1 and t.text(i) != ",":  # "eight dollars twenty eight"
        more = _number_without_unit(t, j, highest=99)
        more = more if more and more.value >= 10 and (j == i or not t.word(more.end)) else None
        share = 1 / 100
    else:
        return None
    if more is None:
        return None
    amounts = tuple(replace(a, value=a.value + more.value * share) for a in q.amounts)
    return replace(q, amounts=amounts, written=(*q.written, more.value)), more.end


def _finish(t: Tokens, i: int, end: int, amounts: tuple[Amount, ...], numbers: list[Number],
            broken: bool = False) -> tuple[Quantity, int]:
    """Build the quantity, then add its smaller parts and its "per"."""
    q = Quantity(amounts, tuple(abs(n.value) for n in numbers), any(n.not_whole for n in numbers),
                 t[i].start, t[end - 1].end, broken or any(n.broken for n in numbers))
    if not broken:
        while longer := _smaller_part(t, q, end):
            q, end = longer
    per, end = _per(t, end)
    return replace(q, amounts=tuple(replace(a, per=per) for a in q.amounts), end=t[end - 1].end), end


def _currency_first(t: Tokens, i: int, allow_and: bool) -> tuple[Quantity, int] | None:
    """"$8.28", "USD 50", "-$5", "$1.2 million", "$5K"."""
    start = i + 1 if (t.text(i) in MINUS_SIGNS and not t.glued(i)) or t.word(i) == "minus" else i
    if t.word(start) and not t.text(start).isupper():
        return None  # only a sign or a code such as USD stands before its number
    found = units.find(t, start)
    if not found or not found[0][0].is_money:
        return None
    minus_inside = t.text(found[1]) in MINUS_SIGNS  # "$-5"
    number = read_number(t, found[1] + 1 if minus_inside else found[1], allow_and)
    if number is None or number.is_part:
        return None
    if start > i or minus_inside:
        number = replace(number, value=-number.value)
    meanings, end = found[0], number.end
    letters = t.text(end)
    if letters in MONEY_LETTERS and (t.glued(end) or letters not in ("m", "b")) and number.scale == 1:
        number, end = replace(number, value=number.value * MONEY_LETTERS[letters]), end + 1
    whole_digits = len(t.text(end).partition(".")[0])
    if t.is_number(end) and not t.glued(end) and whole_digits in (0, 2, 3) and not number.not_whole \
            and not units.find(t, end + 1):  # "$1 25", "$27 683.49", "$27 .49"
        values = [number.value, *_joined(number, t.text(end))]
        return _finish(t, i, end + 1, tuple(Amount(v, meanings[0]) for v in values), [number], broken=True)
    again = units.find(t, end)
    if again and again[0][0].kind == meanings[0].kind:  # "$15 dollars", but "$28 cents" is broken
        amounts = _amounts(number, [meanings[0], again[0][0]] if again[0][0].size < 1 else meanings)
        return _finish(t, i, again[1], amounts, [number], broken=again[0][0].size < 1)
    return _finish(t, i, end, _amounts(number, meanings), [number])


def _unit_after(t: Tokens, number: Number) -> tuple[Number, tuple[Unit, ...], int] | None:
    """The unit that belongs to a number, with the small words and letters that may stand between them."""
    j = number.end
    if number.is_part:  # "half an hour", "three quarters of an inch", "half of one percent"
        small_words = ("a", "an", "one") if t.word(j) == "of" else ("a", "an")
        j = j + 1 if t.word(j) == "of" else j
        j = j + 1 if t.word(j) in small_words else j
    letters = t.text(j)
    if letters in MONEY_LETTERS and t.glued(j):  # "5k gallons", "1.2M dollars"
        found = units.find(t, j + 1)
        if found and (letters in THOUSAND_LETTERS or found[0][0].is_money):
            return replace(number, value=number.value * MONEY_LETTERS[letters]), *found
    after = t.after_hyphen(j)
    found = units.find(t, after)
    if not found:
        return None
    noun_needs_plural = t.word(found[1] - 1) in units.table().singular_nouns
    if noun_needs_plural and number.value != 1 and after == j:
        return None  # "step 4 set the valve"
    return number, *found


def _unit_last(t: Tokens, i: int, allow_and: bool) -> tuple[Quantity, int] | None:
    """"15 bar", "fifteen-bar", "half an hour", "an hour", and the broken "1 20 volts"."""
    number = _number(t, i, allow_and) or _one(t, i)
    if number is None:
        return None
    found = _unit_after(t, number)
    if found:
        number, meanings, end = found
        return _finish(t, i, end, _amounts(number, meanings), [number])
    second = read_number(t, number.end)
    if second is None or number.is_part or second.is_part or not (t.is_number(i) or t.is_number(number.end)):
        return None
    found = _unit_after(t, second)
    if not found:
        return None
    written = t.text(number.end) if t.is_number(number.end) else f"{second.value:.0f}"
    second, meanings, end = found
    values = [second.value, *([] if number.not_whole else _joined(number, written))]
    return _finish(t, i, end, tuple(Amount(v, unit) for v in values for unit in meanings), [second], broken=True)


def _separator_end(t: Tokens, i: int, words: tuple[str, ...]) -> int | None:
    """The token after a "to", a dash or a "by" at token i, or None when nothing separates two numbers there."""
    return i + 1 if t.word(i) in words or t.text(i) in DASHES else None


def _quantities(t: Tokens, i: int) -> Found | None:
    """The quantity that starts at token i. A range or a size gives several, which share the unit (rule A4).

    After "between", the word "and" can belong to the number ("one hundred and fifty") or stand between two
    numbers. The reading that gives two quantities wins.
    """
    if t.word(i - 1) != "between":
        return _quantities_with(t, i, RANGE_WORDS, allow_and=True)
    words = (*RANGE_WORDS, "and")
    longer = _quantities_with(t, i, words, allow_and=True)
    return longer if longer and len(longer[0]) > 1 else _quantities_with(t, i, words, allow_and=False)


def _quantities_with(t: Tokens, i: int, words: tuple[str, ...], allow_and: bool) -> Found | None:
    first = _currency_first(t, i, allow_and)
    if first:
        q, end = first
        after = _separator_end(t, end, words)
        second = _number(t, after) if after else None
        if second and not q.broken and not units.find(t, t.after_hyphen(second.end)) and after is not None:
            return [q, _share_unit(t, after, second, q, second)], second.end  # "$5 to 10"
        return [q], end
    single = _unit_last(t, i, allow_and)
    if single:
        return [single[0]], single[1]
    number = _number(t, i, allow_and)
    after = _separator_end(t, number.end, words + SIZE_WORDS) if number and not number.is_part else None
    rest = _quantities(t, after) if after else None
    if number and rest and after is not None:  # "5 to 10 bar", "12 by 18 inches"
        return [_share_unit(t, i, number, rest[0][0], _number(t, after)), *rest[0]], rest[1]
    return None


def _share_unit(t: Tokens, i: int, number: Number, other: Quantity, last: Number | None) -> Quantity:
    """Give a number the unit of the other end of its range. "1 to 2 million dollars" shares the million too."""
    scales = [last.scale, 1.0] if last and last.scale != 1 and number.scale == 1 else [1.0]
    amounts = tuple(Amount(number.value * scale, a.unit, a.per) for scale in scales for a in other.amounts)
    return Quantity(tuple(dict.fromkeys(amounts)), (abs(number.value),), number.not_whole,
                    t[i].start, t[number.end - 1].end, number.broken)


def _is_plain_word(t: Tokens, i: int) -> bool:
    """Most words cannot begin a quantity. Seeing that at once makes the reader three times as fast."""
    word = t.word(i)
    return bool(word) and word not in STARTS and word not in ("minus", "negative") and not t.text(i).isupper()


def pieces(text: str) -> list[Piece]:
    """The whole text in order: its words, its bare numbers and its quantities. Punctuation is left out."""
    t = Tokens(text)
    result: list[Piece] = []
    i = 0
    while i < len(t):
        plain = _is_plain_word(t, i)
        found = None if plain else _quantities(t, i)
        if found:
            result += found[0]
            i = found[1]
            continue
        number = None if plain else read_number(t, i)
        if number and not number.is_part:
            result.append(Bare(number.value, t[i].start, t[number.end - 1].end))
            i = number.end
            continue
        if t[i].kind in ("word", "code"):
            result.append(Word(t.text(i).lower(), t[i].start, t[i].end))
        i += 1
    return result


def read(text: str) -> list[Quantity]:
    """The quantities of a text, in order. A missing unit is never guessed."""
    return [piece for piece in pieces(text) if isinstance(piece, Quantity)]
