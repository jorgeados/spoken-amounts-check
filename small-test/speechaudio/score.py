"""Score every system, released or ours, in the same way, and save all numbers in one file."""

import csv
import json
from collections import defaultdict
from collections.abc import Callable, Sequence
from dataclasses import asdict
from datetime import UTC, datetime
from typing import Any

from speechunits.intervals import ratio, resample, share_interval
from speechunits.score import distance

from . import amounts, data, settings, wer

SMALL_GROUP = 5  # speakers
MIN_RIGHT = 0.5  # rule E3 of SCORING.md: a system below this share is shown, but it is in no pooled number


def _interval(rows: dict[str, list[int]], share: bool) -> dict[str, Any]:
    """The rate `column 0 / column 1` with its interval. Each row holds the counts of one speaker."""
    found = resample(rows, {"rate": ratio(0, 1)}, settings.DRAWS, settings.SEED)["rate"]
    return asdict(share_interval(found) if share else found)


def _by(recordings: Sequence[data.Recording], group: Callable[[data.Recording], str],
        counts: dict[str, tuple[int, int]]) -> dict[str, list[int]]:
    rows: dict[str, list[int]] = defaultdict(lambda: [0, 0])
    for r in recordings:
        rows[group(r)][0] += counts[r.id][0]
        rows[group(r)][1] += counts[r.id][1]
    return dict(rows)


def score_system(texts: dict[str, str], recordings: Sequence[data.Recording], items: dict[str, data.Item],
                 ) -> tuple[dict[str, Any], list[amounts.Reading], dict[str, wer.Counts]]:
    words = {r.id: wer.count(r.written, texts[r.id]) for r in recordings}
    spoken = {r.id: wer.count(r.spoken, texts[r.id]) for r in recordings}
    readings = [reading for r in recordings
                for reading in amounts.read_transcript(items[r.id], texts[r.id], settings.SIZE_RULE, settings.STRICT_RULE)]
    errors = {i: (sum(c[:3]), c[3]) for i, c in words.items()}
    kinder = [min(words[r.id], spoken[r.id], key=lambda c: sum(c[:3]) / c[3]) for r in recordings]
    wrong: dict[str, tuple[int, int]] = {r.id: (0, 0) for r in recordings}
    for reading in readings:
        bad, total = wrong[reading.recording]
        wrong[reading.recording] = bad + (reading.label.name != amounts.RIGHT), total + 1
    result: dict[str, Any] = {
        "wer": {"substitutions": sum(c[0] for c in words.values()), "deletions": sum(c[1] for c in words.values()),
                "insertions": sum(c[2] for c in words.values()), "words": sum(c[3] for c in words.values()),
                **_interval(_by(recordings, lambda r: r.speaker, errors), share=False)},
        "wer_spoken": sum(sum(c[:3]) for c in spoken.values()) / sum(c[3] for c in spoken.values()),
        "wer_lower_of_both": sum(sum(c[:3]) for c in kinder) / sum(c[3] for c in kinder),
        "amounts": {"all": len(readings), "silent": sum(r.label.name == amounts.SILENT for r in readings),
                    "visible": sum(r.label.name == amounts.VISIBLE for r in readings),
                    "wrong_every_digit": sum(r.strict.name != amounts.RIGHT for r in readings),
                    "silent_every_digit": sum(r.strict.name == amounts.SILENT for r in readings),
                    **_interval(_by(recordings, lambda r: r.speaker, wrong), share=True)}}
    result["amounts"]["wrong"] = result["amounts"]["silent"] + result["amounts"]["visible"]
    result["by_type"] = {t: {"all": sum(r.type == t for r in readings),
                             "wrong": sum(r.type == t and r.label.name != amounts.RIGHT for r in readings)}
                         for t in ("money", "percentage", "measurement")}
    result["groups"] = {}
    for field in ("domain", "difficulty", "accent"):
        by_words = _by(recordings, lambda r, f=field: getattr(r, f), errors)
        by_amounts = _by(recordings, lambda r, f=field: getattr(r, f), wrong)
        rows = {}
        for name in sorted(by_words):
            members = [r for r in recordings if getattr(r, field) == name]
            speakers = len({r.speaker for r in members})
            rows[name] = {"recordings": len(members), "speakers": speakers, "small": speakers < SMALL_GROUP,
                          "word_errors": by_words[name][0], "words": by_words[name][1],
                          "wer": by_words[name][0] / by_words[name][1],
                          "amounts": by_amounts[name][1], "amounts_wrong": by_amounts[name][0]}
        result["groups"][field] = rows
    return result, readings, words


