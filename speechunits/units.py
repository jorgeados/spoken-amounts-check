"""The table of units: what a spelling means, what it measures, and how big it is.

The table itself is `units.toml`. This module adds the prefixed units (kilo, milli, ...), the squares and the
cubes, and finds the unit that stands at a place in a text. One spelling can have several normal meanings
("pounds"), so a search returns all of them.
"""

import tomllib
from collections import defaultdict
from dataclasses import dataclass
from functools import cache
from pathlib import Path

from .tokens import Tokens

TABLE = Path(__file__).with_name("units.toml")
# Prefix: size, symbols. "u" is how a keyboard writes the Greek letter.
PREFIXES: dict[str, tuple[float, tuple[str, ...]]] = {
    "nano": (1e-9, ("n",)), "micro": (1e-6, ("\u00b5", "u")), "milli": (1e-3, ("m",)), "centi": (1e-2, ("c",)),
    "deci": (1e-1, ("d",)), "hecto": (1e2, ("h",)), "kilo": (1e3, ("k",)), "mega": (1e6, ("M",)),
    "giga": (1e9, ("G",)), "tera": (1e12, ("T",)), "peta": (1e15, ("P",)), "pico": (1e-12, ("p",)),
    "kibi": (2.0**10, ("Ki",)), "mebi": (2.0**20, ("Mi",)), "gibi": (2.0**30, ("Gi",)), "tebi": (2.0**40, ("Ti",))}
LITERS_PER_CUBIC_METER = 1000.0
LONGEST_NAME = 7  # tokens, enough for "pounds per square inch" and for "p . s . i ."


@dataclass(frozen=True)
class Unit:
    name: str
    kind: str
    size: float  # base units in one unit
    zero: float = 0.0  # added before the size is applied, for temperatures

    @property
    def is_money(self) -> bool:
        return self.kind.startswith("money")

    def to_base(self, value: float) -> float:
        return (value + self.zero) * self.size

    def from_base(self, value: float) -> float:
        return value / self.size - self.zero


@dataclass(frozen=True)
class Table:
    names: dict[str, tuple[Unit, ...]]  # spoken names in lower case
    symbols: dict[str, tuple[Unit, ...]]  # symbols in their exact case
    folded: dict[str, tuple[Unit, ...]]  # symbols in lower case, for transcripts that lose the case
    not_before: dict[str, frozenset[str]]  # unit name: the words that show that it is no unit
    not_after_a: frozenset[str]
    singular_nouns: frozenset[str]


