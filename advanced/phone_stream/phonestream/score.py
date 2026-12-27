"""Word error rate and wrong amounts of every run, and paired differences. The scoring itself is the one of the small test."""

import json
from datetime import UTC, datetime
from functools import cache

from speechaudio import amounts, data, settings, transcribe
from speechaudio.score import score_system
from speechunits.intervals import ratio, resample

from . import batch, metrics
from .config import CONDITIONS, MODELS, RUNS, split

Counts = dict[str, dict]


@cache
def material() -> tuple[list, dict]:
    _, released = data.released()
    return data.recordings(), {item.id: item for item in released.items}


def counts(texts: dict[str, str], chosen: list, items: dict) -> tuple[dict, Counts]:
    """The rates of one run, and the counts of each recording."""
    result, readings, words = score_system(texts, chosen, items)
    rows = {r.id: {"speaker": r.speaker, "errors": sum(words[r.id][:3]), "words": words[r.id][3], "wrong": 0, "amounts": 0}
            for r in chosen}
    for reading in readings:
        rows[reading.recording]["amounts"] += 1
        rows[reading.recording]["wrong"] += reading.label.name != amounts.RIGHT
    small = {"wer": result["wer"], "amounts": result["amounts"], "recordings": len(chosen),
             "speakers": len({r.speaker for r in chosen})}
    return small, rows


def difference(new: Counts, old: Counts) -> dict:
    """New minus old on the same recordings, with intervals that draw the speakers once for both."""
    groups: dict[str, list[int]] = {}
    for i, n in new.items():
        o = old[i]
        row = groups.setdefault(n["speaker"], [0] * 8)
        for place, value in enumerate((n["errors"], n["words"], o["errors"], o["words"],
                                       n["wrong"], n["amounts"], o["wrong"], o["amounts"])):
            row[place] += value

    def minus(a: int, b: int):
        first, second = ratio(a, a + 1), ratio(b, b + 1)
        return lambda t: None if first(t) is None or second(t) is None else first(t) - second(t)

    found = resample(groups, {"wer": minus(0, 2), "amounts": minus(4, 6)}, settings.DRAWS, settings.SEED)
    total = [sum(column) for column in zip(*groups.values(), strict=True)]
    return {**{name: {"low": f.low, "value": f.value, "high": f.high} for name, f in found.items()},
            "wrong_amounts": total[4] - total[6]}


def build() -> dict:
    recordings, items = material()
    speaker = {r.id: r.speaker for r in recordings}
    scopes = {"test": [r for r in recordings if split(r.speaker) == "test"], "all": recordings,
              "dev": [r for r in recordings if split(r.speaker) == "dev"]}
    results: dict = {"scored_at": datetime.now(UTC).isoformat(timespec="seconds"), "draws": settings.DRAWS,
                     "seed": settings.SEED, "batch": {}, "repeat": {}, "stream": {}}
    rows: dict[tuple, Counts] = {}
    for model in MODELS:
        for condition in CONDITIONS:
            # "clean" is the run of the small test; our own repeat of it is only compared with it
            texts = batch.texts(model, condition, small_test=condition == "clean")
            for scope in ("test", "all"):
                chosen = scopes[scope]
                if not all(r.id in texts for r in chosen):
                    continue
                found, rows[model, condition, scope] = counts(texts, chosen, items)
                if condition != "clean":
                    found["minus_clean"] = difference(rows[model, condition, scope], rows[model, "clean", scope])
                results["batch"].setdefault(model, {}).setdefault(scope, {})[condition] = found
        repeat, old = batch.texts(model, "clean"), batch.texts(model, "clean", small_test=True)
        if repeat:
            results["repeat"][model] = {"recordings": len(repeat), "same_text": sum(old[i] == t for i, t in repeat.items())}
    for log in sorted((RUNS / "stream").glob("*.jsonl")):
        lines = transcribe.finished(log)
        chosen = [r for r in recordings if r.id in lines]
        if not chosen:
            continue
        first = next(iter(lines.values()))
        found, own = counts({i: line["text"] for i, line in lines.items()}, chosen, items)
        found |= {"settings": {k: first.get(k, 0) for k in ("condition", "pace", "step", "end_silence", "early", "prompt",
                                                              "context", "fallback", "encoding")},
                  "split": sorted({split(r.speaker) for r in chosen}), "latency": metrics.latency(list(lines.values()), speaker)}
        whole = batch.texts("tiny", first["condition"])
        if all(r.id in whole for r in chosen):
            found["whole_file"], other = counts(whole, chosen, items)
            found["minus_whole_file"] = difference(own, other)
        results["stream"][log.stem] = found
    (RUNS / "results.json").write_text(json.dumps(results, indent=1) + "\n", encoding="utf-8")
    show(results)
    return results


def show(results: dict) -> None:
    def rate(x: dict) -> str:
        return f"{x['value']:7.2%} ({x['low']:.1%} to {x['high']:.1%})"

    for model, by_scope in results["batch"].items():
        for scope, by_condition in by_scope.items():
            for condition, f in by_condition.items():
                more = f" | minus clean {rate(f['minus_clean']['wer'])}" if "minus_clean" in f else ""
                print(f"{model:5} {scope:4} {condition:15} WER {rate(f['wer'])} wrong {f['amounts']['wrong']}/{f['amounts']['all']}{more}")
    print("repeat", results["repeat"])
    for name, f in results["stream"].items():
        lat = f["latency"]
        print(f"{name}: n={f['recordings']} WER {rate(f['wer'])} wrong {f['amounts']['wrong']}/{f['amounts']['all']} | whole file "
              + (f"{rate(f['whole_file']['wer'])} wrong {f['whole_file']['amounts']['wrong']}, minus {rate(f['minus_whole_file']['wer'])}"
                 if "whole_file" in f else "missing"))
        print("   " + ", ".join(f"{k} {lat[k]['median']['value']:.2f}/{lat[k]['p95']['value']:.2f}s" for k in
                                ("first_word", "first_settled_word", "final_after_speech_end", "settled_after_word_end")),
              f"| RTF {lat['real_time_factor']['value']:.3f} | changed all {lat['changed_all']['value']:.1%}"
              f" corrected {lat['corrected_all']['value']:.1%} settled {lat['changed_settled']['words']} | load {lat['load_average']}")
