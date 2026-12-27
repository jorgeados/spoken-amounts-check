"""Freeze the rules before the transcripts are scored, and stop when a frozen file changes.

The manifest holds the SHA-256 hash (a fingerprint) of every rule file, of every program file that can change a
number, and of every data file. A repair is allowed, but only with a written reason, and the page shows it.
"""

import hashlib
import json
from collections.abc import Mapping
from datetime import date
from pathlib import Path
from typing import Any

ROOT = Path(__file__).parents[1]
RULE_FILES = (
    "SCORING.md", "prediction.toml", "systems.toml", "sources.toml", "planted/invented_pairs.jsonl",
    *(f"speechunits/{name}" for name in (
        "units.toml", "tokens.py", "numerals.py", "units.py", "quantity.py", "align.py", "score.py", "planted.py",
        "released.py", "source.py", "readings.py", "checks.py", "intervals.py", "check_results.py", "pairs.py",
        "example.py", "measure.py", "forecast.py", "run.py")))


SIZE_RULE = "experiment.toml, size_rule"


class Changed(Exception):
    """Something frozen is not what it was, or a repair cannot be logged."""


def rule_files(root: Path = ROOT) -> dict[str, Path]:
    return {name: root / name for name in RULE_FILES}


def _hashes(files: Mapping[str, Path]) -> dict[str, str]:
    return {name: hashlib.sha256(path.read_bytes()).hexdigest() for name, path in sorted(files.items())}


def _rules(files: Mapping[str, Path], size_rule: str) -> dict[str, str]:
    """The hashes of the rule files, and the one open decision that changes numbers, in plain words."""
    return {**_hashes(files), SIZE_RULE: size_rule}


def _load(manifest: Path) -> dict[str, Any]:
    content: dict[str, Any] = json.loads(manifest.read_text(encoding="utf-8"))
    return content


def _save(manifest: Path, content: dict[str, Any]) -> None:
    manifest.write_text(json.dumps(content, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")


def _differences(old: Mapping[str, str], new: Mapping[str, str]) -> list[str]:
    return sorted(name for name in {*old, *new} if old.get(name) != new.get(name))


def freeze_or_verify(manifest: Path, rules: Mapping[str, Path], size_rule: str, data: Mapping[str, Path],
                     today: date) -> dict[str, Any]:
    """Write the manifest when there is none. On every later run, stop if something frozen changed."""
    rules_now, data_now = _rules(rules, size_rule), _hashes(data)
    if not manifest.exists():
        _save(manifest, {"frozen_on": today.isoformat(), "rules": rules_now, "data": data_now, "repairs": []})
    content = _load(manifest)
    if changed := _differences(content["data"], data_now):
        raise Changed(f"these data files changed after the freeze: {', '.join(changed)}. Fetch them again")
    if changed := _differences(content["rules"], rules_now):
        raise Changed(f"this changed after the freeze: {', '.join(changed)}. Undo the change, or log it with "
                      'a reason: python -m speechunits repair "why"')
    return content


def log_repair(manifest: Path, rules: Mapping[str, Path], size_rule: str, why: str, today: date,
               after_results: bool) -> list[str]:
    """Accept a changed rule, and write down what changed, when and why. Returns what changed.

    `after_results` says that the checks were already computed. Then the page must say so.
    """
    content = _load(manifest)
    now = _rules(rules, size_rule)
    changed = _differences(content["rules"], now)
    if not changed:
        raise Changed("no frozen file changed, so there is no repair to log")
    if not why.strip():
        raise Changed("a repair needs a reason")
    content["rules"] = now
    content["repairs"].append({"on": today.isoformat(), "why": why.strip(), "files": changed,
                               "after_results": after_results})
    _save(manifest, content)
    return changed