def rank(values: dict[str, float]) -> dict[str, int]:
    """Equal values share the best rank."""
    return {name: 1 + sum(other < value for other in values.values()) for name, value in values.items()}


def choose_examples(readings: dict[str, list[amounts.Reading]], texts: dict[str, dict[str, str]],
                    limit: int = 5) -> list[dict[str, Any]]:
    """Rule 6: silent errors with the largest factor first, then visible errors, each recording once."""
    wrong = [(system, r) for system, rows in readings.items() for r in rows if r.label.name != amounts.RIGHT]
    wrong.sort(key=lambda pair: (pair[1].label.name != amounts.SILENT,
                                 -distance(pair[1].label.factor or 0.0) if pair[1].label.name == amounts.SILENT else 0.0,
                                 pair[1].recording, pair[1].quantity, pair[0]))
    chosen: list[dict[str, Any]] = []
    for system, r in wrong:
        if len(chosen) < limit and r.recording not in {row["recording"] for row in chosen}:
            chosen.append({"recording": r.recording, "system": system, "type": r.type, "true": r.true, "said": r.said,
                           "written": r.written, "label": r.label.name, "factor": r.label.factor,
                           "reason": r.label.reason})
    return chosen


def _run_facts(system: str, ids: set[str]) -> dict[str, Any]:
    """What the log says about one of our runs."""
    from .transcribe import finished
    path = settings.RUNS / f"{system}.jsonl"
    done = [row for i, row in finished(path).items() if i in ids]
    calls = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    seconds, audio = sum(r["compute_seconds"] for r in done), sum(r["audio_seconds"] for r in done)
    same = {key: sorted({str(row[key]) for row in done}) for key in ("model", "version", "library", "device", "precision")}
    return {**{key: " / ".join(values) for key, values in same.items()}, "finished": len(done), "calls": len(calls),
            "failed_calls": sum(row["status"] != "ok" for row in calls), "compute_seconds": seconds,
            "audio_seconds": audio, "times_faster_than_the_audio": audio / seconds, "usd": sum(r["usd"] for r in done)}


def pool(readings: dict[str, list[amounts.Reading]], benchmark: dict[tuple[str, str, str], bool]) -> dict[str, Any]:
    """The released systems together, without those that get fewer than half of the amounts right (rule E3).

    `confirmed` counts the silent errors that the benchmark, which decided on its own, calls wrong too.
    """
    left_out = [s for s, rows in readings.items()
                if sum(r.label.name == amounts.RIGHT for r in rows) < MIN_RIGHT * len(rows)]
    pooled = [(s, r) for s, rows in readings.items() if s not in left_out for r in rows]
    silent = [(s, r) for s, r in pooled if r.label.name == amounts.SILENT]
    confirmed = [(s, r) for s, r in silent if not benchmark[s, r.recording, r.quantity]]
    return {"systems": len(readings) - len(left_out), "systems_left_out": left_out, "readings": len(pooled),
            "wrong": sum(r.label.name != amounts.RIGHT for _, r in pooled), "silent": len(silent),
            "silent_confirmed": len(confirmed),
            "different_amounts_silent": len({(r.recording, r.quantity) for _, r in silent}),
            "different_amounts_silent_confirmed": len({(r.recording, r.quantity) for _, r in confirmed}),
            "wrong_every_digit": sum(r.strict.name != amounts.RIGHT for _, r in pooled),
            "silent_every_digit": sum(r.strict.name == amounts.SILENT for _, r in pooled),
            "wrong_by_the_benchmark": sum(not benchmark[s, r.recording, r.quantity] for s, r in pooled)}


def published_rates() -> dict[str, float]:
    """The word error rates that the benchmark publishes, for all 300 recordings and with its own method."""
    with (settings.DATA / "voice-code-bench/baselines/results.csv").open(encoding="utf-8", newline="") as file:
        return {row["Model"]: float(row["WER"]) for row in csv.DictReader(file)}


