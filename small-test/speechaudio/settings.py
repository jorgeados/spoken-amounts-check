"""Folders and fixed settings. The scoring settings are frozen with the rules."""

import os
from pathlib import Path

SHARE = Path.home() / ".local/share"
DATA = Path(os.environ.get("SPEECH_UNITS_CHECK_DATA", SHARE / "showcase-shared/speech-test"))
RUNS = Path(os.environ.get("SPEECH_UNITS_CHECK_HOME", SHARE / "speech-units-check")) / "runs/small-test"
HERE = Path(__file__).parents[1]

METADATA = DATA / "voice-code-bench/data/metadata.jsonl"
AUDIO = DATA / "voice-code-bench-audio/data"
FOLDERS = (DATA / "voice-code-bench/baselines/predictions", DATA / "voice-code-bench/baselines/paper_predictions",
           DATA / "voice-code-bench-older-copy/baselines/predictions")
TURBO = DATA / "models/whisper-large-v3-turbo"

SEED = 20261225
DRAWS = 1000
SIZE_RULE = "half_percent"
STRICT_RULE = "every_digit"
RATE = 16000
TEMPERATURES = (0.0, 0.2, 0.4, 0.6, 0.8, 1.0)
OURS = {"ours_whisper_tiny_en": "Whisper tiny.en (our run)",
        "ours_whisper_large_v3_turbo": "Whisper large-v3-turbo (our run)"}
