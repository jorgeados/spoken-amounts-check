"""Put the frozen predictions beside what was measured."""

import tomllib
from collections.abc import Mapping
from functools import reduce
from pathlib import Path
from typing import Any

FILE = Path(__file__).parents[1] / "prediction.toml"


def _came_true(rule: Mapping[str, Any], value: float) -> bool:
    above, low, high = rule.get("above", float("-inf")), rule.get("from", value), rule.get("to", value)
    return bool(above < value and low <= value <= high)


def compare(numbers: Mapping[str, Any], file: Path = FILE) -> list[dict[str, Any]]:
    """For each prediction: the measured value, its interval by speaker, and whether it came true.

    `sure` is False when one end of the interval would change the answer.
    """
    rows = []
    for rule in tomllib.loads(file.read_text(encoding="utf-8"))["prediction"]:
        measured = reduce(lambda node, key: node[key], rule["value"].split("."), numbers)
        value, interval = measured["value"], measured["by_speaker"]
        ends = [interval["low"], interval["high"]]
        came_true = None if value is None else _came_true(rule, value)
        rows.append({"text": rule["text"], "unit": rule["unit"], "value": value, "low": ends[0], "high": ends[1],
                     "came_true": came_true,
                     "sure": None not in ends and all(_came_true(rule, end) == came_true for end in ends)})
    return rows
