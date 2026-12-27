"""Folders, the split of the speakers, and the list of sound conditions."""

import hashlib
from pathlib import Path

HOME = Path.home() / ".local/share/speech-units-check"
RUNS = HOME / "runs/advanced/phone_stream"
MLRUNS = HOME / "mlruns"
SMALL_RUNS = HOME / "runs/small-test"
RATE = 16000
PHONE_RATE = 8000
FRAME_SECONDS = 0.02
SEED = 20261225
TALKERS = 6  # voices in the babble

LEVELS = (20, 10, 5, 0)
# name -> (noise or None, signal-to-noise ratio in dB, through the phone line?)
CONDITIONS: dict[str, tuple[str | None, int | None, bool]] = {
    "clean": (None, None, False),
    "phone": (None, None, True),
    **{f"{noise}{level}": (noise, level, False) for level in LEVELS for noise in ("babble", "pink")},
    "phone_babble10": ("babble", 10, True),
    "phone_pink10": ("pink", 10, True),
}
MODELS = {"tiny": "ours_whisper_tiny_en", "turbo": "ours_whisper_large_v3_turbo"}


def split(speaker: str) -> str:
    """The split that all parts of the project share."""
    h = int(hashlib.sha256(speaker.encode()).hexdigest(), 16) % 10
    return "train" if h < 6 else "dev" if h == 6 else "test"
