"""Load the recordings and the released transcripts. Healthcare rows never leave this module."""

import json
from dataclasses import dataclass
from pathlib import Path

from speechunits.source import REFUSED_DOMAIN, REFUSED_SCENARIO, Dataset, Item, Reference, load, load_reference, load_systems

from . import settings


@dataclass(frozen=True)
class Recording:
    id: str
    file: str
    seconds: float
    domain: str
    difficulty: str
    accent: str
    speaker: str
    written: str  # the reference in its written form
    spoken: str


def refused(row: dict) -> bool:
    return row["domain"] == REFUSED_DOMAIN or row["scenario"] == REFUSED_SCENARIO


def recordings(metadata: Path = settings.METADATA) -> list[Recording]:
    rows = [json.loads(line) for line in metadata.read_text(encoding="utf-8").splitlines() if line.strip()]
    return [Recording(r["audio_id"], r["file_name"], r["duration"], r["domain"], r["difficulty"], r["speaker"]["accent"],
                      r["speaker"]["id"], r["transcripts"]["canonical"], r["transcripts"]["acoustic"])
            for r in rows if not refused(r)]


def released() -> tuple[Reference, Dataset]:
    """The true amounts and the released transcripts, each system once."""
    reference = load_reference(settings.METADATA)
    return reference, load(reference, settings.FOLDERS, load_systems())


def our_texts(system: str, ids: list[str], runs: Path = settings.RUNS) -> tuple[dict[str, str], list[str]]:
    """The transcripts of one of our runs, and the recordings that have none (they count as empty)."""
    from .transcribe import finished
    done = finished(runs / f"{system}.jsonl")
    missing = [i for i in ids if i not in done]
    return {i: done[i]["text"] if i in done else "" for i in ids}, missing


__all__ = ["Item", "Recording", "our_texts", "recordings", "refused", "released"]
