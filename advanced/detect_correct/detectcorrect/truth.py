"""Compare one transcript with the true text: words, spoken amounts and entity values, each with its place.

Words: a word of the transcript is wrong when it matches neither the written nor the spoken form of the true text.
Amounts: the reader, the alignment and the labels of `speechunits`, as in the small test.
Entities: every value that the benchmark marks (names, numbers, dates, addresses, codes, amounts ...). A value is right
when its letters and digits stand at its place in the transcript, in the written or in the spoken form.
"""

import json
import re
from dataclasses import dataclass
from functools import cache
from typing import Any

import jiwer
from speechaudio import settings, wer
from speechaudio.data import Item, Recording, refused
from speechunits.align import line, pair
from speechunits.quantity import Piece, Quantity
from speechunits.score import HALF_PERCENT, KEPT, combine, label

Token = tuple[str, int, int]  # the word in small letters and digits, and its place in the text


def tokens(text: str) -> list[Token]:
    return [(m.group().lower(), m.start(), m.end()) for m in re.finditer(r"[^\W_]+(?:'[^\W_]+)?", text)]


def hits(reference: str, transcript: list[Token]) -> dict[int, int]:
    """The words of the reference that the transcript has at the same place: {number in reference: number in transcript}."""
    a = [t[0] for t in tokens(reference)]
    if not a or not transcript:
        return {}
    found = jiwer.process_words(" ".join(a), " ".join(t[0] for t in transcript))
    return {c.ref_start_idx + k: c.hyp_start_idx + k for c in found.alignments[0] if c.type == "equal"
            for k in range(c.ref_end_idx - c.ref_start_idx)}


# ---- words ---------------------------------------------------------------------------------------------------------

@dataclass(frozen=True)
class SaidWord:
    start: int
    end: int
    p: float
    wrong: bool


def place_words(words: list[list[Any]]) -> tuple[str, list[tuple[int, int, float]]]:
    """The text that the words make together, and the place of each word in it."""
    text, places = "", []
    for word, p in words:
        places.append((len(text) + len(word) - len(word.lstrip()), len(text) + len(word), p))
        text += word
    return text, places


def judge_words(recording: Recording, words: list[list[Any]]) -> tuple[str, list[SaidWord]]:
    text, places = place_words(words)
    said = tokens(text)
    good = {*hits(recording.written, said).values()} | {*hits(recording.spoken, said).values()}
    result = []
    for start, end, p in places:
        inside = [i for i, (_, a, b) in enumerate(said) if a < end and start < b]
        if inside:  # a lone punctuation mark is no word
            result.append(SaidWord(start, end, p, any(i not in good for i in inside)))
    return text, result


# ---- amounts -------------------------------------------------------------------------------------------------------

@dataclass(frozen=True)
class SaidAmount:
    recording: str
    speaker: str
    quantity: str
    label: str
    pieces: tuple[Piece | None, ...]
    span: tuple[int, int]  # its place in the transcript; when nothing stands there, the gap between its neighbours


def amounts_in(item: Item, text: str) -> list[SaidAmount]:
    written = line(text)
    partner = pair(item.reference, written)
    result = []
    for q in item.true_quantities:
        found = tuple(written.pieces[partner[p]] if p in partner else None for p in q.places)
        name = combine([label(t, f, HALF_PERCENT) for t, f in zip(q.parts, found, strict=True)]).name
        present = [f for f in found if f is not None]
        if present:
            span = min(f.start for f in present), max(f.end for f in present)
        else:
            before = [partner[i] for i in partner if i < q.places[0]]
            behind = [partner[i] for i in partner if i > q.places[-1]]
            start = written.pieces[max(before)].start if before else 0
            span = start, max(start, written.pieces[min(behind)].end if behind else len(text))
        result.append(SaidAmount(item.id, item.speaker, q.id, name, found, span))
    return result


def same_amount(x: Piece | None, y: Piece | None) -> bool:
    return isinstance(x, Quantity) and isinstance(y, Quantity) and label(x, y, HALF_PERCENT).name == KEPT


@dataclass(frozen=True)
class Flags:
    """What a second system flags in the first one. Only the two transcripts are read, never the true text."""

    first: set[int]  # where amounts of the first transcript start that the second one does not confirm
    second: set[int]  # where amounts of the second transcript start that the first one does not have


def disagreements(first: str, second: str) -> Flags:
    a, b = line(first), line(second)
    partner = pair(a, b)
    back = {j: i for i, j in partner.items()}
    return Flags({x.start for i, x in enumerate(a.pieces) if isinstance(x, Quantity)
                  and not same_amount(x, b.pieces[partner[i]] if i in partner else None)},
                 {y.start for j, y in enumerate(b.pieces) if isinstance(y, Quantity)
                  and not (j in back and isinstance(a.pieces[back[j]], Quantity))})


