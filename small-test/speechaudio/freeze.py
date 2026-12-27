"""Freeze the rules before the runs, and the scoring code and the data before the first score.

`freeze.json` holds the SHA-256 hash (a fingerprint of a file) and the time. A frozen file that changed stops the
program. A repair is possible only with a written reason, and the report shows it.
"""

import hashlib
import json
from datetime import UTC, datetime
from pathlib import Path

from speechunits.freeze import RULE_FILES

from . import PROJECT, settings

RULES = {"small-test/rules/RULES-v1.md": settings.HERE / "rules/RULES-v1.md"}


class Changed(Exception):
    """A frozen file is not what it was."""


def scoring_files() -> dict[str, Path]:
    """Every file that can change a number, and every released file."""
    files = {name: PROJECT / name for name in RULE_FILES}
    files |= {f"small-test/speechaudio/{name}.py": settings.HERE / f"speechaudio/{name}.py"
              for name in ("settings", "data", "wer", "amounts", "score")}
    data = [settings.METADATA, *(p for folder in settings.FOLDERS for p in sorted(folder.glob("*.json"))),
            settings.TURBO / "normalizer.json"]
    return files | {p.relative_to(settings.DATA).as_posix(): p for p in data}


def _hashes(files: dict[str, Path]) -> dict[str, str]:
    return {name: hashlib.sha256(path.read_bytes()).hexdigest() for name, path in sorted(files.items())}


def freeze(stage: str, files: dict[str, Path], manifest: Path, why: str = "") -> dict:
    """Write the hashes of a stage once. Later calls compare, and stop when something changed."""
    content = json.loads(manifest.read_text(encoding="utf-8")) if manifest.exists() else {}
    now = _hashes(files)
    time = datetime.now(UTC).isoformat(timespec="seconds")
    if stage not in content:
        content[stage] = {"frozen_at": time, "sha256": now, "repairs": []}
    else:
        old = content[stage]["sha256"]
        changed = sorted(name for name in {*old, *now} if old.get(name) != now.get(name))
        if changed and not why:
            raise Changed(f"changed after the freeze: {', '.join(changed)}")
        if changed:
            content[stage]["repairs"].append({"at": time, "why": why, "files": changed,
                                              "before": {name: old.get(name) for name in changed}})
            content[stage]["sha256"] = now
    manifest.parent.mkdir(parents=True, exist_ok=True)
    manifest.write_text(json.dumps(content, indent=1) + "\n", encoding="utf-8")
    return content[stage]
