"""Transcribe the recordings on this computer. One line in the log for every call, also for a failed one.

A run that was interrupted goes on where it stopped: a recording with a finished line is not transcribed again.
Nothing is downloaded: both models are opened from local files only.
"""

import json
import os
import time
from collections.abc import Callable, Iterable
from datetime import UTC, datetime
from importlib.metadata import version
from pathlib import Path
from typing import Any

from . import settings
from .data import Recording

os.environ["HF_HUB_OFFLINE"] = "1"
os.environ["TRANSFORMERS_OFFLINE"] = "1"
Transcriber = Callable[[Any], str]


def finished(log: Path) -> dict[str, dict[str, Any]]:
    """The successful lines by recording. A line cut off by a crash is skipped, so that recording runs again."""
    done = {}
    if log.exists():
        for line in log.read_text(encoding="utf-8").splitlines():
            try:
                row = json.loads(line)
            except json.JSONDecodeError:
                continue
            if row.get("status") == "ok":
                done[row["id"]] = row
    return done


def run(recordings: Iterable[Recording], log: Path, transcribe: Transcriber, about: dict[str, Any],
        decode: Callable[[Path], Any], audio: Path = settings.AUDIO, say: Callable[[str], None] = print) -> int:
    """Transcribe what has no finished line yet. Returns the number of failed calls."""
    done = finished(log)
    todo = [r for r in recordings if r.id not in done]
    say(f"{about['model']}: {len(done)} finished before, {len(todo)} to do")
    failed = 0
    if log.exists() and log.stat().st_size and not log.read_bytes().endswith(b"\n"):
        with log.open("a", encoding="utf-8") as file:
            file.write("\n")
    for number, recording in enumerate(todo, 1):
        row: dict[str, Any] = {"id": recording.id, "status": "ok", "text": "", "compute_seconds": 0.0,
                               "audio_seconds": recording.seconds, **about, "usd": 0,
                               "at": datetime.now(UTC).isoformat(timespec="seconds")}
        start = time.perf_counter()
        try:
            sound = decode(audio / recording.file)
            start = time.perf_counter()
            row["text"] = transcribe(sound).strip()
        except Exception as error:  # every failure is logged, and the run goes on
            row |= {"status": "error", "error": f"{type(error).__name__}: {error}"[:500]}
            failed += 1
        row["compute_seconds"] = round(time.perf_counter() - start, 4)
        with log.open("a", encoding="utf-8") as file:
            file.write(json.dumps(row, ensure_ascii=False) + "\n")
            file.flush()
        if number % 20 == 0 or number == len(todo):
            say(f"{number}/{len(todo)} done, {failed} failed")
    return failed


def decode_wav(path: Path) -> Any:
    from faster_whisper.audio import decode_audio
    return decode_audio(str(path), sampling_rate=settings.RATE)


def tiny_en() -> tuple[Transcriber, dict[str, Any]]:
    from faster_whisper import WhisperModel
    from faster_whisper.utils import download_model
    folder = Path(download_model("tiny.en", local_files_only=True))
    model = WhisperModel(str(folder), device="cpu", compute_type="float32", cpu_threads=8)

    def transcribe(sound: Any) -> str:
        parts, _ = model.transcribe(sound, language="en", beam_size=1, best_of=1, temperature=settings.TEMPERATURES,
                                    condition_on_previous_text=False, vad_filter=False)
        return " ".join(part.text.strip() for part in parts)

    return transcribe, {"model": "Systran/faster-whisper-tiny.en", "version": folder.name,
                        "library": f"faster-whisper {version('faster-whisper')}, ctranslate2 {version('ctranslate2')}",
                        "device": "cpu", "precision": "float32"}


def large_v3_turbo(device: str = "mps") -> tuple[Transcriber, dict[str, Any]]:
    import torch
    from transformers import WhisperForConditionalGeneration, WhisperProcessor
    dtype = torch.float16 if device == "mps" else torch.float32
    processor = WhisperProcessor.from_pretrained(settings.TURBO, local_files_only=True)
    model = WhisperForConditionalGeneration.from_pretrained(settings.TURBO, local_files_only=True, dtype=dtype)
    model.to(device).eval()

    def transcribe(sound: Any) -> str:
        torch.manual_seed(settings.SEED)
        long = len(sound) > 30 * settings.RATE
        inputs = processor(sound, sampling_rate=settings.RATE, return_tensors="pt", return_attention_mask=True,
                           truncation=not long, padding="longest" if long else "max_length")
        with torch.inference_mode():
            tokens = model.generate(
                inputs.input_features.to(device, dtype), attention_mask=inputs.attention_mask.to(device),
                language="en", task="transcribe", num_beams=1, return_timestamps=True,
                temperature=settings.TEMPERATURES, compression_ratio_threshold=2.4, logprob_threshold=-1.0,
                no_speech_threshold=0.6, condition_on_prev_tokens=False)
        return processor.batch_decode(tokens, skip_special_tokens=True)[0]

    revision = json.loads((settings.TURBO / "MANIFEST.json").read_text(encoding="utf-8"))["revision"]
    return transcribe, {"model": "openai/whisper-large-v3-turbo", "version": revision,
                        "library": f"transformers {version('transformers')}, torch {version('torch')}",
                        "device": device, "precision": str(dtype).removeprefix("torch.")}


MODELS = {"ours_whisper_tiny_en": tiny_en, "ours_whisper_large_v3_turbo": large_v3_turbo}


def run_model(system: str, recordings: list[Recording], runs: Path = settings.RUNS) -> int:
    runs.mkdir(parents=True, exist_ok=True)
    start = time.perf_counter()
    transcribe, about = MODELS[system]()
    load_seconds = round(time.perf_counter() - start, 2)
    with (runs / "model_loads.jsonl").open("a", encoding="utf-8") as file:
        file.write(json.dumps({**about, "load_seconds": load_seconds,
                               "at": datetime.now(UTC).isoformat(timespec="seconds")}) + "\n")
    return run(recordings, runs / f"{system}.jsonl", transcribe, about, decode_wav,
               say=lambda text: print(text, flush=True))
