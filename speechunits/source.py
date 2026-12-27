"""Load the released transcripts together with the true quantities. Part E of SCORING.md.

The loader refuses healthcare recordings, leaves out what the reader cannot judge, and counts each system once.
"""

import hashlib
import json
import re
import tomllib
from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import Any

from .align import Line
from .quantity import Piece, Quantity, pieces, read
from .released import BadData, Decision, Released, read_released
from .score import EVERY_DIGIT, KEPT, label

SYSTEMS = Path(__file__).parents[1] / "systems.toml"
TYPES = {"currency_amount": "money", "percentage": "percentage", "measurement": "measurement"}
OTHER_TYPES = frozenset((
    "email_address", "phone_number", "phone_extension", "person_or_team_name", "postal_address", "url", "ip_address",
    "port_number", "command", "cli_flag", "file_path", "environment_variable", "code_symbol", "version",
    "reference_id", "product_code", "account_or_record_number", "plain_number", "date", "time",
    "acronym_or_initialism", "spelled_sequence", "domain_term"))
REFUSED_DOMAIN, REFUSED_SCENARIO = "healthcare_admin", "clinic_billing_call"
MOST_LEFT_OUT = 0.05  # rule E2


@dataclass(frozen=True)
class System:
    id: str
    company: str
    group: str  # "main" or "extra"


@dataclass(frozen=True)
class TrueQuantity:
    id: str
    index: int  # its place among all true values of the recording
    type: str  # "money", "percentage" or "measurement"
    said: str
    written: str
    spoken_at: tuple[int, int]  # its place in the spoken text
    parts: tuple[Quantity, ...]  # one, or several for a range or a size
    places: tuple[int, ...]  # where the parts stand in the reference


@dataclass(frozen=True)
class Item:
    """One recording. `accent` comes from the benchmark. No result is shown by accent, as its data card asks."""

    id: str
    speaker: str
    accent: str
    said: str
    reference: Line
    true_quantities: tuple[TrueQuantity, ...]
    transcripts: dict[str, str] = field(default_factory=dict)  # by system
    decisions: dict[str, tuple[Decision, ...]] = field(default_factory=dict)  # by system, for all true values


@dataclass(frozen=True)
class LeftOut:
    recording: str
    quantity: str
    said: str
    written: str
    why: str


@dataclass
class Reference:
    """What the metadata gives before any transcript is opened."""

    items: list[Item]
    left_out: list[LeftOut]
    refused: int  # healthcare recordings
    values: dict[str, list[str]]  # every recording: the written forms of all its true values, of every type
    in_file: dict[str, int]  # recordings, values and quantities by type, before anything is refused

    @property
    def quantities(self) -> int:
        return sum(len(item.true_quantities) for item in self.items)

    @property
    def share_left_out(self) -> float:
        total = self.quantities + len(self.left_out)
        return len(self.left_out) / total if total else 0.0


@dataclass
class Dataset:
    items: list[Item]
    systems: list[System]
    benchmark_scores: dict[str, float]  # share of right values of every type, by the benchmark's own decisions
    doubles: list[str]


def _find_spoken(text: str, wanted: Sequence[str]) -> list[tuple[int, int] | None]:
    """Where each spoken value stands in the spoken text.

    The values come in the order of the text. A value that is not found behind the one before it is searched in
    the whole text, and a place is used only once.
    """
    places: list[tuple[int, int] | None] = []
    used: list[tuple[int, int]] = []
    behind = 0
    for value in wanted:
        words = r"\s+".join(re.escape(word) for word in value.split())
        found = [match.span() for match in re.finditer(rf"(?<!\w){words}(?!\w)", text, re.IGNORECASE)] if words else []
        free = [span for span in found if all(span[1] <= a or b <= span[0] for a, b in used)]
        best = next((span for span in free if span[0] >= behind), free[0] if free else None)
        places.append(best)
        if best:
            used.append(best)
            behind = best[1]
    return places


def _why_left_out(said: str, written: str, place: tuple[int, int] | None) -> str:
    """The reason why a true quantity cannot be judged fairly, or "" when it can (rule E2)."""
    true, spoken = read(written), read(said)
    if not true:
        return "the reader finds no quantity in the written form"
    if not spoken:
        return "the reader finds no quantity in the spoken form"
    same = len(true) == len(spoken) and all(
        label(t, s, EVERY_DIGIT).name == KEPT for t, s in zip(true, spoken, strict=True))
    if not same:
        return "the spoken and the written form differ"
    return "" if place else "the spoken form does not stand in the spoken text"


