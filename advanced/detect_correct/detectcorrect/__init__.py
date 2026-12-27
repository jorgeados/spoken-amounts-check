"""Catch and correct recognition errors. It reuses the loader and the scoring of `speechaudio` without a change."""

import os
import sys
from pathlib import Path

os.environ.setdefault("HF_HUB_OFFLINE", "1")
os.environ.setdefault("TRANSFORMERS_OFFLINE", "1")
SMALL_TEST = Path(__file__).parents[3] / "small-test"
if str(SMALL_TEST) not in sys.path:
    sys.path.insert(0, str(SMALL_TEST))
