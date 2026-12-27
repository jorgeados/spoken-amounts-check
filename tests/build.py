"""Write small invented data sets by hand, in the layout of the released files."""

import json
from pathlib import Path
from typing import Any

from speechunits.check_results import Resampling
from speechunits.source import Dataset, Reference, System, load, load_reference

Value = tuple[str, str, str]  # type in the released file, spoken form, written form
QUICK = Resampling(draws=300, seed=0)


def metadata_row(name: str, speaker: str, said: str, values: list[Value], domain: str = "finance_billing",
                 scenario: str = "budget_update") -> dict[str, Any]:
    return {
        "file_name": f"data/audio/{name}.wav", "audio_id": name, "domain": domain, "scenario": scenario,
        "speaker": {"id": speaker, "accent": "invented"},
        "transcripts": {"template": "", "acoustic": said, "canonical": ""},
        "entities": [{"id": f"{name}-{k}", "type": kind, "role": "", "acoustic": spoken, "canonical": written}
                     for k, (kind, spoken, written) in enumerate(values)]}


def released_file(rows: list[dict[str, Any]], transcripts: dict[str, str],
                  right: dict[str, list[bool]]) -> dict[str, Any]:
    items = [{"audio_id": row["audio_id"], "model_transcript": transcripts[row["audio_id"]],
              "entity_matches": [{"target_index": k, "canonical": entity["canonical"], "type": entity["type"],
                                  "present": right[row["audio_id"]][k], "evidence": "", "reason": "invented"}
                                 for k, entity in enumerate(row["entities"])]} for row in rows]
    marks = [match["present"] for item in items for match in item["entity_matches"]]
    return {"schema_version": 1, "run_metadata": {}, "items": items,
            "aggregate": {"present_entity_count": sum(marks), "entity_count": len(marks)}}


def write_metadata(folder: Path, rows: list[dict[str, Any]]) -> Path:
    path = folder / "metadata.jsonl"
    path.write_text("".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8")
    return path


def dataset(folder: Path, rows: list[dict[str, Any]], systems: dict[str, tuple[str, dict[str, str]]]) -> Dataset:
    """Systems by name: their company, and their transcript for each recording. All decisions are "right"."""
    (folder / "predictions").mkdir()
    for name, (_, transcripts) in systems.items():
        right = {row["audio_id"]: [True] * len(row["entities"]) for row in rows}
        content = json.dumps(released_file(rows, transcripts, right))
        (folder / "predictions" / f"{name}.json").write_text(content, encoding="utf-8")
    reference: Reference = load_reference(write_metadata(folder, rows))
    return load(reference, [folder / "predictions"],
                [System(name, company, "main") for name, (company, _) in systems.items()])
