"""The speaker split, the run folder, the log of finished items, and intervals over speakers."""

import hashlib
import json
from collections import defaultdict
from collections.abc import Callable, Iterable, Sequence
from pathlib import Path
from typing import Any

import numpy as np
from speechaudio import data, settings

RUNS = Path.home() / ".local/share/speech-units-check/runs/advanced/detect_correct"
TRACKING = Path.home() / ".local/share/speech-units-check/mlruns"
SEED = settings.SEED
DRAWS = 1000


def split_of(speaker: str) -> str:
    h = int(hashlib.sha256(speaker.encode()).hexdigest(), 16) % 10
    return "train" if h <= 5 else "dev" if h == 6 else "test"


def recordings(*splits: str) -> list[data.Recording]:
    """The recordings of the named splits, test first. Without a name: all 262."""
    wanted = splits or ("test", "dev", "train")
    rows = data.recordings()
    return [r for name in wanted for r in rows if split_of(r.speaker) == name]


def finished(log: Path) -> dict[str, dict[str, Any]]:
    done = {}
    if log.exists():
        for line in log.read_text(encoding="utf-8").splitlines():
            try:
                row = json.loads(line)
            except json.JSONDecodeError:
                continue  # a line cut off by a crash: that item runs again
            if row.get("status") == "ok":
                done[row["id"]] = row
    return done


def run_items(name: str, items: Iterable[Any], work: Callable[[Any], dict[str, Any]], runs: Path = RUNS) -> int:
    """One JSON line for each finished item, also for a failed one. Returns the number of failures."""
    import time
    runs.mkdir(parents=True, exist_ok=True)
    log = runs / f"{name}.jsonl"
    done = finished(log)
    todo = [r for r in items if r.id not in done]
    print(f"{name}: {len(done)} finished before, {len(todo)} to do", flush=True)
    if log.exists() and log.stat().st_size and not log.read_bytes().endswith(b"\n"):
        with log.open("a", encoding="utf-8") as file:
            file.write("\n")
    failed = 0
    for number, item in enumerate(todo, 1):
        start = time.perf_counter()
        try:
            row = {"id": item.id, "status": "ok", **work(item)}
        except Exception as error:  # logged, and the run goes on
            row = {"id": item.id, "status": "error", "error": f"{type(error).__name__}: {error}"[:500]}
            failed += 1
        row["seconds"] = round(time.perf_counter() - start, 3)
        with log.open("a", encoding="utf-8") as file:
            file.write(json.dumps(row, ensure_ascii=False) + "\n")
        if number % 20 == 0 or number == len(todo) or row["status"] == "error":
            print(f"{name}: {number}/{len(todo)}, {failed} failed {row.get('error', '')}", flush=True)
    return failed


def bootstrap(speakers: Sequence[str], statistic: Callable[[np.ndarray], float | None], draws: int = DRAWS,
              seed: int = SEED) -> dict[str, float | int | None]:
    """The value of `statistic(row numbers)` with a 95% interval that resamples speakers.

    A draw without a value (for example an area under the curve without one wrong word) is left out and counted.
    """
    rows = defaultdict(list)
    for i, speaker in enumerate(speakers):
        rows[speaker].append(i)
    groups = [np.array(rows[s]) for s in sorted(rows)]
    value = statistic(np.arange(len(speakers)))
    rng = np.random.default_rng(seed)
    found = []
    for _ in range(draws):
        picked = rng.integers(0, len(groups), len(groups))
        drawn = statistic(np.concatenate([groups[k] for k in picked]))
        if drawn is not None:
            found.append(drawn)
    enough = value is not None and len(found) >= 0.95 * draws
    low, high = (float(q) for q in np.quantile(found, [0.025, 0.975])) if enough else (None, None)
    return {"value": None if value is None else float(value), "low": low, "high": high, "speakers": len(groups),
            "draws_used": len(found)}


def rate(above: Sequence[float], below: Sequence[float]) -> Callable[[np.ndarray], float | None]:
    a, b = np.asarray(above, float), np.asarray(below, float)
    return lambda rows: float(a[rows].sum() / b[rows].sum()) if b[rows].sum() else None


def rate_difference(a: Sequence[float], b: Sequence[float], below: Sequence[float]) -> Callable[[np.ndarray], float | None]:
    """Rate a minus rate b over the same rows, so the comparison is paired."""
    x, y, n = np.asarray(a, float), np.asarray(b, float), np.asarray(below, float)
    return lambda rows: float((x[rows].sum() - y[rows].sum()) / n[rows].sum()) if n[rows].sum() else None


def save(name: str, value: Any, runs: Path = RUNS) -> Path:
    path = runs / name
    path.write_text(json.dumps(value, ensure_ascii=False, indent=1), encoding="utf-8")
    return path
