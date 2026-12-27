"""The tables of RESULTS.md, made from results.json only, so that no number is typed by hand."""

import json
import sys
from pathlib import Path
from typing import Any

from .common import RUNS

NAMES = {"tiny": "tiny.en", "turbo": "large-v3-turbo"}


def pct(x: float | None, digits: int = 1) -> str:
    return "none" if x is None else f"{100 * x:.{digits}f}%"


def share(d: dict[str, Any], digits: int = 1) -> str:
    return pct(d["value"], digits) + ("" if d["low"] is None else f" ({pct(d['low'], digits)} to {pct(d['high'], digits)})")


def points(d: dict[str, Any], digits: int = 2) -> str:
    return " ".join([f"{100 * d['value']:+.{digits}f}"] + ([] if d["low"] is None else
                    [f"({100 * d['low']:+.{digits}f} to {100 * d['high']:+.{digits}f})"]))


def number(d: dict[str, Any]) -> str:
    if d["value"] is None:
        return "cannot be computed"
    return f"{d['value']:.3f}" + (" (no interval)" if d["low"] is None else f" ({d['low']:.3f} to {d['high']:.3f})")


def table(head: list[str], rows: list[list[Any]]) -> str:
    return "\n".join("| " + " | ".join(map(str, r)) + " |" for r in [head, ["---"] * len(head), *rows])


def of(d: dict[str, Any], a: str = "wrong", b: str = "all") -> str:
    return f"{d[a]} of {d[b]}"


def tables(r: dict[str, Any]) -> dict[str, str]:
    c, a, v = r["confidence"], r["agreement"], r["vote"]
    out = {}
    units = {"word": "words", "entity": "entity values", "amount": "amounts"}
    out["confidence"] = table(
        ["Model", "What", "Recordings", "Wrong", "Area under the ROC curve", "Calibration error (ECE)", "ECE after Platt scaling"],
        [[NAMES[m], units[u], p, of(c[m][u][p], "wrong", "n"), number(c[m][u][p]["auroc"]), number(c[m][u][p]["ece"]),
          number(c[m][u]["test_after_platt"]["ece"]) if p == "test" and u != "amount" else "not done"]
         for m in NAMES for u in units for p in (("test", "all") if u == "amount" else ("test",))])
    shares = [x["percent_to_person"] for x in c["tiny"]["amount"]["all"]["risk_coverage"]]
    rows = []
    for m in NAMES:
        for u, p in (("amount", "all"), ("amount", "test"), ("entity", "test")):
            rows.append([NAMES[m], f"{units[u]}, {p}", c[m][u][p]["n"],
                         *[x["wrong_left"] for x in c[m][u][p]["risk_coverage"]]])
    out["risk"] = table(["Model", "What", "Items", *[f"{s}% to a person" for s in shares]], rows)
    out["agreement"] = table(
        ["Pair", "Recordings", "Wrong amounts", "Caught", "Silent errors caught", "Correct amounts", "Correct ones flagged", "Flags where no amount is"],
        [[k, p, d["wrong"], d["wrong_caught"], of(d, "silent_caught", "silent"), d["right"], d["right_flagged"], d["other_flagged"]]
         for p in ("test", "all") for k, d in a["our_two"][p].items()])
    out["released"] = table(
        ["Checked by", "Systems", "Wrong amounts", "Caught", "Share caught", "Correct amounts", "Flagged", "Share flagged", "Flags where no amount is"],
        [[k, d["systems"], d["wrong"], d["wrong_caught"], share(d["share_of_wrong_caught"]), d["right"],
          d["right_flagged"], share(d["share_of_right_flagged"]), d["other_flagged"]] for k, d in a["released"].items()])
    out["signal"] = table(
        ["Model", "Values", "Wrong", "Confidence alone", "Disagreement alone", "Both", "Gain of both over confidence"],
        [[NAMES[m], d["n"], d["wrong"], number(d["auroc_confidence"]), number(d["auroc_disagreement"]),
          number(d["auroc_both"]), number(d["gain_of_both"])] for m, d in a["entity_signal"].items()])
    out["signal_risk"] = table(
        ["Model", "Order by", *[f"{x['percent_to_person']}% to a person" for x in a["entity_signal"]["tiny"]["risk_coverage_both"]]],
        [[NAMES[m], n, *[x["wrong_left"] for x in d[k]]] for m, d in a["entity_signal"].items()
         for n, k in (("confidence", "risk_coverage_confidence"), ("both", "risk_coverage_both"))])
    out["vote"] = table(
        ["Team (chosen on train)", "Systems", "Best member: word error rate", "Vote: word error rate", "Change in points",
         "Entity values wrong: member, vote", "Amounts wrong: member, vote"],
        [[n, len(d["members"]), share(d["best_member"]["wer"], 2), share(d["vote"]["wer"], 2), points(d["wer_change"]),
          f"{d['best_member']['entities']['wrong']}, {d['vote']['entities']['wrong']} of {d['vote']['entities']['all']}",
          f"{d['best_member']['amounts']['wrong']}, {d['vote']['amounts']['wrong']} of {d['vote']['amounts']['all']}"]
         for n, d in v["teams"].items()])
    rows = []
    for m, d in r["bias"].items():
        if m not in NAMES:
            continue
        for n in ("none", "terms", "examples", "both"):
            if n not in d:
                rows.append([NAMES[m], n, pct(d["dev_wer"][n], 2), *["not run"] * 5])
                continue
            x, base = d[n], n == "none"
            rows.append([NAMES[m], n + (" (chosen on dev)" if n == d["chosen_on_dev"] else ""), pct(d["dev_wer"][n], 2),
                         share(x["wer"], 2), "" if base else points(x["wer_change"]), of(x["entities"]),
                         "" if base else f"{points(x['entity_error_change'], 1)}; {x['entities_repaired']} repaired, {x['entities_broken']} broken",
                         of(x["amounts"])])
    out["bias"] = table(["Model", "Prompt", "Dev word error rate", "Test word error rate", "Change in points",
                         "Entity values wrong", "Change in points, repaired and broken", "Amounts wrong"], rows)
    rows = []
    for m, d in r["correction"].items():
        for n, k in (("top hypothesis", "top"), ("best possible of the 5 (needs the true text)", "oracle"),
                     ("language model", "llm"), ("language model with the full guard", "llm_guarded"),
                     ("language model with the number rule only", "llm_number_guard")):
            x, base = d[k], k == "top"
            rows.append([NAMES[m], n, share(x["wer"], 2), "" if base else points(x["wer_change"]), of(x["entities"]),
                         "" if base else f"{x['entities_repaired']}, {x['entities_broken']}", of(x["amounts"]),
                         "" if base else f"{x['amounts_repaired']}, {x['amounts_broken']}"])
    out["correction"] = table(["Speech model", "Text", "Word error rate", "Change in points", "Entity values wrong",
                               "Values repaired, broken", "Amounts wrong", "Amounts repaired, broken"], rows)
    return out


def write() -> None:
    """RESULTS.md = RESULTS.template.md with the tables in it."""
    here = Path(__file__).parents[1]
    text = (here / "RESULTS.template.md").read_text(encoding="utf-8")
    for name, found in tables(json.loads((RUNS / "results.json").read_text())).items():
        text = text.replace("{{" + name + "}}", found)
    if "{{" in text:
        raise ValueError("a table is missing")
    (here / "RESULTS.md").write_text(text, encoding="utf-8")


if __name__ == "__main__":
    if "--write" in sys.argv:
        write()
    else:
        for name, text in tables(json.loads((RUNS / "results.json").read_text())).items():
            print(f"\n## {name}\n{text}")
