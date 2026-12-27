"""Decode the recordings: word confidence, the five best hypotheses, and decoding with a prompt.

tiny.en runs with faster-whisper on the CPU, large-v3-turbo with transformers on the Apple GPU. Local files only.
"""

import json
from functools import cache
from pathlib import Path
from typing import Any

import numpy as np
from speechaudio import settings
from speechaudio.data import Recording
from speechaudio.transcribe import decode_wav

from .windows import cuts

BEAMS = 5


def sound_of(recording: Recording) -> np.ndarray:
    return decode_wav(settings.AUDIO / recording.file)


# ---- tiny.en -------------------------------------------------------------------------------------------------------

@cache
def tiny() -> Any:
    from faster_whisper import WhisperModel
    from faster_whisper.utils import download_model
    return WhisperModel(download_model("tiny.en", local_files_only=True), device="cpu", compute_type="float32",
                        cpu_threads=6)


def tiny_words(recording: Recording) -> dict[str, Any]:
    """The settings of the small test, with the probability of each word beside it."""
    parts, _ = tiny().transcribe(sound_of(recording), language="en", beam_size=1, best_of=1,
                                 temperature=settings.TEMPERATURES, condition_on_previous_text=False,
                                 vad_filter=False, word_timestamps=True)
    words = [(w.word, round(float(w.probability), 6)) for part in parts for w in part.words]
    return {"text": "".join(w for w, _ in words).strip(), "words": words}


def tiny_windows(recording: Recording, beams: int, prompt: str | None = None) -> dict[str, Any]:
    from faster_whisper.audio import pad_or_trim
    from faster_whisper.tokenizer import Tokenizer
    from faster_whisper.transcribe import get_suppressed_tokens
    model = tiny()
    tokenizer = Tokenizer(model.hf_tokenizer, False, task="transcribe", language="en")
    sound = sound_of(recording)
    windows = []
    for start, end in cuts(sound):
        features = pad_or_trim(model.feature_extractor(sound[start:end], padding=160 * 100)[..., :3000])
        tokens = model.get_prompt(tokenizer, [], without_timestamps=True, hotwords=prompt)
        found = model.model.generate(model.encode(features), [tokens], beam_size=beams, num_hypotheses=beams,
                                     return_scores=True, length_penalty=1, max_length=448,
                                     suppress_tokens=get_suppressed_tokens(tokenizer, [-1]))[0]
        windows.append({"start": start / settings.RATE, "end": end / settings.RATE,
                        "nbest": [{"text": tokenizer.decode(ids).strip(), "score": round(score, 6)}
                                  for ids, score in zip(found.sequences_ids, found.scores, strict=True)]})
    return joined(windows)


# ---- large-v3-turbo ------------------------------------------------------------------------------------------------

@cache
def turbo() -> tuple[Any, Any]:
    import torch
    from transformers import WhisperForConditionalGeneration, WhisperProcessor
    processor = WhisperProcessor.from_pretrained(settings.TURBO, local_files_only=True)
    model = WhisperForConditionalGeneration.from_pretrained(settings.TURBO, local_files_only=True, dtype=torch.float16)
    return processor, model.to("mps").eval()


def words_of_tokens(pieces: list[str], probabilities: list[float]) -> list[tuple[str, float]]:
    """Join tokens to words at the spaces. A word gets the lowest probability of its tokens."""
    words: list[list[Any]] = []
    for piece, p in zip(pieces, probabilities, strict=True):
        if not words or piece[:1].isspace():
            words.append([piece, p])
        else:
            words[-1] = [words[-1][0] + piece, min(words[-1][1], p)]
    return [(w, round(p, 6)) for w, p in words if w.strip()]


def turbo_windows(recording: Recording, beams: int, prompt: str | None = None) -> dict[str, Any]:
    """Greedy (beams = 1) also returns the probability of each word, from the scores of `generate`."""
    import torch
    processor, model = turbo()
    sound = sound_of(recording)
    places = cuts(sound)
    inputs = processor([sound[a:b] for a, b in places], sampling_rate=settings.RATE, return_tensors="pt",
                       return_attention_mask=True)
    features, mask = inputs.input_features.to("mps", torch.float16), inputs.attention_mask.to("mps")
    with torch.inference_mode():
        rows = _greedy(processor, model, features, mask, prompt) if beams == 1 else \
            _beams(processor, model, features, mask, prompt, beams)
    return joined([{"start": a / settings.RATE, "end": b / settings.RATE, "nbest": found}
                   for (a, b), found in zip(places, rows, strict=True)])


