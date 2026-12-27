"""The regression gate: a new run may not be worse than the stored baseline by more than the margins.

Exit code 0: passed. Exit code 1: worse, or a recording of the baseline has no transcript. A person or a script that
releases a model can call it as one step. The baseline file holds counts only, no text.
"""

import json
from datetime import UTC, datetime
from pathlib import Path

from speechaudio import transcribe

from .config import split
from .score import Counts, counts, difference, material

BASELINES = Path(__file__).parents[1] / "baselines"


def decide(new: Counts, old: Counts, wer_margin: float, amounts_margin: int) -> dict:
    """`wer_margin` in points of word error rate, `amounts_margin` in wrong amounts. Same recordings, so it is paired."""
    missing = sorted(set(old) - set(new))
    shared = {i: new[i] for i in old if i in new}
    reasons = [f"{len(missing)} recordings of the baseline have no transcript"] if missing else []
    found = None
    if shared:
        found = difference(shared, {i: old[i] for i in shared})
        points = found["wer"]["value"] * 100
        if points > wer_margin:
            reasons.append(f"word error rate is {points:.2f} points worse (margin {wer_margin})")
        if found["wrong_amounts"] > amounts_margin:
            reasons.append(f"{found['wrong_amounts']} more wrong amounts (margin {amounts_margin})")
    return {"passed": not reasons, "reasons": reasons, "difference": found, "recordings": len(shared),
            "wer_margin_points": wer_margin, "amounts_margin": amounts_margin}


def of_log(path: Path, ids: set[str] | None = None) -> tuple[Counts, dict]:
    recordings, items = material()
    lines = transcribe.finished(path)
    chosen = [r for r in recordings if r.id in lines and (ids is None or r.id in ids)]
    if not chosen:
        return {}, {}
    _, rows = counts({i: line["text"] for i, line in lines.items()}, chosen, items)
    first = next(iter(lines.values()))
    return rows, {k: first[k] for k in ("model", "version", "library", "device", "precision", "condition") if k in first}


def command(options) -> int:
    path = BASELINES / f"{options.name if options.command == 'baseline' else options.baseline}.json"
    if options.command == "baseline":
        rows, about = of_log(Path(options.run).expanduser())
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps({"about": about, "stored_on": datetime.now(UTC).date().isoformat(),
                                    "recordings": rows}, indent=0) + "\n", encoding="utf-8")
        print(f"stored {len(rows)} recordings in {path}")
        return 0 if rows else 1
    old = json.loads(path.read_text(encoding="utf-8"))["recordings"]
    scope = getattr(options, "split", "all")
    old = {i: row for i, row in old.items() if scope in ("all", split(row["speaker"]))}
    new, about = of_log(Path(options.run).expanduser(), set(old))
    decision = decide(new, old, options.wer_margin, options.amounts_margin)
    decision |= {"split": scope, "baseline": options.baseline, "run": Path(options.run).name, "about": about}
    if options.out:
        Path(options.out).expanduser().write_text(json.dumps(decision, indent=1) + "\n", encoding="utf-8")
    print("PASSED" if decision["passed"] else "FAILED", *decision["reasons"], sep="\n  ")
    if decision["difference"]:
        d = decision["difference"]["wer"]
        print(f"  {decision['recordings']} recordings, word error rate {d['value'] * 100:+.2f} points "
              f"(95% interval {d['low'] * 100:+.2f} to {d['high'] * 100:+.2f}), "
              f"wrong amounts {decision['difference']['wrong_amounts']:+d}")
    return 0 if decision["passed"] else 1
