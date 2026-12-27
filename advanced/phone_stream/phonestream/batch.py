"""Whole-file transcription in each condition, one log line for each recording. A stopped run goes on."""

import json
import os

from speechaudio import data, settings, transcribe

from . import audio
from .config import CONDITIONS, MODELS, RUNS, split


def log_path(model: str, condition: str):
    return RUNS / "batch" / f"{model}__{condition}.jsonl"


def run(model: str, conditions: list[str], which: str) -> None:
    everyone = data.recordings()
    chosen = [r for r in everyone if which == "all" or split(r.speaker) == which]
    call, about = transcribe.MODELS[MODELS[model]]()
    for condition in conditions:
        log = log_path(model, condition)
        log.parent.mkdir(parents=True, exist_ok=True)
        by_name = {r.file: r for r in everyone}

        def decode(path, condition=condition):
            return audio.make(by_name[str(path.relative_to(settings.AUDIO))], condition, everyone, settings.AUDIO)

        facts = {**about, "condition": condition, "noise": CONDITIONS[condition][0], "snr_db": CONDITIONS[condition][1],
                 "phone": CONDITIONS[condition][2], "load_average": round(os.getloadavg()[0], 1)}
        transcribe.run(chosen, log, call, facts, decode, say=lambda t: print(condition, t, flush=True))


def texts(model: str, condition: str, small_test: bool = False) -> dict[str, str]:
    path = settings.RUNS / f"{MODELS[model]}.jsonl" if small_test else log_path(model, condition)
    return {i: row["text"] for i, row in transcribe.finished(path).items()}


def read_lines(path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
