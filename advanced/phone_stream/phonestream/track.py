"""Log every experiment to the MLflow store that all parts of the project share. Logging again replaces our own runs."""

import json
import os
from pathlib import Path

from . import batch, gate
from .config import CONDITIONS, MLRUNS, RUNS

EXPERIMENT = "phone_stream"


def _rates(prefix: str, found: dict) -> dict[str, float]:
    m = {f"{prefix}wer": found["wer"]["value"], f"{prefix}wer_low": found["wer"]["low"], f"{prefix}wer_high": found["wer"]["high"],
         f"{prefix}wrong_amounts": found["amounts"]["wrong"], f"{prefix}amounts": found["amounts"]["all"],
         f"{prefix}recordings": found["recordings"], f"{prefix}speakers": found["speakers"]}
    for other in ("minus_clean", "minus_whole_file"):
        if other in found:
            m |= {f"{prefix}{other}_wer{end}": found[other]["wer"][part]
                  for end, part in (("", "value"), ("_low", "low"), ("_high", "high"))}
    return m


def log_all() -> None:
    os.environ.setdefault("MLFLOW_ALLOW_FILE_STORE", "true")
    import mlflow
    results = json.loads((RUNS / "results.json").read_text(encoding="utf-8"))
    mlflow.set_tracking_uri(MLRUNS.as_uri())
    mlflow.set_experiment(EXPERIMENT)
    client = mlflow.MlflowClient()
    experiment = client.get_experiment_by_name(EXPERIMENT).experiment_id
    for old in client.search_runs([experiment], max_results=1000):
        client.delete_run(old.info.run_id)

    def one(name: str, kind: str, params: dict, metrics: dict, files: list[Path]) -> None:
        with mlflow.start_run(run_name=name, tags={"part": EXPERIMENT, "kind": kind, "key": name}):
            mlflow.log_params({k: v for k, v in params.items() if v is not None})
            mlflow.log_metrics({k: float(v) for k, v in metrics.items() if v is not None})
            for file in files:
                mlflow.log_artifact(str(file))
        print("logged", name, flush=True)

    for model, by_scope in results["batch"].items():
        for condition in CONDITIONS:
            path = batch.log_path(model, condition)
            found = {scope: rows[condition] for scope, rows in by_scope.items() if condition in rows}
            if not path.exists() or not found:
                continue
            lines = [r for r in batch.read_lines(path) if r["status"] == "ok"]
            seconds = sum(r["compute_seconds"] for r in lines)
            metrics = {k: v for scope, f in found.items() for k, v in _rates(f"{scope}_", f).items()}
            metrics |= {"compute_seconds": seconds, "real_time_factor": seconds / sum(r["audio_seconds"] for r in lines)}
            params = {k: lines[0].get(k) for k in ("model", "version", "library", "device", "precision", "condition", "noise",
                                                   "snr_db", "phone")}
            one(f"batch_{model}_{condition}", "batch", {**params, "scored_on": "small-test run" if condition == "clean" else "this run"},
                metrics, [path])
    for name, found in results["stream"].items():
        lat = found["latency"]
        metrics = _rates("", found) | {f"{k}_{q}_s": lat[k][q]["value"] for k in
                                       ("first_word", "first_settled_word", "final_after_speech_end", "settled_after_word_end")
                                       for q in ("median", "p95")}
        metrics |= {"changed_share": lat["changed_all"]["value"], "corrected_share": lat["corrected_all"]["value"],
                    "changed_settled_words": lat["changed_settled"]["words"],
                    "real_time_factor": lat["real_time_factor"]["value"], "utterances": lat["utterances"],
                    "load_average_max": lat["load_average"][1]}
        if "whole_file" in found:
            metrics |= {"whole_file_wer": found["whole_file"]["wer"]["value"]}
        one(f"stream_{name}", "stream", {"model": "Systran/faster-whisper-tiny.en", "policy": "local agreement of 2",
                                         "split": "+".join(found["split"]), **found["settings"]}, metrics,
            [RUNS / "stream" / f"{name}.jsonl"])
    for path in sorted((RUNS / "gate").glob("*.json")):
        d = json.loads(path.read_text(encoding="utf-8"))
        diff = d["difference"]
        one(f"gate_{path.stem}", "gate", {"baseline": d["baseline"], "run": d["run"], "split": d["split"], "passed": d["passed"],
                                          "wer_margin_points": d["wer_margin_points"], "amounts_margin": d["amounts_margin"]},
            {"passed": d["passed"], "minus_baseline_wer": diff["wer"]["value"], "minus_baseline_wer_low": diff["wer"]["low"],
             "minus_baseline_wer_high": diff["wer"]["high"], "minus_baseline_wrong_amounts": diff["wrong_amounts"]},
            [path, gate.BASELINES / f"{d['baseline']}.json"])
    one("report", "report", {"seed": results["seed"], "draws": results["draws"]}, {},
        [RUNS / "results.json", *sorted(RUNS.glob("partial_*.json")), *sorted(RUNS.glob("*.png"))])
