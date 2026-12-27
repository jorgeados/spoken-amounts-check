"""The open decisions from experiment.toml, and the folders for data and runs."""

import os
import tomllib
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

from .score import SIZE_RULES

FILE = Path(__file__).parents[1] / "experiment.toml"
OPTIONS = {"company_names": ("pooled", "named"), "size_rule": SIZE_RULES}
SHARE = Path.home() / ".local/share"


@dataclass(frozen=True)
class Config:
    company_names: str
    size_rule: str
    side_by_side: tuple[str, ...]


def load(path: Path = FILE, overrides: Mapping[str, str] | None = None) -> Config:
    """Read the decisions. A misspelled key must not pass in silence, so everything unknown is an error."""
    table = tomllib.loads(path.read_text(encoding="utf-8"))
    decisions = {**table.get("decisions", {}), **(overrides or {})}
    show = table.get("show", {})
    unknown = {*table} - {"decisions", "show"} | {*decisions} ^ {*OPTIONS} | {*show} - {"side_by_side"}
    if unknown:
        raise ValueError(f"unknown or missing keys in {path.name}: {', '.join(sorted(unknown))}")
    for key, option in decisions.items():
        if option not in OPTIONS[key]:
            raise ValueError(f"{key} = {option!r} is not one of {', '.join(OPTIONS[key])}")
    side_by_side = tuple(show.get("side_by_side", ()))
    if not {*side_by_side} <= {*OPTIONS}:
        raise ValueError(f"side_by_side names an unknown decision: {', '.join({*side_by_side} - {*OPTIONS})}")
    return Config(decisions["company_names"], decisions["size_rule"], side_by_side)


def data_home() -> Path:
    """Public files, outside the synced Documents folder."""
    return Path(os.environ.get("SPEECH_UNITS_CHECK_DATA", SHARE / "showcase-shared/speech-test"))


def runs_home() -> Path:
    """Labels, results and pages of the runs."""
    return Path(os.environ.get("SPEECH_UNITS_CHECK_HOME", SHARE / "speech-units-check"))
