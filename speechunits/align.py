"""Find what one text wrote at the place where another text has a word or a quantity.

This is part D of SCORING.md. A whole quantity counts as one piece, so "eight dollars and twenty eight cents"
and "$8.28" stand opposite each other. The order never changes. Runs of three equal words that occur once in
both texts are fixed before anything else, so a single common word such as "the" cannot pull the texts apart.
"""

from bisect import bisect_left
from collections.abc import Sequence
from dataclasses import dataclass, field

from .quantity import Bare, Piece, Quantity, Word, pieces
from .score import EVERY_DIGIT, KEPT, SILENT, label

RUN = 3
# How strongly two pieces want to stand opposite each other. A word counts 1.
SAME_QUANTITY, SAME_KIND, OTHER_KIND = 4.0, 3.0, 2.0
SAME_NUMBER_NO_UNIT, OTHER_NUMBER_NO_UNIT = 2.0, 1.0


@dataclass
class Line:
    """A text as a row of pieces, with the runs of words that occur only once in it."""

    pieces: list[Piece]
    runs: dict[tuple[str, ...], int] = field(init=False)

    def __post_init__(self) -> None:
        keys = [_key(piece) for piece in self.pieces]
        places: dict[tuple[str, ...], int] = {}
        for i in range(len(keys) - RUN + 1):
            run = tuple(keys[i:i + RUN])
            if "" not in run:
                places[run] = -1 if run in places else i
        self.runs = {run: i for run, i in places.items() if i >= 0}


def line(text: str) -> Line:
    return Line(pieces(text))


def _key(piece: Piece) -> str:
    """How a piece takes part in a run of equal words. A quantity never does: it is what we look for."""
    if isinstance(piece, Word):
        return piece.text
    return f"#{piece.value:g}" if isinstance(piece, Bare) else ""


def _pull(a: Piece, b: Piece) -> float:
    """How much two pieces belong together. Zero means that they cannot stand opposite each other."""
    if isinstance(a, Quantity) and isinstance(b, Quantity):
        name = label(a, b, EVERY_DIGIT).name
        return SAME_QUANTITY if name == KEPT else SAME_KIND if name == SILENT else OTHER_KIND
    if {type(a), type(b)} == {Quantity, Bare} and not isinstance(a, Word) and not isinstance(b, Word):
        return SAME_NUMBER_NO_UNIT if a.value == b.value else OTHER_NUMBER_NO_UNIT
    return 1.0 if _key(a) == _key(b) != "" else 0.0


def _longest_rising(pairs: list[tuple[int, int]]) -> list[tuple[int, int]]:
    """The longest row of pairs in which both numbers rise. The pairs come sorted by the number in front."""
    ends: list[int] = []  # the smallest last number of a row of each length
    rows: list[int] = []  # the pair that ends this row
    before: list[int] = []
    for k, (_, j) in enumerate(pairs):
        length = bisect_left(ends, j)
        before.append(rows[length - 1] if length else -1)
        if length == len(ends):
            ends.append(j)
            rows.append(k)
        else:
            ends[length], rows[length] = j, k
    result = []
    k = rows[-1] if rows else -1
    while k >= 0:
        result.append(pairs[k])
        k = before[k]
    return result[::-1]


def _best_pairs(a: Sequence[Piece], b: Sequence[Piece]) -> list[tuple[int, int]]:
    """The pairing of two short rows with the greatest total pull. The order never changes."""
    pulls = [[_pull(x, y) for y in b] for x in a]
    best = [[0.0] * (len(b) + 1) for _ in range(len(a) + 1)]
    for i in range(len(a) - 1, -1, -1):
        for j in range(len(b) - 1, -1, -1):
            together = best[i + 1][j + 1] + pulls[i][j] if pulls[i][j] else 0.0
            best[i][j] = max(together, best[i + 1][j], best[i][j + 1])
    result, i, j = [], 0, 0
    while i < len(a) and j < len(b):
        if pulls[i][j] and best[i][j] == best[i + 1][j + 1] + pulls[i][j]:
            result.append((i, j))
            i, j = i + 1, j + 1
        elif best[i][j] == best[i + 1][j]:
            i += 1
        else:
            j += 1
    return result


def pair(a: Line, b: Line) -> dict[int, int]:
    """For the pieces of a: the piece of b that stands at the same place. Pieces without a partner are left out."""
    shared = sorted((i, b.runs[run]) for run, i in a.runs.items() if run in b.runs)
    middle = RUN // 2
    fixed = [(i + middle, j + middle) for i, j in _longest_rising(shared)]
    result: dict[int, int] = {}
    from_i = from_j = 0
    for i, j in [*fixed, (len(a.pieces), len(b.pieces))]:
        if from_i < i and from_j < j:
            for x, y in _best_pairs(a.pieces[from_i:i], b.pieces[from_j:j]):
                result[from_i + x] = from_j + y
        if i < len(a.pieces):
            result[i] = j
        from_i, from_j = i + 1, j + 1
    return result
