"""Label every spoken amount in one transcript, with the reader and the scorer of `speechunits`. Rule 2."""

from dataclasses import dataclass

from speechunits.align import Line, line, pair
from speechunits.example import excerpt
from speechunits.score import KEPT, SILENT, VISIBLE, Label, combine, label
from speechunits.source import Item, TrueQuantity

RIGHT = KEPT


@dataclass(frozen=True)
class Reading:
    """One true amount in one transcript."""

    recording: str
    quantity: str
    type: str
    true: str
    label: Label  # under the size rule that counts
    strict: Label  # under the rule "every digit counts"
    said: str  # the spoken text around the amount
    written: str  # the transcript at the same place


def _at_the_same_place(quantity: TrueQuantity, written: Line, partner: dict[int, int], text: str) -> str:
    """The transcript around the amount. When nothing stands there, the text between its neighbours."""
    places = [partner[place] for place in quantity.places if place in partner]
    if places:
        return excerpt(text, written.pieces[min(places)].start, written.pieces[max(places)].end)
    before = [partner[i] for i in partner if i < quantity.places[0]]
    behind = [partner[i] for i in partner if i > quantity.places[-1]]
    start = written.pieces[max(before)].end if before else 0
    end = written.pieces[min(behind)].start if behind else len(text)
    return excerpt(text, start, max(start, end))


def read_transcript(item: Item, text: str, size_rule: str, strict_rule: str) -> list[Reading]:
    written = line(text)
    partner = pair(item.reference, written)
    result = []
    for quantity in item.true_quantities:
        found = [written.pieces[partner[place]] if place in partner else None for place in quantity.places]
        by_rule = {rule: combine([label(true, piece, rule) for true, piece in zip(quantity.parts, found, strict=True)])
                   for rule in (size_rule, strict_rule)}
        result.append(Reading(item.id, quantity.id, quantity.type, quantity.written, by_rule[size_rule],
                              by_rule[strict_rule], excerpt(item.said, *quantity.spoken_at),
                              _at_the_same_place(quantity, written, partner, text)))
    return result


__all__ = ["RIGHT", "SILENT", "VISIBLE", "Reading", "read_transcript"]
