"""Write an invented data set in the layout of the released files, with planted errors and known labels.

It serves the demo and the tests. The speakers, the systems, their companies and every transcript are made up, so
no number that comes from here is a result. The planted labels are returned, and the tests compare them with what
the program finds.
"""

import json
import random
import tomllib
from collections import Counter
from collections.abc import Iterator, Mapping, Sequence
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Any

from .numerals import ONES
from .run import Inputs, Key
from .score import EVERY_DIGIT, HALF_PERCENT, KEPT, SILENT, SIZE_RULES
from .source import REFUSED_DOMAIN, REFUSED_SCENARIO, TYPES, System

MATERIAL = Path(__file__).with_name("invented.toml")
RELEASED_TYPE = {name: key for key, name in TYPES.items()}
DIGIT_WORDS = {str(value): word for word, value in ONES.items()}
MAIN, PAPER, OLDER = "main/predictions", "main/paper_predictions", "older_copy/predictions"
MISSING = ("", "visible", None)  # the system wrote nothing at this place
DEMO_DAY = date(2026, 12, 25)  # a fixed day, so that the demo page is the same whenever it is built


@dataclass(frozen=True)
class InventedSystem:
    id: str
    company: str
    folder: str
    wrong: float  # chance to get a quantity wrong
    confused: float  # chance to get a word around it wrong, for the words that the material lists


SYSTEMS = (
    InventedSystem("invented_a_batch", "Company A", MAIN, 0.02, 0.1),
    InventedSystem("invented_a_live", "Company A", MAIN, 0.05, 0.4),
    InventedSystem("invented_b_batch", "Company B", MAIN, 0.03, 0.1),
    InventedSystem("invented_b_live", "Company B", MAIN, 0.06, 0.5),
    InventedSystem("invented_c_batch", "Company C", MAIN, 0.04, 0.2),
    InventedSystem("invented_d_live", "Company D", MAIN, 0.07, 0.6),
    InventedSystem("invented_e_batch", "Company E", MAIN, 0.05, 0.3),
    InventedSystem("invented_e_live", "Company E", MAIN, 0.08, 0.6),
    InventedSystem("invented_f_weak", "Company F", MAIN, 0.80, 1),
    InventedSystem("invented_c_old", "Company C", PAPER, 0.09, 0.5),
    InventedSystem("invented_g_old", "Company G", OLDER, 0.12, 0.8),
)
DOUBLES = ("invented_a_batch", "invented_c_batch")  # also written into the older copy, as in the released files


@dataclass(frozen=True)
class Planted:
    """The invented files, and what the scorer must find in them."""

    inputs: Inputs
    labels: dict[str, dict[Key, tuple[str, float | None]]]  # by size rule
    reasons: dict[str, dict[Key, str]]  # by size rule, for the readings where the invented benchmark differs


def _spoken_digits(number: str) -> str:
    return " ".join(DIGIT_WORDS[digit] for digit in number)


def _confuse(text: str, chance: float, confusions: Mapping[str, str], rng: random.Random) -> str:
    """Get some of the words around a quantity wrong. The quantities stand as "{0}" and stay as they are."""
    words = []
    for word in text.split(" "):
        plain = word.strip(".,").lower()
        words.append(word.lower().replace(plain, confusions[plain])
                     if plain in confusions and rng.random() < chance else word)
    return " ".join(words)


def _recording(i: int, speakers: int, material: Mapping[str, Any], rng: random.Random) -> dict[str, Any]:
    """One recording as a frame with places for its values, plus these values."""
    number = str(rng.randrange(1000, 9999))
    said = [rng.choice(material["openings"])]
    chosen = rng.sample(material["quantity"], k=rng.choice((1, 2, 2, 3)))
    for quantity in chosen:
        said.append(quantity.get("scene") or rng.choice(material["scenes"][quantity["type"]]))
    said.append(rng.choice(material["closings"]))
    frame = " ".join(said).replace("{name}", rng.choice(material["names"]))
    values = [{"type": "reference_id", "said": _spoken_digits(number), "written": number, "right": [number]}
              for _ in range(frame.count("{number}"))]
    order = [part.split("}")[0] for part in frame.split("{")[1:]]
    pool = {"number": iter(values), "q": iter(chosen)}
    in_order = [next(pool[name]) for name in order]
    for k, name in enumerate(order):
        frame = frame.replace("{" + name + "}", "{" + str(k) + "}", 1)
    # Two kinds of recording must be refused by the loader.
    domain, scenario = "finance_billing", "invoice_reconciliation"
    if i % 16 == 5:
        domain, scenario = REFUSED_DOMAIN, "appointment_scheduling"
    elif i % 16 == 11:
        domain, scenario = "dense_mixed_stress", REFUSED_SCENARIO
    return {"id": f"invented_{i:03d}", "speaker": f"invented_speaker_{rng.randrange(speakers):02d}",
            "frame": frame, "values": in_order, "domain": domain, "scenario": scenario}