def build() -> None:
    recordings = data.recordings()
    ids = [r.id for r in recordings]
    reference, released = data.released()
    items = {item.id: item for item in released.items}
    if set(ids) != set(items):
        raise SystemExit("the two loaders do not agree about the recordings")
    texts = {s.id: {i: items[i].transcripts[s.id] for i in ids} for s in released.systems}
    missing = {}
    for system in settings.OURS:
        texts[system], missing[system] = data.our_texts(system, ids)

    systems, readings, per_recording = {}, {}, {}
    for system, own in texts.items():
        systems[system], readings[system], per_recording[system] = score_system(own, recordings, items)
        systems[system]["ours"] = system in settings.OURS
        print(system, "scored", flush=True)
    for system in released.systems:
        systems[system.id] |= {"company": system.company, "group": system.group}
    for system in settings.OURS:
        systems[system] |= {"company": "OpenAI", "group": "ours", "run": _run_facts(system, set(ids)),
                            "without_transcript": missing[system]}
    by_words = rank({s: row["wer"]["value"] for s, row in systems.items()})
    by_amounts = rank({s: row["amounts"]["value"] for s, row in systems.items()})
    by_lower = rank({s: row["wer_lower_of_both"] for s, row in systems.items()})
    for system, row in systems.items():
        row["rank_by_wer"], row["rank_by_amounts"] = by_words[system], by_amounts[system]
        row["rank_by_wer_lower_of_both"] = by_lower[system]

    benchmark = {(s.id, item.id, q.id): item.decisions[s.id][q.index].right
                 for s in released.systems for item in released.items for q in item.true_quantities}
    different = [
        {"system": s.id, "recording": r.recording, "quantity": r.quantity, "true": r.true, "ours": r.label.name,
         "reason": r.label.reason, "every_digit": r.strict.name, "written": r.written}
        for s in released.systems for r in readings[s.id]
        if (r.label.name == amounts.RIGHT) != benchmark[s.id, r.recording, r.quantity]]
    for s in released.systems:
        systems[s.id]["amounts"]["wrong_by_the_benchmark"] = sum(
            not benchmark[s.id, r.recording, r.quantity] for r in readings[s.id])

    settings.RUNS.mkdir(parents=True, exist_ok=True)
    with (settings.RUNS / "labels.jsonl").open("w", encoding="utf-8") as file:
        for system, rows in readings.items():
            for r in rows:
                file.write(json.dumps({"system": system, "recording": r.recording, "quantity": r.quantity,
                                       "type": r.type, "true": r.true, "label": r.label.name, "factor": r.label.factor,
                                       "reason": r.label.reason, "every_digit": r.strict.name,
                                       "written": r.written}, ensure_ascii=False) + "\n")
    with (settings.RUNS / "word_errors.jsonl").open("w", encoding="utf-8") as file:
        for system, counts in per_recording.items():
            for i, (s, d, n, words) in counts.items():
                file.write(json.dumps({"system": system, "recording": i, "substitutions": s, "deletions": d,
                                       "insertions": n, "words": words}) + "\n")
    (settings.RUNS / "disagreements.json").write_text(json.dumps(different, indent=1, ensure_ascii=False) + "\n",
                                                      encoding="utf-8")
    results = {
        "scored_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "normalizer": "EnglishTextNormalizer (transformers.models.whisper.english_normalizer) with normalizer.json of "
                      "openai/whisper-large-v3-turbo",
        "size_rule": settings.SIZE_RULE, "draws": settings.DRAWS, "seed": settings.SEED,
        "data": {"recordings_in_the_test": reference.in_file["recordings"], "refused": reference.refused,
                 "recordings": len(recordings), "speakers": len({r.speaker for r in recordings}),
                 "audio_seconds": sum(r.seconds for r in recordings), "amounts": reference.quantities,
                 "amounts_left_out": len(reference.left_out), "released_systems": len(released.systems),
                 "systems": len(systems)},
        "released_pooled": pool({s.id: readings[s.id] for s in released.systems}, benchmark),
        "benchmark_agreement": {
            "readings": len(benchmark), "different": len(different),
            "only_below_half_a_percent": sum(d["ours"] == amounts.RIGHT and d["every_digit"] != amounts.RIGHT
                                             for d in different),
            "ours_wrong_benchmark_right": sum(d["ours"] != amounts.RIGHT for d in different)},
        "published_wer_on_300_recordings": published_rates(),
        "systems": systems,
        "examples": choose_examples({s: readings[s] for s in settings.OURS}, texts)}
    (settings.RUNS / "results.json").write_text(json.dumps(results, indent=1, ensure_ascii=False) + "\n",
                                                encoding="utf-8")
    print("saved results.json")