def _item(row: dict[str, Any], left_out: list[LeftOut]) -> Item:
    said = row["transcripts"]["acoustic"]
    places = _find_spoken(said, [entity["acoustic"] for entity in row["entities"]])
    wanted = []
    for index, (entity, place) in enumerate(zip(row["entities"], places, strict=True)):
        if entity["type"] not in TYPES:
            continue
        why = _why_left_out(entity["acoustic"], entity["canonical"], place)
        if why or place is None:
            left_out.append(LeftOut(row["audio_id"], entity["id"], entity["acoustic"], entity["canonical"], why))
        else:
            wanted.append((place, index, entity))
    row_of_pieces: list[Piece] = []
    quantities = []
    behind = 0
    for (start, end), index, entity in sorted(wanted, key=lambda found: found[0]):
        row_of_pieces += pieces(said[behind:start])
        parts = tuple(read(entity["canonical"]))
        where = tuple(range(len(row_of_pieces), len(row_of_pieces) + len(parts)))
        row_of_pieces += parts
        quantities.append(TrueQuantity(entity["id"], index, TYPES[entity["type"]], entity["acoustic"],
                                       entity["canonical"], (start, end), parts, where))
        behind = end
    row_of_pieces += pieces(said[behind:])
    return Item(row["audio_id"], row["speaker"]["id"], row["speaker"]["accent"], said, Line(row_of_pieces),
                tuple(quantities))


def _count_types(rows: Sequence[dict[str, Any]]) -> dict[str, int]:
    """How much the file holds. An unknown type stops the run, because a renamed type would be lost in silence."""
    types = Counter(entity["type"] for row in rows for entity in row["entities"])
    if unknown := {*types} - {*TYPES} - OTHER_TYPES:
        raise BadData(f"unknown types of values: {', '.join(sorted(unknown))}")
    return {"recordings": len(rows), "values": types.total(), **{name: types[key] for key, name in TYPES.items()}}


def load_reference(metadata: Path) -> Reference:
    """Read the true texts. No transcript is opened here, so the reader can be repaired before the freeze."""
    rows = [json.loads(line) for line in metadata.read_text(encoding="utf-8").splitlines() if line.strip()]
    in_file = _count_types(rows)
    left_out: list[LeftOut] = []
    items = []
    refused = 0
    for row in rows:
        if row["domain"] == REFUSED_DOMAIN or row["scenario"] == REFUSED_SCENARIO:
            refused += 1
        else:
            items.append(_item(row, left_out))
    return Reference(items, left_out, refused, in_file=in_file,
                     values={row["audio_id"]: [entity["canonical"] for entity in row["entities"]] for row in rows})


def load_systems(path: Path = SYSTEMS) -> list[System]:
    """The list of systems with their companies."""
    return [System(**row) for row in tomllib.loads(path.read_text(encoding="utf-8"))["system"]]


def files_without_doubles(folders: Sequence[Path]) -> tuple[dict[str, Path], list[str]]:
    """One file for each system. The folder that is named earlier wins (rule E4)."""
    chosen: dict[str, Path] = {}
    doubles = []
    for folder in folders:
        for path in sorted(folder.glob("*.json")):
            if path.stem in chosen:
                same = path.read_bytes() == chosen[path.stem].read_bytes()
                doubles.append(f"{path.stem} ({'the same bytes' if same else 'another content'})")
            else:
                chosen[path.stem] = path
    return chosen, doubles


def load(reference: Reference, folders: Sequence[Path], systems: Sequence[System]) -> Dataset:
    """Add the transcripts to the true quantities."""
    files, doubles = files_without_doubles(folders)
    listed = {system.id for system in systems}
    if files.keys() != listed:
        raise BadData(f"files of systems that are not listed: {sorted(files.keys() - listed)}; "
                      f"listed systems without a file: {sorted(listed - files.keys())}")
    released: dict[str, dict[str, Released]] = {}
    contents: dict[str, str] = {}
    for system in systems:
        released[system.id] = read_released(files[system.id], reference.values)
        texts = "\n".join(row.text for _, row in sorted(released[system.id].items()))
        content = hashlib.sha256(texts.encode()).hexdigest()
        if content in contents:
            raise BadData(f"{system.id} and {contents[content]} hold the same transcripts, so they are one system")
        contents[content] = system.id
    items = [replace(item, transcripts={name: rows[item.id].text for name, rows in released.items()},
                     decisions={name: rows[item.id].decisions for name, rows in released.items()})
             for item in reference.items]
    scores = {}
    for name, rows in released.items():
        right = [decision.right for row in rows.values() for decision in row.decisions]
        scores[name] = sum(right) / len(right)
    return Dataset(items, list(systems), scores, doubles)