def _metadata_row(recording: Mapping[str, Any]) -> dict[str, Any]:
    values = recording["values"]
    entities = [{"id": f"E{k}", "type": RELEASED_TYPE.get(value["type"], value["type"]), "role": "",
                 "acoustic": value["said"], "canonical": value["written"]} for k, value in enumerate(values)]
    return {
        "file_name": f"data/audio/{recording['id']}.wav", "audio_id": recording["id"], "language": "en",
        "domain": recording["domain"], "scenario": recording["scenario"],
        "speaker": {"id": recording["speaker"], "accent": "invented"},
        "transcripts": {
            "template": recording["frame"].format(*(f"[E{k}]" for k in range(len(values)))),
            "acoustic": recording["frame"].format(*(value["said"] for value in values)),
            "canonical": recording["frame"].format(*(value["written"] for value in values))},
        "entities": entities}


def _writings(recording: Mapping[str, Any], system: InventedSystem, favorites: Mapping[Any, Any],
              rng: random.Random) -> Iterator[tuple[str, str, float | None]]:
    """What a system writes for each value: the text, what kind of error it is, and its factor."""
    for k, value in enumerate(recording["values"]):
        hard = favorites.get((recording["id"], k))
        chance = min(1.0, system.wrong * (4 if hard else 0.5)) if value["type"] != "reference_id" else 0.0
        if rng.random() >= chance:
            yield rng.choice(value["right"]), KEPT, 1.0
        elif rng.random() < 0.15:
            yield MISSING
        else:  # on a hard value, many systems make the same mistake
            text, name, *factor = hard if hard and rng.random() < 0.6 else rng.choice(value["wrong"])
            yield text, name, factor[0] if factor else None


def _released_row(recording: Mapping[str, Any], transcript: str,
                  writings: Sequence[tuple[str, str, float | None]]) -> dict[str, Any]:
    """One recording in the file of a system. The invented benchmark counts every wrong digit as wrong."""
    return {"audio_id": recording["id"], "model_transcript": transcript, "entity_matches": [
        {"target_index": k, "type": RELEASED_TYPE.get(value["type"], value["type"]), "canonical": value["written"],
         "present": kind == KEPT, "evidence": text, "reason": "invented decision"}
        for k, (value, (text, kind, _)) in enumerate(zip(recording["values"], writings, strict=True))]}


def _save(rows: Sequence[Mapping[str, Any]], system: InventedSystem, folder: Path) -> None:
    decisions = [match["present"] for row in rows for match in row["entity_matches"]]
    content = json.dumps({
        "schema_version": 1, "run_metadata": {"model_id": system.id, "invented": True},
        "aggregate": {"present_entity_count": sum(decisions), "entity_count": len(decisions)}, "items": rows},
        ensure_ascii=False)
    for target in {system.folder, OLDER if system.id in DOUBLES else system.folder}:
        (folder / target / f"{system.id}.json").write_text(content + "\n", encoding="utf-8")


def write(folder: Path, recordings: int = 72, speakers: int = 24, seed: int = 0,
          systems: tuple[InventedSystem, ...] = SYSTEMS) -> Planted:
    """Write the files and return the planted labels. The same seed gives the same files, byte for byte."""
    material = tomllib.loads(MATERIAL.read_text(encoding="utf-8"))
    rng = random.Random(seed)
    rows = [_recording(i, speakers, material, rng) for i in range(recordings)]
    favorites = {(row["id"], k): rng.choice(value["wrong"]) for row in rows for k, value in enumerate(row["values"])
                 if value["type"] != "reference_id" and rng.random() < 0.3}
    for name in (MAIN, PAPER, OLDER):
        (folder / name).mkdir(parents=True, exist_ok=True)
    metadata = folder / "metadata.jsonl"
    metadata.write_text("".join(json.dumps(_metadata_row(row), ensure_ascii=False) + "\n" for row in rows),
                        encoding="utf-8")

    labels: dict[str, dict[Key, tuple[str, float | None]]] = {rule: {} for rule in SIZE_RULES}
    reasons: dict[str, dict[Key, str]] = {rule: {} for rule in SIZE_RULES}
    for system in systems:
        released = []
        for row in rows:
            writings = list(_writings(row, system, favorites, rng))
            frame = _confuse(row["frame"], system.confused, material["confusions"], rng)
            transcript = " ".join(frame.format(*(text for text, _, _ in writings)).split())
            released.append(_released_row(row, transcript, writings))
            if row["domain"] == REFUSED_DOMAIN or row["scenario"] == REFUSED_SCENARIO:
                continue
            for k, (value, (_, kind, factor)) in enumerate(zip(row["values"], writings, strict=True)):
                if value["type"] == "reference_id":
                    continue
                key = (row["id"], f"E{k}", system.id)
                labels[HALF_PERCENT][key] = (KEPT if kind == "small" else kind, factor)
                labels[EVERY_DIGIT][key] = (SILENT if kind == "small" else kind, factor)
                if kind == "small":
                    reasons[HALF_PERCENT][key] = "Invented: the difference is below 0.5%, so it counts as kept."
        _save(released, system, folder)
    types = Counter(value["type"] for row in rows for value in row["values"])
    published = {"recordings": len(rows), "values": types.total(), **{name: types[name] for name in TYPES.values()}}
    listed = tuple(System(s.id, s.company, "main" if s.folder == MAIN else "extra") for s in systems)
    inputs = Inputs("invented data", metadata, tuple(folder / name for name in (MAIN, PAPER, OLDER)), listed,
                    invented=True, published=published)
    return Planted(inputs, labels, reasons)
