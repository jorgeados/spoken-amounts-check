"""Does the language model repair what was heard, or only how it is written? python -m detectcorrect.format_check

The word error rate against the written form also falls when "colon slash slash" becomes "://". So here each recording
is scored against the written and the spoken form of the true text, and the lower rate counts, as in the small test.
"""

import os
from difflib import SequenceMatcher
from typing import Any

import numpy as np
from speechaudio import wer

from . import common, experiments


def lower_of_both(recording: Any, text: str) -> tuple[int, int]:
    counts = (wer.count(recording.written, text), wer.count(recording.spoken, text))
    best = min(counts, key=lambda c: sum(c[:3]) / c[3])
    return sum(best[:3]), best[3]


def check() -> dict[str, Any]:
    result = {}
    rows = common.recordings("test")
    speakers = [r.speaker for r in rows]
    for model in experiments.MODELS:
        top, new = (experiments.texts_of(f"{model}_{n}") for n in ("beams", "corrected"))
        a, b = (np.array([lower_of_both(r, t[r.id]) for r in rows]) for t in (top, new))
        change = lambda i, a=a, b=b: float(b[i, 0].sum() / b[i, 1].sum() - a[i, 0].sum() / a[i, 1].sum())
        written = np.array([sum(wer.count(r.written, top[r.id])[:3]) - sum(wer.count(r.written, new[r.id])[:3]) for r in rows])
        changed = [r for r in rows if top[r.id] != new[r.id]]
        result[model] = {
            "top": common.bootstrap(speakers, common.rate(a[:, 0], a[:, 1])),
            "llm": common.bootstrap(speakers, common.rate(b[:, 0], b[:, 1])), "change": common.bootstrap(speakers, change),
            "recordings_changed": len(changed), "recordings_better_written": int((written > 0).sum()),
            "recordings_worse_written": int((written < 0).sum()),
            "share_of_words_kept": float(np.mean([SequenceMatcher(None, top[r.id].split(), new[r.id].split(), False).ratio()
                                                  for r in rows]))}
    return result


if __name__ == "__main__":
    found = check()
    path = common.save("result_format_check.json", found)
    os.environ.setdefault("MLFLOW_ALLOW_FILE_STORE", "true")
    import mlflow
    mlflow.set_tracking_uri(common.TRACKING.as_uri())
    mlflow.set_experiment("speech-detect-correct")
    with mlflow.start_run(run_name="correction-format-check"):
        mlflow.log_params({"seed": common.SEED, "draws": common.DRAWS, "language_model": experiments.LLM})
        mlflow.log_metrics(experiments.flat(found))
        mlflow.log_artifact(str(path))
    for name, d in found.items():
        print(name, d)
