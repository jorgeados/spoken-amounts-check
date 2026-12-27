"""Step 1, from the released files to the saved numbers.

The order protects the result. The reader must understand the true texts before a transcript is opened. The rules
are frozen before a transcript is scored. The checks are computed only when every disagreement with the benchmark
has a written reason.
"""

import csv
import json
import os
from collections.abc import Callable, Mapping, Sequence
from dataclasses import asdict, dataclass
from datetime import date
from pathlib import Path
from typing import Any

from . import forecast, freeze, planted
from .check_results import Resampling
from .measure import measure
from .pairs import SecondSystem
from .readings import Reading, Transcripts, align_all, label_all
from .score import KEPT, SILENT, SIZE_RULES
from .source import MOST_LEFT_OUT, Dataset, Reference, System, load, load_reference

REFERENCE, FROZEN, LABELS = "reference.json", "frozen.json", "labels.jsonl"
DISAGREEMENTS, FIRST_COUNT, RESULTS = "disagreements.csv", "first_count.json", "results.json"
COLUMNS = ("recording", "quantity", "system", "true", "written", "our_label", "benchmark", "benchmark_reason", "why")
Key = tuple[str, str, str]  # recording, quantity, system
FULL = Resampling()


class Stop(Exception):
    """A rule stopped the run. The message says what to do."""


@dataclass(frozen=True)
class Inputs:
    """The files of one run. The folder that is named earlier wins when two hold the same system."""

    name: str
    metadata: Path
    folders: tuple[Path, ...]
    systems: tuple[System, ...]
    invented: bool  # True for every data set that is not the released one, checked by its checksums
    published: Mapping[str, int]  # what the benchmark says that the file holds, by the names of Reference.in_file


def _rounded(value: Any) -> Any:
    """Ten digits are enough, and they are the same on every computer."""
    if isinstance(value, float):
        return round(value, 10)
    if isinstance(value, dict):
        return {key: _rounded(child) for key, child in value.items()}
    return [_rounded(child) for child in value] if isinstance(value, list | tuple) else value


def save_json(path: Path, content: Any) -> None:
    path.write_text(json.dumps(_rounded(content), indent=1, ensure_ascii=False) + "\n", encoding="utf-8")


def _check_reference(reference: Reference, published: Mapping[str, int], out: Path) -> None:
    """Rule E2: the reader must understand the true quantities before it may read a transcript."""
    if reference.in_file != dict(published):
        raise Stop(f"The file with the true texts holds {reference.in_file}, but the benchmark says {dict(published)}. "
                   "No transcript was opened.")
    save_json(out / REFERENCE, {"quantities": reference.quantities, "refused_recordings": reference.refused,
                                "left_out": [asdict(row) for row in reference.left_out]})
    if reference.share_left_out > MOST_LEFT_OUT:
        total = reference.quantities + len(reference.left_out)
        raise Stop(f"The reader does not understand {len(reference.left_out)} of {total} true quantities. The limit is "
                   f"{MOST_LEFT_OUT:.0%}. They are listed in {out / REFERENCE}. Repair the reader or the units, and "
                   "run step 1 again. No transcript was opened.")


def _check_planted(size_rule: str) -> dict[str, int]:
    """The scorer must pass the planted pairs before it may score anything else."""
    outcomes = planted.run(size_rule)
    result = {"pairs": len(outcomes), "right": sum(o.right for o in outcomes),
              "hidden": planted.hidden_errors(outcomes)}
    if not planted.accepted(outcomes):
        raise Stop(f"The scorer labels {result['right']} of {result['pairs']} planted pairs right, and it hides "
                   f"{result['hidden']} silent errors. The limit is {planted.MIN_RIGHT} and 0. Repair it first.")
    return result


def _key(reading: Reading) -> Key:
    return reading.recording, reading.quantity, reading.system


def _save_labels(readings: Sequence[Reading], out: Path) -> None:
    with (out / LABELS).open("w", encoding="utf-8") as file:
        for r in readings:
            row = {"recording": r.recording, "speaker": r.speaker, "quantity": r.quantity, "type": r.type,
                   "system": r.system, "label": r.label.name, "factor": r.label.factor, "reason": r.label.reason,
                   "benchmark_right": r.benchmark_right}
            file.write(json.dumps(_rounded(row), ensure_ascii=False) + "\n")


def _disagreements(data: Dataset, readings: Sequence[Reading], transcripts: Transcripts, out: Path,
                   known_reasons: Mapping[Key, str]) -> tuple[int, int]:
    """Write down every reading where the benchmark decided otherwise. Reasons that were written before stay.

    Returns the number of disagreements, and how many of them have no reason yet.
    """
    path = out / DISAGREEMENTS
    why = dict(known_reasons)
    if path.exists():
        with path.open(encoding="utf-8", newline="") as file:
            why |= {(row["recording"], row["quantity"], row["system"]): row["why"]
                    for row in csv.DictReader(file) if row["why"].strip()}
    true_forms = {(item.id, q.id): q.written for item in data.items for q in item.true_quantities}
    texts = {item.id: item.transcripts for item in data.items}
    rows = []
    for r in readings:
        if (r.label.name == KEPT) == r.benchmark_right:
            continue
        text = texts[r.recording][r.system]
        pieces = [quantity for quantity, _ in r.written(transcripts[r.recording, r.system].line)]
        rows.append({
            "recording": r.recording, "quantity": r.quantity, "system": r.system, "true": true_forms[r.key],
            "written": " | ".join(text[q.start:q.end] for q in pieces), "our_label": r.label.name,
            "benchmark": "right" if r.benchmark_right else "wrong", "benchmark_reason": r.benchmark_reason,
            "why": why.get(_key(r), "")})
    with path.open("w", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, COLUMNS)
        writer.writeheader()
        writer.writerows(rows)
    return len(rows), sum(not row["why"].strip() for row in rows)


