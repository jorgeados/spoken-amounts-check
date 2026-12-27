"""The tables of RESULTS.md, from results.json and the gate decisions. The words around them stand in report.md.txt."""

import json
from pathlib import Path

from .config import CONDITIONS, RUNS

HERE = Path(__file__).parents[1]
LABELS = {"clean": "clean", "phone": "phone (G.711, 8 kHz)", "phone_babble10": "phone + babble 10 dB",
          "phone_pink10": "phone + pink noise 10 dB",
          **{f"babble{x}": f"babble {x} dB" for x in (20, 10, 5, 0)}, **{f"pink{x}": f"pink noise {x} dB" for x in (20, 10, 5, 0)}}


def share(x: dict, points: bool = False) -> str:
    if points:
        return f"{100 * x['value']:+.1f} ({100 * x['low']:+.1f} to {100 * x['high']:+.1f})"
    return f"{100 * x['value']:.1f}% ({100 * x['low']:.1f} to {100 * x['high']:.1f})"


def table(head: list[str], rows: list[list[str]]) -> str:
    return "\n".join("| " + " | ".join(r) + " |" for r in [head, ["---"] * len(head), *rows])


def batches(results: dict, scope: str) -> str:
    rows = []
    for condition in CONDITIONS:
        row = [LABELS[condition]]
        for model in ("tiny", "turbo"):
            f = results["batch"].get(model, {}).get(scope, {}).get(condition)
            row += ["not run"] * 3 if not f else [
                share(f["wer"]), share(f["minus_clean"]["wer"], True) if "minus_clean" in f else "",
                f"{f['amounts']['wrong']} of {f['amounts']['all']}"]
        if any(x != "not run" for x in row[1:]):
            rows.append(row)
    return table(["Sound", "tiny.en: word error rate", "points against clean", "wrong amounts",
                  "large-v3-turbo: word error rate", "points against clean", "wrong amounts"], rows)


def streams(results: dict, start: str) -> str:
    rows = []
    for name, f in results["stream"].items():
        if name.startswith(start):
            rows.append([name.removeprefix(start), str(f["recordings"]), share(f["wer"]),
                         share(f["whole_file"]["wer"]) if "whole_file" in f else "",
                         share(f["minus_whole_file"]["wer"], True) if "minus_whole_file" in f else "",
                         f"{f['amounts']['wrong']} / {f['whole_file']['amounts']['wrong'] if 'whole_file' in f else '?'} of {f['amounts']['all']}"])
    return table(["Run", "Recordings", "Word error rate, streaming", "Whole file", "Points of difference",
                  "Wrong amounts, streaming / whole file"], rows)


def delays(results: dict, start: str) -> str:
    def two(x: dict) -> str:
        return " / ".join(f"{x[q]['value']:.2f}" for q in ("median", "p95"))

    rows = []
    for name, f in results["stream"].items():
        if name.startswith(start):
            x = f["latency"]
            rows.append([name.removeprefix(start), str(x["utterances"]), two(x["first_word"]), two(x["first_settled_word"]),
                         two(x["final_after_speech_end"]), two(x["settled_after_word_end"]),
                         f"{x['real_time_factor']['value']:.3f}", share(x["changed_all"]), share(x["corrected_all"]),
                         f"{x['changed_settled']['words']} of {x['changed_settled']['of']}",
                         f"{x['load_average'][0]:.0f} to {x['load_average'][1]:.0f}"])
    return table(["Run", "Utterances", "First word, s", "First settled word, s", "Final text after end of speech, s",
                  "Word settled after it was spoken, s", "Real-time factor", "Shown words that changed (strict)",
                  "Shown words that changed (mild)", "Settled words that changed", "Load average of the Mac"], rows)


def gates() -> str:
    rows = []
    for path in sorted((RUNS / "gate").glob("*.json")):
        d = json.loads(path.read_text(encoding="utf-8"))
        rows.append([path.stem, str(d["recordings"]), share(d["difference"]["wer"], True),
                     f"{d['difference']['wrong_amounts']:+d}", "passed" if d["passed"] else "failed"])
    return table(["Run against the clean baseline", "Recordings", "Points of word error rate", "Wrong amounts", "Decision"], rows)


def build() -> None:
    results = json.loads((RUNS / "results.json").read_text(encoding="utf-8"))
    text = (HERE / "report.md.txt").read_text(encoding="utf-8")
    parts = {"BATCH_TEST": batches(results, "test"), "BATCH_ALL": batches(results, "all"),
             "STREAM_TEST": streams(results, "test_phone_"), "DELAYS_TEST": delays(results, "test_phone_"),
             "STREAM_DEV": streams(results, "dev_"), "GATES": gates(), "SCORED_ON": results["scored_at"][:10]}
    for name, part in parts.items():
        text = text.replace("{{" + name + "}}", part)
    (HERE / "RESULTS.md").write_text(text, encoding="utf-8")


if __name__ == "__main__":
    build()
