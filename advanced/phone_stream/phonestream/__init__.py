"""Speech recognition under phone conditions: G.711 audio, noise, streaming over a WebSocket, and a regression gate.

Loading and scoring come from `speechaudio` (the small speech test) without a change.
"""

import os
import sys
from pathlib import Path

os.environ["HF_HUB_OFFLINE"] = "1"
os.environ["TRANSFORMERS_OFFLINE"] = "1"
SMALL_TEST = Path(__file__).parents[3] / "small-test"
if str(SMALL_TEST) not in sys.path:
    sys.path.insert(0, str(SMALL_TEST))