@cache
def table() -> Table:
    """Read the table once and add everything that follows from it by rule."""
    raw = tomllib.loads(TABLE.read_text(encoding="utf-8"))
    options, nouns = raw.pop("options"), raw.pop("counted")["nouns"]
    names: dict[str, list[Unit]] = defaultdict(list)
    symbols: dict[str, list[Unit]] = defaultdict(list)
    not_before: dict[str, frozenset[str]] = {}

    def add(unit: Unit, say: list[str], write: list[str]) -> None:
        for spelling in say:
            names[spelling].append(unit)
        for spelling in write:
            symbols[spelling].append(unit)

    def add_with_powers(unit: Unit, say: list[str], write: list[str], powers: bool) -> None:
        add(unit, say, write)
        if not powers:
            return
        letters = [symbol for symbol in write if symbol.isalpha()]
        square = Unit(f"square {unit.name}", "area", unit.size**2)
        add(square, [f"square {name}" for name in say] + [f"sq {symbol.lower()}" for symbol in letters],
            [symbol + end for symbol in letters for end in ("\u00b2", "2")])
        cube = Unit(f"cubic {unit.name}", "volume", unit.size**3 * LITERS_PER_CUBIC_METER)
        add(cube, [f"cubic {name}" for name in say] + [f"cu {symbol.lower()}" for symbol in letters],
            [symbol + end for symbol in letters for end in ("\u00b3", "3")])

    for kind, units in raw.items():
        for key, entry in units.items():
            unit = Unit(key.replace("_", " "), kind, entry["size"], entry.get("zero", 0.0))
            powers = entry.get("powers", False)
            add_with_powers(unit, entry["say"], entry["write"] if entry.get("alone", True) else [], powers)
            not_before[unit.name] = frozenset(entry.get("not_before", []))
            for prefix in entry.get("prefixes", []):
                size, letters = PREFIXES[prefix]
                bigger = Unit(prefix + unit.name, kind, unit.size * size)
                symbols_with_prefix = [letter + symbol for letter in letters for symbol in entry["write"]]
                add_with_powers(bigger, [prefix + name for name in entry["say"]], symbols_with_prefix, powers)
                # Transcripts also split a prefix from its unit: "kilo pascals", "k Pa". But "5 m a day" is no mA.
                apart = [f"{prefix} {name}" for name in entry["say"]]
                apart += [f"{letter} {symbol}".lower() for letter in letters for symbol in entry["write"]
                          if symbol != "A"]
                add(bigger, apart, [])
    for one, many in nouns:
        add(Unit(one, f"number of {many}", 1.0), [one, many], [])

    folded: dict[str, list[Unit]] = defaultdict(list)
    for symbol, meanings in symbols.items():
        folded[symbol.lower()] += [unit for unit in meanings if unit not in folded[symbol.lower()]]
    return Table(names={k: tuple(v) for k, v in names.items()}, symbols={k: tuple(v) for k, v in symbols.items()},
                 folded={k: tuple(v) for k, v in folded.items()}, not_before=not_before,
                 not_after_a=frozenset(options["not_after_a"]), singular_nouns=frozenset(one for one, _ in nouns))


def _symbol_meanings(t: Tokens, i: int, end: int) -> tuple[Unit, ...]:
    """The meanings of the tokens i to end, joined and read as one symbol such as "kPa" or "P.S.I."."""
    parts = [t.text(k) for k in range(i, end) if t.text(k) != "."]
    joined = "".join(parts).replace("\u03bc", "\u00b5").replace("\u2126", "\u03a9").replace("\u00ba", "\u00b0")
    letters = parts[1:] if joined.startswith("\u00b0") else parts
    spelled_out = len(parts) > 1 and all(len(part) == 1 and part.isalpha() for part in letters)
    if not (spelled_out or all(t.glued(k) for k in range(i + 1, end))):
        return ()
    if (joined == "us" and not t.glued(i)) or (len(parts) > 1 and parts[-1] == "a"):
        return ()  # the words "us" and "a", as in "5 m a day"
    if joined.lower() == "in" and not t.glued(i) and end < len(t) and (t.word(end) or t.is_number(end)):
        return ()  # "10 in the drawing"
    exact = table().symbols.get(joined, ())
    if exact or (len(joined) == 1 and joined not in "vw"):
        return exact
    return table().folded.get(joined.lower(), ())


def _is_another_word(t: Tokens, end: int, unit: Unit) -> bool:
    """True for "bar stools" and "bars of chocolate", but not for "bars of pressure"."""
    if t.word(end) == "of" and t.word(end + 1) == unit.kind:
        return False
    return t.word(end) in table().not_before.get(unit.name, ())


def find(t: Tokens, i: int) -> tuple[tuple[Unit, ...], int] | None:
    """The unit that starts at token i, with all its normal meanings, and the token after it.

    The longest spelling wins, so "pounds per square inch" is never read as "pounds".
    """
    for end in range(min(len(t), i + LONGEST_NAME), i, -1):
        if t.text(end - 1) == "." and end - 1 > i and len(t.text(i)) > 1:
            continue  # the full stop of a sentence is no part of a unit
        name = " ".join(t.text(k).lower() for k in range(i, end) if t.text(k) not in (".", "-"))
        meanings = table().names.get(name, ()) or _symbol_meanings(t, i, end)
        meanings = tuple(unit for unit in meanings if not _is_another_word(t, end, unit))
        if meanings:
            return meanings, end
    return None
