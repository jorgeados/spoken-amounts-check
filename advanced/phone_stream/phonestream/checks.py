"""Three numbers of RESULTS.md that `score` does not hold: the stream without the loop recording, the two paces on the
same calls, and phone sound with babble on the recordings that were finished. Written to partial_*.json."""

import json

from speechaudio import transcribe

from . import batch, metrics
from .config import RUNS
from .score import counts, difference, material

LOOP = "technical_it_dev_030"


def rate(found: dict) -> dict:
    return {"wer": found["wer"], "wrong": found["amounts"]["wrong"], "amounts": found["amounts"]["all"],
            "recordings": found["recordings"], "speakers": found["speakers"]}


def build() -> None:
    recordings, items = material()
    speaker = {r.id: r.speaker for r in recordings}
    virtual = transcribe.finished(RUNS / "stream/test_phone_end0.8.jsonl")
    real = transcribe.finished(RUNS / "stream/test_phone_end0.8_real_time.jsonl")
    chosen = [r for r in recordings if r.id in virtual and r.id != LOOP]
    stream, a = counts({i: row["text"] for i, row in virtual.items()}, chosen, items)
    whole, b = counts(batch.texts("tiny", "phone"), chosen, items)
    calls = {}
    for i in real:
        two = {}
        for name, rows in (("real", real), ("virtual", virtual)):
            x = metrics.latency([rows[i]], speaker)
            two[name] = {"final_after_speech_end_median": x["final_after_speech_end"]["median"]["value"],
                         "first_word_median": x["first_word"]["median"]["value"],
                         "real_time_factor": x["real_time_factor"]["value"], "load_average": rows[i]["load_average"]}
        calls[i] = two
    (RUNS / "partial_stream_checks.json").write_text(json.dumps(
        {"without_the_loop_recording": {"stream": rate(stream), "whole_file": rate(whole), "difference": difference(a, b)},
         "two_paces": calls}, indent=1) + "\n", encoding="utf-8")

    both = batch.texts("tiny", "phone_babble10")
    done, found, rows = [r for r in recordings if r.id in both], {}, {}
    for name, texts in (("clean", batch.texts("tiny", "clean", small_test=True)), ("phone", batch.texts("tiny", "phone")),
                        ("babble10", batch.texts("tiny", "babble10")), ("phone_babble10", both)):
        if all(r.id in texts for r in done):
            result, rows[name] = counts(texts, done, items)
            found[name] = rate(result)
    found["phone_babble10_minus_babble10"] = difference(rows["phone_babble10"], rows["babble10"])
    found["phone_babble10_minus_phone"] = difference(rows["phone_babble10"], rows["phone"])
    (RUNS / "partial_phone_babble10.json").write_text(json.dumps(found, indent=1) + "\n", encoding="utf-8")


if __name__ == "__main__":
    build()
