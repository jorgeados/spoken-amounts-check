"""Label every reading: each true quantity in each transcript."""

from collections.abc import Iterator
from dataclasses import dataclass

from .align import Line, line, pair
from .quantity import Quantity
from .score import Label, combine, label
from .source import Dataset, Item, TrueQuantity


@dataclass(frozen=True)
class Written:
    """One transcript as a row of pieces, and which of them stand opposite the pieces of the true text."""

    line: Line
    partner: dict[int, int]


Transcripts = dict[tuple[str, str], Written]  # by recording and system


@dataclass(frozen=True)
class Reading:
    """One quantity in one transcript."""

    recording: str
    speaker: str
    quantity: str
    type: str
    system: str
    label: Label
    places: tuple[int | None, ...]  # where its parts stand in the transcript
    benchmark_right: bool  # the benchmark's own decision
    benchmark_reason: str

    @property
    def key(self) -> tuple[str, str]:
        """The quantity itself, whatever system wrote it. The gate counts these."""
        return self.recording, self.quantity

    def written(self, line_: Line) -> Iterator[tuple[Quantity, int]]:
        """The quantities that the system wrote for this one, with their places in the transcript."""
        for place in self.places:
            piece = None if place is None else line_.pieces[place]
            if place is not None and isinstance(piece, Quantity):
                yield piece, place


def _read(item: Item, quantity: TrueQuantity, system: str, written: Written, size_rule: str) -> Reading:
    places = tuple(written.partner.get(place) for place in quantity.places)
    found = [None if place is None else written.line.pieces[place] for place in places]
    decision = item.decisions[system][quantity.index]
    return Reading(item.id, item.speaker, quantity.id, quantity.type, system,
                   combine([label(true, piece, size_rule) for true, piece in zip(quantity.parts, found, strict=True)]),
                   places, decision.right, decision.reason)


def align_all(data: Dataset) -> Transcripts:
    """Cut every transcript into pieces and align it with the true text. This does not depend on a size rule."""
    result = {}
    for item in data.items:
        if item.true_quantities:
            for system in data.systems:
                written = line(item.transcripts[system.id])
                result[item.id, system.id] = Written(written, pair(item.reference, written))
    return result


def label_all(data: Dataset, transcripts: Transcripts, size_rule: str) -> list[Reading]:
    """Every reading of every system."""
    return [_read(item, quantity, system.id, transcripts[item.id, system.id], size_rule)
            for item in data.items for system in data.systems for quantity in item.true_quantities]