def _count(readings: Sequence[Reading]) -> dict[str, int]:
    return {"readings": len(readings), "wrong": sum(r.label.name != KEPT for r in readings),
            "silent": sum(r.label.name == SILENT for r in readings)}


def _data_files(inputs: Inputs) -> dict[str, Path]:
    """Every file of the run by its path below the common folder, so that two copies of one file stay apart."""
    paths = [inputs.metadata, *(path for folder in inputs.folders for path in sorted(folder.glob("*.json")))]
    root = os.path.commonpath([path.parent for path in paths])
    return {path.relative_to(root).as_posix(): path for path in paths}


def _about_the_data(inputs: Inputs, reference: Reference, data: Dataset) -> dict[str, Any]:
    with_quantity = [item for item in data.items if item.true_quantities]
    return {"invented": inputs.invented, "name": inputs.name, "systems": len(data.systems),
            "recordings": len(data.items), "refused_recordings": reference.refused,
            "recordings_with_a_quantity": len(with_quantity), "speakers": len({i.speaker for i in with_quantity}),
            "quantities": reference.quantities, "left_out": len(reference.left_out), "doubles": data.doubles}


def check_files(inputs: Inputs, out: Path, say: Callable[[str], None] = print) -> tuple[Reference, Dataset]:
    """Can the program read the files? This scores nothing, and it shows no transcript.

    So it may run before the freeze, and a problem with the files can be repaired without a trace in the result.
    """
    out.mkdir(parents=True, exist_ok=True)
    reference = load_reference(inputs.metadata)
    _check_reference(reference, inputs.published, out)
    say(f"true quantities   {reference.quantities} read, {len(reference.left_out)} left out, "
        f"{reference.refused} healthcare recordings refused")
    data = load(reference, inputs.folders, inputs.systems)
    say(f"systems           {len(data.systems)} from {len({s.company for s in data.systems})} companies, "
        f"{len(data.doubles)} doubles left out. Each file holds every recording, and its own totals are confirmed")
    return reference, data


def step1(inputs: Inputs, out: Path, size_rule: str, today: date, how: Resampling = FULL,
          known_reasons: Mapping[Key, str] | None = None, say: Callable[[str], None] = print) -> Path:
    """Run step 1 as far as the rules allow, and return the file with the results.

    The same call goes on where an earlier one stopped, because every stage reads what the stage before it saved.
    """
    planted_result = _check_planted(size_rule)
    say(f"planted pairs     {planted_result['right']} of {planted_result['pairs']} right, "
        f"{planted_result['hidden']} silent errors hidden")
    reference, data = check_files(inputs, out, say)

    frozen = freeze.freeze_or_verify(out / FROZEN, freeze.rule_files(), size_rule, _data_files(inputs), today)
    say(f"freeze            {len(freeze.RULE_FILES)} rule files, {len(frozen['data'])} data files and the size rule "
        f"{size_rule}, frozen on {frozen['frozen_on']}, {len(frozen['repairs'])} repairs")

    transcripts = align_all(data)
    readings = label_all(data, transcripts, size_rule)
    _save_labels(readings, out)
    count = _count(readings)
    if not (out / FIRST_COUNT).exists():
        save_json(out / FIRST_COUNT, count)
    say(f"labels            {count['readings']} readings, {count['wrong']} wrong, {count['silent']} of them silent")

    different, open_reasons = _disagreements(data, readings, transcripts, out, known_reasons or {})
    say(f"benchmark         {different} readings where the benchmark decided otherwise, "
        f"{open_reasons} without a reason")
    if open_reasons:
        raise Stop(f"Read the {open_reasons} open rows of {out / DISAGREEMENTS} and write the reason into the column "
                   '"why". If the reader is wrong, repair it, log it with: python -m speechunits repair "why". '
                   "Then run step 1 again. No check was computed.")

    check = SecondSystem(transcripts)
    by_rule = {}
    for rule in SIZE_RULES:
        numbers = measure(data, label_all(data, transcripts, rule), check, rule, how)
        by_rule[rule] = {**numbers, "predictions": forecast.compare(numbers)}
    save_json(out / RESULTS, {
        "data": _about_the_data(inputs, reference, data), "size_rule": size_rule, "by_size_rule": by_rule,
        "planted": planted_result, "agreement": {"readings": len(readings), "different": different},
        "resampling": asdict(how),
        "freeze": {"frozen_on": frozen["frozen_on"], "rule_files": len(freeze.RULE_FILES),
                   "data_files": len(frozen["data"]), "repairs": frozen["repairs"],
                   "count_before": json.loads((out / FIRST_COUNT).read_text(encoding="utf-8")),
                   "count_after": count}})
    decision = by_rule[size_rule]["gate"]
    say(f"gate              {decision['different_quantities']} different quantities with a silent error, "
        f"the limit is {decision['limit']}. {decision['what_happens']}")
    return out / RESULTS
