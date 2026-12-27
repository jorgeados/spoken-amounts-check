"""The 150 planted transcript pairs: invented texts with known labels, written before the reader existed.

The labels follow the rule of the plan (a difference of at most 0.5% is no error). One pair has another label when
every digit counts. It carries that label under the key "every_digit".
"""

import json
import math
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .align import Line, line, pair
from .quantity import pieces, read
from .score import EVERY_DIGIT, KEPT, SILENT, Label, combine, label

FILE = Path(__file__).parents[1] / "planted" / "invented_pairs.jsonl"
MIN_RIGHT = 148  # of 150, the quality bar of the plan


@dataclass(frozen=True)
class Outcome:
    row: dict[str, Any]  # the planted pair, with the label that is expected
    got: Label

    @property
    def right(self) -> bool:
        if self.got.name != self.row["label"]:
            return False
        if self.got.name == SILENT:
            return math.isclose(self.got.factor or 0.0, self.row["factor"], rel_tol=1e-3)
        return bool(self.got.reason == self.row.get("reason", ""))


def label_text(said: str, written: str, transcript: str, size_rule: str) -> Label:
    """Label one transcript. The true quantity stands in square brackets inside the spoken text."""
    before, _, rest = said.partition("[")
    after = rest.partition("]")[2]
    truth = read(written)
    reference = Line([*pieces(before), *truth, *pieces(after)])
    start = len(pieces(before))
    text = line(transcript)
    partner = pair(reference, text)
    found = [text.pieces[partner[k]] if k in partner else None for k in range(start, start + len(truth))]
    return combine([label(t, f, size_rule) for t, f in zip(truth, found, strict=True)])


def run(size_rule: str, file: Path = FILE) -> list[Outcome]:
    rows = [json.loads(row) for row in file.read_text(encoding="utf-8").splitlines()]
    if size_rule == EVERY_DIGIT:
        rows = [{**row, **row.get("every_digit", {})} for row in rows]
    return [Outcome(row, label_text(row["said"], row["true"], row["transcript"], size_rule)) for row in rows]


def hidden_errors(outcomes: list[Outcome]) -> int:
    """Silent errors that were labelled kept. One is too many, because these are the errors that we count."""
    return sum(o.row["label"] == SILENT and o.got.name == KEPT for o in outcomes)


def accepted(outcomes: list[Outcome]) -> bool:
    return sum(o.right for o in outcomes) >= MIN_RIGHT and hidden_errors(outcomes) == 0