def _greedy(processor: Any, model: Any, features: Any, mask: Any, prompt: str | None) -> list[list[dict[str, Any]]]:
    tokenizer = processor.tokenizer
    more = {"prompt_ids": processor.get_prompt_ids(prompt, return_tensors="pt").to("mps")} if prompt else {}
    out = model.generate(features, attention_mask=mask, language="en", task="transcribe", num_beams=1, do_sample=False,
                         return_timestamps=False, return_dict_in_generate=True, output_scores=True, **more)
    result = []
    for i in range(len(features)):
        ids = out.sequences[i].tolist()
        ids = ids[len(ids) - len(out.scores):]
        kept = [(n, t) for n, t in enumerate(ids) if t < tokenizer.eos_token_id]  # the special tokens come behind
        p = [float(out.scores[n][i].float().log_softmax(-1)[t].exp()) for n, t in kept]
        result.append([{"text": tokenizer.decode([t for _, t in kept]).strip(),
                        "score": float(np.mean(np.log(np.maximum(p, 1e-9)))) if p else 0.0,
                        "words": words_of_tokens(token_texts(tokenizer, [t for _, t in kept]), p)}])
    return result


def _beams(processor: Any, model: Any, features: Any, mask: Any, prompt: str | None,
           beams: int) -> list[list[dict[str, Any]]]:
    """Whisper's own `generate` repeats the input for each wanted hypothesis, and so returns the best one five times.
    The general beam search of `transformers` below it returns five different ones."""
    import torch
    from transformers import GenerationMixin
    tokenizer = processor.tokenizer
    start = tokenizer.convert_tokens_to_ids(["<|startoftranscript|>", "<|en|>", "<|transcribe|>", "<|notimestamps|>"])
    if prompt:
        start = processor.get_prompt_ids(prompt).tolist() + start
    out = GenerationMixin.generate(
        model, input_features=features, attention_mask=mask,
        decoder_input_ids=torch.tensor([start] * len(features), device="mps"), num_beams=beams,
        num_return_sequences=beams, do_sample=False, max_new_tokens=220, return_dict_in_generate=True,
        output_scores=True)  # without output_scores the scores of the hypotheses are missing
    result = []
    for i in range(len(features)):
        rows = []
        for k in range(i * beams, (i + 1) * beams):
            ids = [t for t in out.sequences[k].tolist()[len(start):] if t < tokenizer.eos_token_id]
            rows.append({"text": tokenizer.decode(ids).strip(), "score": round(float(out.sequences_scores[k]), 6)})
        result.append(rows)
    return result


def token_texts(tokenizer: Any, ids: list[int]) -> list[str]:
    """The text that each token adds. A character that is split over tokens belongs to the last of them."""
    result, before = [], ""
    for n in range(1, len(ids) + 1):
        now = tokenizer.decode(ids[max(0, n - 12):n], clean_up_tokenization_spaces=False)
        old = tokenizer.decode(ids[max(0, n - 12):n - 1], clean_up_tokenization_spaces=False) if n > 1 else ""
        result.append("" if now.endswith("\ufffd") else now[len(old.rstrip("\ufffd")):])
        before += result[-1]
    return result


def joined(windows: list[dict[str, Any]]) -> dict[str, Any]:
    row: dict[str, Any] = {"text": " ".join(w["nbest"][0]["text"] for w in windows).strip(), "windows": windows}
    if "words" in windows[0]["nbest"][0]:
        row["words"] = [[word if word[:1].isspace() else " " + word, p]
                        for w in windows for word, p in w["nbest"][0].pop("words")]
    return row


def prompts(path: Path) -> dict[str, str]:
    return json.loads(path.read_text(encoding="utf-8"))["prompts"]