def flagged(flags: Flags, first: SaidAmount, second: SaidAmount) -> bool:
    """Is this true amount flagged? The true text is used only here, to score the flags."""
    return any(p is not None and p.start in places for said, places in ((first, flags.first), (second, flags.second))
               for p in said.pieces)


def lowest(span: tuple[int, int], places: list[tuple[int, int, float]]) -> float:
    """The lowest word probability inside a place. Nothing there counts as no confidence."""
    return min((p for a, b, p in places if a < span[1] and span[0] < b), default=0.0)


# ---- entity values -------------------------------------------------------------------------------------------------

@dataclass(frozen=True)
class Entity:
    id: str
    type: str
    written: str
    spoken: str
    written_at: tuple[int, int]
    spoken_at: tuple[int, int]


def _fill(template: str, entities: list[dict[str, Any]], form: str) -> dict[str, tuple[int, int]]:
    """Where each value stands in the text that the template makes."""
    values = {e["id"]: e[form] for e in entities}
    result, length, behind = {}, 0, 0
    for m in re.finditer(r"<([^<>\s]+)>", template):
        if m.group(1) not in values:
            continue
        length += m.start() - behind
        result[m.group(1)] = (length, length + len(values[m.group(1)]))
        length, behind = result[m.group(1)][1], m.end()
    return result


@cache
def entities() -> dict[str, list[Entity]]:
    result = {}
    for row in map(json.loads, settings.METADATA.read_text(encoding="utf-8").splitlines()):
        if refused(row):
            continue
        texts, found = row["transcripts"], []
        w, s = (_fill(texts["template"], row["entities"], form) for form in ("canonical", "acoustic"))
        for e in row["entities"]:
            if e["id"] in w and texts["canonical"][slice(*w[e["id"]])] == e["canonical"] \
                    and texts["acoustic"][slice(*s[e["id"]])] == e["acoustic"]:
                found.append(Entity(e["id"], e["type"], e["canonical"], e["acoustic"], w[e["id"]], s[e["id"]]))
        result[row["audio_id"]] = found
    return result


SPOKEN_SIGNS = r"\b(?:dot|dash|hyphen|slash|underscore|colon|plus|at|point|comma)\b"


def compact(text: str) -> str:
    return re.sub(r"[^a-z0-9$%@+]", "", wer.normalizer()(plain_dates(text)).lower())


def bare(text: str) -> str:
    """Letters and digits only. "dot" and "." are the same: a listener hears both the same way."""
    return re.sub(r"[\W_]+", "", re.sub(SPOKEN_SIGNS, " ", plain_dates(text).lower()))


def plain_dates(text: str) -> str:
    return re.sub(r"(\d)(?:st|nd|rd|th)\b(?: of\b)?", r"\1", text)


@dataclass(frozen=True)
class SaidEntity:
    recording: str
    speaker: str
    id: str
    type: str
    right: bool
    span: tuple[int, int]


def _region(reference: str, at: tuple[int, int], said: list[Token], pairs: dict[int, int], size: int) -> tuple[int, int]:
    """The place in the transcript between the nearest matching words on both sides of the value."""
    inside = [i for i, (_, a, b) in enumerate(tokens(reference)) if a < at[1] and at[0] < b]
    first, last = (inside[0], inside[-1]) if inside else (0, 0)
    before = max((j for i, j in pairs.items() if i < first), default=-1)
    behind = min((j for i, j in pairs.items() if i > last), default=len(said))
    start = said[before][2] if before >= 0 else 0
    return start, max(start, said[behind][1] if behind < len(said) else size)


def entities_in(recording: Recording, text: str) -> list[SaidEntity]:
    said = tokens(text)
    by_form = {"written": hits(recording.written, said), "spoken": hits(recording.spoken, said)}
    result = []
    for e in entities()[recording.id]:
        spans = [_region(recording.written, e.written_at, said, by_form["written"], len(text)),
                 _region(recording.spoken, e.spoken_at, said, by_form["spoken"], len(text))]
        wanted = [f for f in (e.written, e.spoken)]
        right = any(f(w) and f(w) in f(text[a:b]) for a, b in spans for w in wanted for f in (compact, bare))
        result.append(SaidEntity(recording.id, recording.speaker, e.id, e.type, right,
                                 min(spans, key=lambda s: s[1] - s[0])))
    return result
