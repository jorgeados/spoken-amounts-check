"""What a caller would feel: the delays of a streaming run and the words that changed on the screen. No text is judged here."""

from collections.abc import Callable, Sequence

import numpy as np

from .agreement import key
from .config import SEED

DRAWS = 1000


def changed(shown: Sequence[Sequence[str]]) -> int:
    """Words that were on the screen and did not stay: all shown words from the first difference on, for every update."""
    total = 0
    for before, after in zip(shown, shown[1:], strict=False):
        a, b = [key(w) for w in before], [key(w) for w in after]
        same = next((i for i, (x, y) in enumerate(zip(a, b, strict=False)) if x != y), min(len(a), len(b)))
        total += len(a) - same
    return total


def corrected(shown: Sequence[Sequence[str]]) -> int:
    """The milder count: only the shown words that the next update replaced or removed, after the best alignment."""
    total = 0
    for before, after in zip(shown, shown[1:], strict=False):
        a, b = [key(w) for w in before], [key(w) for w in after]
        costs = [(j, 0) for j in range(len(b) + 1)]  # (all edits, edits that touch a shown word)
        for i, x in enumerate(a, 1):
            row = [(i, i)]
            for j, y in enumerate(b, 1):
                row.append(min((costs[j - 1][0] + (x != y), costs[j - 1][1] + (x != y)),
                               (costs[j][0] + 1, costs[j][1] + 1), (row[j - 1][0] + 1, row[j - 1][1])))
            costs = row
        total += costs[-1][1]
    return total


def utterances(events: list[dict]) -> list[dict]:
    """One row for each utterance of a call, from the events of the server."""
    result = []
    for number in sorted({e["utterance"] for e in events}):
        own = [e for e in events if e["utterance"] == number]
        settled: list[str] = []
        all_shown, settled_shown, word_delays = [], [], []
        first = first_settled = None
        for e in own:
            settled = settled + [w[2] for w in e["new"]]
            all_shown.append(settled + e["tail"])
            settled_shown.append(settled)
            word_delays += [e["t"] - w[1] for w in e["new"]]
            if first is None and all_shown[-1]:
                first = e["t"]
            if first_settled is None and settled:
                first_settled = e["t"]
        last = own[-1]
        result.append({
            "words": len(settled), "updates": len(own), "closed": last["type"] == "final",
            "first_word": None if first is None else first - own[0]["speech_start"],
            "first_settled_word": None if first_settled is None else first_settled - own[0]["speech_start"],
            "final": last["t"] - last["speech_end"], "changed_all": changed(all_shown), "corrected_all": corrected(all_shown),
            "changed_settled": changed(settled_shown), "word_delays": word_delays})
    return result


def interval(by_speaker: dict[str, list], statistic: Callable[[list], float]) -> dict[str, float]:
    """A value with its 95% interval. Whole speakers are drawn, with a fixed seed."""
    names = sorted(by_speaker)
    rng = np.random.default_rng(SEED)
    drawn = [statistic([x for i in rng.integers(len(names), size=len(names)) for x in by_speaker[names[i]]])
             for _ in range(DRAWS)]
    low, high = np.nanquantile(drawn, [0.025, 0.975])
    return {"value": float(statistic([x for n in names for x in by_speaker[n]])), "low": float(low), "high": float(high)}


def quantile(share: float) -> Callable[[list], float]:
    return lambda values: float(np.quantile(values, share)) if values else float("nan")


def latency(rows: list[dict], speaker: dict[str, str]) -> dict:
    """The numbers of one streaming run. `rows` are the finished lines of its log."""
    calls = [(speaker[r["id"]], r, utterances(r["events"])) for r in rows]

    def collect(pick: Callable[[dict], list]) -> dict[str, list]:
        found: dict[str, list] = {}
        for name, _, spoken in calls:
            found.setdefault(name, []).extend(x for u in spoken if u["words"] for x in pick(u))
        return found

    result: dict = {"recordings": len(rows), "speakers": len({c[0] for c in calls}),
                    "utterances": sum(1 for c in calls for u in c[2] if u["words"]),
                    "utterances_without_words": sum(1 for c in calls for u in c[2] if not u["words"])}
    picks = {"first_word": lambda u: [u["first_word"]], "first_settled_word": lambda u: [u["first_settled_word"]],
             "final_after_speech_end": lambda u: [u["final"]], "settled_after_word_end": lambda u: u["word_delays"]}
    for name, pick in picks.items():
        groups = collect(pick)
        result[name] = {"median": interval(groups, quantile(0.5)), "p95": interval(groups, quantile(0.95))}
    for kind in ("changed_all", "corrected_all", "changed_settled"):
        groups = collect(lambda u, kind=kind: [(u[kind], u["words"])])
        result[kind] = {"words": sum(x[0] for g in groups.values() for x in g),
                        "of": sum(x[1] for g in groups.values() for x in g),
                        **interval(groups, lambda v: sum(x[0] for x in v) / max(1, sum(x[1] for x in v)))}
    work = {}
    for name, r, _ in calls:
        work.setdefault(name, []).append((r["work"]["decode_seconds"] + r["work"]["voice_seconds"], r["stream_seconds"]))
    result["real_time_factor"] = interval(work, lambda v: sum(x[0] for x in v) / sum(x[1] for x in v))
    result["decodes"] = sum(r["work"]["decodes"] for r in rows)
    result["audio_minutes"] = sum(r["stream_seconds"] for r in rows) / 60
    result["load_average"] = [min(r["load_average"] for r in rows), max(r["load_average"] for r in rows)]
    return result
