import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pytest
from build import QUICK

from speechunits import invented, run
from speechunits.score import HALF_PERCENT


@dataclass
class Demo:
    planted: invented.Planted
    folder: Path
    results: dict[str, Any]


@pytest.fixture(scope="session")
def demo(tmp_path_factory) -> Demo:
    """One full run of step 1 on invented data."""
    folder = tmp_path_factory.mktemp("demo")
    planted = invented.write(folder / "data")
    results = run.step1(planted.inputs, folder / "run", HALF_PERCENT, invented.DEMO_DAY, QUICK,
                        planted.reasons[HALF_PERCENT], say=lambda _: None)
    return Demo(planted, folder, json.loads(results.read_text(encoding="utf-8")))
