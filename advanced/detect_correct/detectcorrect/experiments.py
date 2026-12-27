"""Score everything that was decoded, save results.json, draw two charts and log each experiment to MLflow."""

import itertools
import os
from collections import Counter
from pathlib import Path
from typing import Any

import numpy as np
from speechaudio import data, settings, wer
from speechaudio.data import Recording
from speechunits.intervals import wilson
from speechunits.score import KEPT, SILENT, VISIBLE

from . import bias, common, confidence, correct, rover, truth
from .common import RUNS, bootstrap, rate, rate_difference

MODELS = {"tiny": "Whisper tiny.en", "turbo": "Whisper large-v3-turbo"}
LLM = "local model qwen2.5:7b"


class Scorer:
    """Texts in, counts out. Every measure of this part goes through here."""

    def __init__(self) -> None:
        self.everything = common.recordings()
        self.reference, self.released = data.released()
        self.items = {i.id: i for i in self.reference.items}
        self.by_split = {s: common.recordings(s) for s in ("train", "dev", "test")}

    def words(self, rows: list[Recording], texts: dict[str, str]) -> tuple[np.ndarray, np.ndarray]:
        counts = [wer.count(r.written, texts[r.id]) for r in rows]
        return np.array([sum(c[:3]) for c in counts]), np.array([c[3] for c in counts])

    def wer(self, rows: list[Recording], texts: dict[str, str]) -> dict[str, Any]:
        bad, n = self.words(rows, texts)
        return {**bootstrap([r.speaker for r in rows], rate(bad, n)), "errors": int(bad.sum()), "words": int(n.sum()),
                "recordings": len(rows)}

    def wer_change(self, rows: list[Recording], new: dict[str, str], old: dict[str, str]) -> dict[str, Any]:
        (a, n), (b, _) = self.words(rows, new), self.words(rows, old)
        return bootstrap([r.speaker for r in rows], rate_difference(a, b, n))

    def amounts(self, rows: list[Recording], texts: dict[str, str]) -> list[truth.SaidAmount]:
        return [a for r in rows for a in truth.amounts_in(self.items[r.id], texts[r.id])]

    def entities(self, rows: list[Recording], texts: dict[str, str]) -> list[truth.SaidEntity]:
        return [e for r in rows for e in truth.entities_in(r, texts[r.id])]

    def summary(self, rows: list[Recording], texts: dict[str, str]) -> dict[str, Any]:
        amounts, entities = self.amounts(rows, texts), self.entities(rows, texts)
        labels = Counter(a.label for a in amounts)
        wrong = [not e.right for e in entities]
        return {"wer": self.wer(rows, texts),
                "amounts": {"all": len(amounts), "wrong": len(amounts) - labels[KEPT], "silent": labels[SILENT],
                            "visible": labels[VISIBLE]},
                "entities": {"all": len(entities), "wrong": sum(wrong),
                             **bootstrap([e.speaker for e in entities], rate(wrong, [1] * len(wrong)))}}

    def compare(self, rows: list[Recording], new: dict[str, str], old: dict[str, str]) -> dict[str, Any]:
        """What the new texts changed: word errors, entity values and amounts, both ways."""
        a, b = self.entities(rows, new), self.entities(rows, old)
        x, y = self.amounts(rows, new), self.amounts(rows, old)
        return {"wer_change": self.wer_change(rows, new, old),
                "entity_error_change": bootstrap([e.speaker for e in a], rate_difference(
                    [not e.right for e in a], [not e.right for e in b], [1] * len(a))),
                "entities_repaired": sum(p.right and not q.right for p, q in zip(a, b, strict=True)),
                "entities_broken": sum(q.right and not p.right for p, q in zip(a, b, strict=True)),
                "amounts_repaired": sum(p.label == KEPT != q.label for p, q in zip(x, y, strict=True)),
                "amounts_broken": sum(q.label == KEPT != p.label for p, q in zip(x, y, strict=True)),
                "amounts_broken_ids": [p.quantity for p, q in zip(x, y, strict=True) if q.label == KEPT != p.label]}


def texts_of(name: str, key: str = "text") -> dict[str, str]:
    return {i: row[key] for i, row in common.finished(RUNS / f"{name}.jsonl").items()}


def small_test_texts(scorer: Scorer) -> dict[str, dict[str, str]]:
    """The transcripts of the small test for our two models, on all 262 recordings."""
    ids = [r.id for r in scorer.everything]
    return {"tiny": data.our_texts("ours_whisper_tiny_en", ids)[0],
            "turbo": data.our_texts("ours_whisper_large_v3_turbo", ids)[0]}


# ---- 1. confidence -------------------------------------------------------------------------------------------------

def confidence_rows(scorer: Scorer, model: str, only: list[Recording] | None = None) -> dict[str, dict[str, np.ndarray]]:
    """For words, entity values and amounts: confidence, wrong, speaker, split. The text is the text of the words."""
    done = common.finished(RUNS / f"{model}_words.jsonl")
    rows: dict[str, list[tuple[float, bool, str, str]]] = {"word": [], "entity": [], "amount": []}
    for r in only or scorer.everything:
        if r.id not in done:
            continue
        split = common.split_of(r.speaker)
        text, places = truth.place_words(done[r.id]["words"])
        rows["word"] += [(w.p, w.wrong, r.speaker, split) for w in truth.judge_words(r, done[r.id]["words"])[1]]
        rows["entity"] += [(truth.lowest(e.span, places), not e.right, r.speaker, split)
                           for e in truth.entities_in(r, text)]
        rows["amount"] += [(truth.lowest(a.span, places), a.label != KEPT, r.speaker, split)
                           for a in truth.amounts_in(scorer.items[r.id], text)]
    return {unit: {"p": np.array([x[0] for x in found], float), "wrong": np.array([x[1] for x in found], bool),
                   "speaker": np.array([x[2] for x in found]), "split": np.array([x[3] for x in found])}
            for unit, found in rows.items()}


def experiment_confidence(scorer: Scorer) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for model in MODELS:
        result[model] = {"recordings": len(common.finished(RUNS / f"{model}_words.jsonl"))}
        for unit, d in confidence_rows(scorer, model).items():
            train, test = d["split"] == "train", d["split"] == "test"
            entry: dict[str, Any] = {}
            for place, mask in (("test", test), ("all", np.ones(len(test), bool))):
                p, wrong, speakers = d["p"][mask], d["wrong"][mask], d["speaker"][mask]
                entry[place] = {
                    "n": len(p), "wrong": int(wrong.sum()),
                    "auroc": bootstrap(speakers, lambda i, p=p, w=wrong: confidence.auroc(p[i], w[i])),
                    "ece": bootstrap(speakers, lambda i, p=p, w=wrong: confidence.calibration(p[i], ~w[i])[0]),
                    "calibration_curve": confidence.calibration(p, ~wrong)[1],
                    "risk_coverage": confidence.risk_coverage(p, wrong)}
            if unit != "amount":  # an amount is wrong too rarely to fit a curve to it
                p = confidence.platt(d["p"][train], ~d["wrong"][train], d["p"][test])
                wrong = d["wrong"][test]
                entry["test_after_platt"] = {
                    "fitted_on": int(train.sum()),
                    "ece": bootstrap(d["speaker"][test], lambda i, p=p, w=wrong: confidence.calibration(p[i], ~w[i])[0]),
                    "calibration_curve": confidence.calibration(p, ~wrong)[1]}
            result[model][unit] = entry
    return result


# ---- 2. two systems, and a vote ------------------------------------------------------------------------------------

COUNTS = ("wrong_caught", "wrong", "right_flagged", "right", "silent_caught", "silent", "other_flagged")


def check(scorer: Scorer, rows: list[Recording], first: dict[str, str], second: dict[str, str]) -> dict[str, np.ndarray]:
    """For each speaker the counts above, when the second system checks the first one.

    `other_flagged` counts flags at a place where the true text has no amount: a person would read them for nothing.
    """
    result: dict[str, np.ndarray] = {}
    for r in rows:
        a, b = (truth.amounts_in(scorer.items[r.id], t[r.id]) for t in (first, second))
        found = truth.disagreements(first[r.id], second[r.id])
        row = result.setdefault(r.speaker, np.zeros(len(COUNTS), int))
        for x, y in zip(a, b, strict=True):
            f, wrong, silent = truth.flagged(found, x, y), x.label != KEPT, x.label == SILENT
            row += [wrong and f, wrong, f and not wrong, not wrong, silent and f, silent, 0]
        known = [{p.start for x in said for p in x.pieces if p is not None} for said in (a, b)]
        row[-1] += len(found.first - known[0]) + len(found.second - known[1])
    return result


def shares(by_speaker: dict[str, np.ndarray]) -> dict[str, Any]:
    speakers, n = list(by_speaker), np.array(list(by_speaker.values()))
    result: dict[str, Any] = {k: int(v) for k, v in zip(COUNTS, n.sum(0), strict=True)}
    for name, k in (("share_of_wrong_caught", 0), ("share_of_right_flagged", 2)):
        found = bootstrap(speakers, rate(n[:, k], n[:, k + 1]))
        if found["value"] in (0.0, 1.0):  # all speakers alike: the Wilson interval over the speakers that count
            groups = int((n[:, k + 1] > 0).sum())
            found["low"], found["high"] = wilson(found["value"] * groups, groups)
        result[name] = found
    return result


def experiment_agreement(scorer: Scorer) -> dict[str, Any]:
    texts = small_test_texts(scorer)
    result: dict[str, Any] = {"our_two": {}, "released": {}}
    for place, rows in (("test", scorer.by_split["test"]), ("all", scorer.everything)):
        result["our_two"][place] = {f"{a} checked by {b}": shares(check(scorer, rows, texts[a], texts[b]))
                                    for a, b in (("tiny", "turbo"), ("turbo", "tiny"))}
        good = []
        for system in scorer.released.systems:
            theirs = released_texts(scorer, system.id)
            labels = [a.label for a in scorer.amounts(scorer.everything, theirs)]
            if labels.count(KEPT) >= len(labels) / 2:  # the rule of the small test for its pooled number
                good.append(theirs)
        for checker in MODELS:
            pooled: dict[str, np.ndarray] = {}
            for theirs in good:
                for speaker, row in check(scorer, rows, theirs, texts[checker]).items():
                    pooled[speaker] = pooled.get(speaker, 0) + row
            result["released"][f"{place}, checked by {checker}"] = {"systems": len(good), **shares(pooled)}
    result["entity_signal"] = entity_signal(scorer, {m: texts_of(f"{m}_words") for m in MODELS})
    return result


def entity_signal(scorer: Scorer, texts: dict[str, dict[str, str]]) -> dict[str, Any]:
    """Entity values: confidence alone, disagreement alone, and both in one logistic model fitted on train speakers."""
    result = {}
    both_have = [r for r in scorer.everything if all(r.id in texts[m] for m in MODELS)]
    for model, other in (("tiny", "turbo"), ("turbo", "tiny")):
        rows = confidence_rows(scorer, model, both_have)["entity"]
        mine, theirs = scorer.entities(both_have, texts[model]), scorer.entities(both_have, texts[other])
        differ = np.array([truth.bare(texts[model][a.recording][slice(*a.span)])
                           != truth.bare(texts[other][b.recording][slice(*b.span)])
                           for a, b in zip(mine, theirs, strict=True)], float)
        train, test = rows["split"] == "train", rows["split"] == "test"
        p, wrong, speakers = rows["p"][test], rows["wrong"][test], rows["speaker"][test]
        both = confidence.combined((rows["p"][train], differ[train]), ~rows["wrong"][train], (p, differ[test]))
        d = differ[test]
        result[model] = {
            "n": len(p), "wrong": int(wrong.sum()), "fitted_on": int(train.sum()), "flagged_by_disagreement": int(d.sum()),
            "wrong_caught_by_disagreement": int((d * wrong).sum()),
            "auroc_confidence": bootstrap(speakers, lambda i: confidence.auroc(p[i], wrong[i])),
            "auroc_disagreement": bootstrap(speakers, lambda i: confidence.auroc(1 - d[i], wrong[i])),
            "auroc_both": bootstrap(speakers, lambda i: confidence.auroc(both[i], wrong[i])),
            "gain_of_both": bootstrap(speakers, lambda i: None if (a := confidence.auroc(both[i], wrong[i])) is None
                                      else a - confidence.auroc(p[i], wrong[i])),
            "risk_coverage_both": confidence.risk_coverage(both, wrong),
            "risk_coverage_confidence": confidence.risk_coverage(p, wrong)}
    return result


def released_texts(scorer: Scorer, system: str) -> dict[str, str]:
    return {i.id: i.transcripts[system] for i in scorer.released.items}


def experiment_vote(scorer: Scorer) -> dict[str, Any]:
    texts = {s.id: released_texts(scorer, s.id) for s in scorer.released.systems}
    ours = small_test_texts(scorer)
    texts |= {"our tiny.en": ours["tiny"], "our large-v3-turbo": ours["turbo"]}
    train, test = scorer.by_split["train"], scorer.by_split["test"]
    rates = {}
    for name, found in texts.items():
        bad, n = scorer.words(train, found)
        rates[name] = bad.sum() / n.sum()
    order = sorted(rates, key=rates.__getitem__)
    open_models = [n for n in order if n in OPEN]
    teams = {"best 3 on train": order[:3], "best 5 on train": order[:5], "best 7 on train": order[:7],
             "open models": open_models}
    result: dict[str, Any] = {"rates_on_train": {n: float(rates[n]) for n in order}, "teams": {}}
    for name, members in teams.items():
        voted = {r.id: rover.vote([texts[m][r.id] for m in members]) for r in test}
        best = texts[members[0]]
        result["teams"][name] = {"members": members, "vote": scorer.summary(test, voted),
                                 "best_member": scorer.summary(test, best), **scorer.compare(test, voted, best)}
    return result


# Systems of the benchmark whose weights are public, by the name of their file, beside our two runs.
OPEN = {"whisper_large_v3", "modal_nvidia_parakeet_tdt_0_6b_v3", "our large-v3-turbo", "our tiny.en"}


# ---- 3. contextual biasing -----------------------------------------------------------------------------------------

def experiment_bias(scorer: Scorer) -> dict[str, Any]:
    test = scorer.by_split["test"]
    train_sentences = {s.strip().lower() for r in scorer.by_split["train"] for s in r.written.split(". ")}
    shared = sum(any(s.strip().lower() in train_sentences for s in r.written.split(". ")) for r in test)
    result: dict[str, Any] = {"test_recordings_with_a_sentence_of_train": shared}
    for model in MODELS:
        if not (RUNS / f"{model}_bias_both.jsonl").exists():
            continue
        choice = bias.chosen(model)
        base = texts_of(bias.BASE[model])
        entry = {"dev_wer": bias.dev_rates(model), "chosen_on_dev": choice, "none": scorer.summary(test, base)}
        for name in ("terms", "examples", "both"):
            new = texts_of(f"{model}_bias_{name}")
            if all(r.id in new for r in test):
                entry[name] = {**scorer.summary(test, new), **scorer.compare(test, new, base)}
        result[model] = entry
    return result


# ---- 4. correction with a language model ---------------------------------------------------------------------------

def best_possible(recording: Recording, windows: list[dict[str, Any]]) -> str:
    """The combination of window hypotheses with the fewest word errors. It needs the true text, so it is only a limit."""
    options = [list(dict.fromkeys(h["text"] for h in w["nbest"])) for w in windows]

    def errors(texts: Any) -> int:
        return sum(wer.count(recording.written, " ".join(texts))[:3])

    if np.prod([len(o) for o in options]) <= 625:
        return " ".join(min(itertools.product(*options), key=errors))
    chosen = [o[0] for o in options]
    for _ in range(2):  # long recordings: one window after the other, twice
        for k, option in enumerate(options):
            chosen[k] = min(option, key=lambda t, k=k: errors([*chosen[:k], t, *chosen[k + 1:]]))
    return " ".join(chosen)


def number_guard(windows: list[dict[str, Any]], done: dict[str, Any]) -> str:
    """The guard without its rule about the length. Added after the first look at the test result of tiny.en."""
    if not any(why.startswith("a number") for why in done["refusals"]):
        return done["text"]
    texts = []
    for w, answer in zip(windows, done["answers"], strict=True):
        known = [h["text"] for h in w["nbest"] if h["text"]]
        texts.append(known[0] if correct.guard(known, answer).startswith("a number") else answer)
    return " ".join(t for t in texts if t).strip()


def experiment_correction(scorer: Scorer) -> dict[str, Any]:
    result = {}
    for model in MODELS:
        beams = common.finished(RUNS / f"{model}_beams.jsonl")
        done = common.finished(RUNS / f"{model}_corrected.jsonl")
        test = [r for r in scorer.by_split["test"] if r.id in beams and r.id in done]
        if not test:
            continue
        top = {r.id: beams[r.id]["text"] for r in test}
        oracle = {r.id: best_possible(r, beams[r.id]["windows"]) for r in test}
        raw, guarded = ({r.id: done[r.id][key] for r in test} for key in ("text", "guarded"))
        numbers_only = {r.id: number_guard(beams[r.id]["windows"], done[r.id]) for r in test}
        # an amount counts as reachable when it is right in the text made of the k-th hypotheses, for some k
        ranked = [scorer.amounts(test, {r.id: " ".join(w["nbest"][min(k, len(w["nbest"]) - 1)]["text"]
                                                      for w in beams[r.id]["windows"]) for r in test}) for k in range(5)]
        refusals = Counter(why.split(":")[0] for r in test for why in done[r.id]["refusals"] if why)
        result[model] = {
            "recordings": len(test), "windows": sum(len(beams[r.id]["windows"]) for r in test), "model": LLM,
            "top": scorer.summary(test, top),
            "oracle": {**scorer.summary(test, oracle), **scorer.compare(test, oracle, top)},
            "amounts_right_in_some_hypothesis": sum(any(a.label == KEPT for a in same) for same in zip(*ranked, strict=True)),
            "llm": {**scorer.summary(test, raw), **scorer.compare(test, raw, top)},
            "llm_guarded": {**scorer.summary(test, guarded), **scorer.compare(test, guarded, top)},
            "llm_number_guard": {**scorer.summary(test, numbers_only), **scorer.compare(test, numbers_only, top)},
            "guard_refusals": dict(refusals), "windows_refused": sum(refusals.values()),
            "seconds_of_llm": sum(done[r.id]["seconds"] for r in test)}
    return result


# ---- charts and MLflow ---------------------------------------------------------------------------------------------

def charts(found: dict[str, Any], runs: Path = RUNS) -> list[Path]:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    plt.style.use("dark_background")
    colors = {"tiny": "#5aa9e6", "turbo": "#f4a259"}
    figure, axes = plt.subplots(1, 2, figsize=(11, 4.4))
    for ax, unit in zip(axes, ("word", "entity"), strict=True):
        ax.plot([0, 1], [0, 1], color="#777777", lw=1, ls=":")
        for model, name in MODELS.items():
            for key, style, more in (("test", "-", "raw"), ("test_after_platt", "--", "after Platt scaling")):
                curve = found["confidence"][model][unit][key]["calibration_curve"]
                ax.plot([c["confidence"] for c in curve], [c["right"] for c in curve], style, marker="o", ms=4,
                        color=colors[model], label=f"{name}, {more}")
        ax.set(xlabel="confidence", ylabel="share right", title=f"Calibration, test speakers: {unit}", xlim=(0, 1), ylim=(0, 1))
    axes[0].legend(fontsize=8, frameon=False)
    figure.tight_layout()
    paths = [runs / "calibration.png", runs / "risk_coverage.png"]
    figure.savefig(paths[0], dpi=140)
    figure, axes = plt.subplots(1, 2, figsize=(11, 4.4))
    for model, name in MODELS.items():
        curve = found["confidence"][model]["amount"]["all"]["risk_coverage"]
        axes[0].plot([c["percent_to_person"] for c in curve], [c["wrong_left"] for c in curve], marker="o", ms=4,
                     color=colors[model], label=name)
        for key, style, more in (("risk_coverage_confidence", "-", "confidence"), ("risk_coverage_both", "--", "with second system")):
            curve = found["agreement"]["entity_signal"][model][key]
            axes[1].plot([c["percent_to_person"] for c in curve], [100 * c["wrong_rate_of_kept"] for c in curve], style,
                         marker="o", ms=4, color=colors[model], label=f"{name}, {more}")
    axes[0].set(xlabel="percent of amounts sent to a person", ylabel="wrong amounts left", title="Amounts, all 262 recordings", ylim=(0, None))
    axes[1].set(xlabel="percent of values sent to a person", ylabel="wrong among the rest (%)", title="Entity values, test speakers", ylim=(0, None))
    for ax in axes:
        ax.legend(fontsize=8, frameon=False)
    figure.tight_layout()
    figure.savefig(paths[1], dpi=140)
    return paths


def flat(value: Any, name: str = "") -> dict[str, float]:
    """The numbers of a nested result, with names that MLflow accepts. Long curves stay in the files."""
    if isinstance(value, dict):
        return {k: v for key, inner in value.items() if "curve" not in str(key) and "coverage" not in str(key)
                for k, v in flat(inner, f"{name}.{key}" if name else str(key)).items()}
    if isinstance(value, bool) or not isinstance(value, int | float):
        return {}
    return {"".join(c if c.isalnum() or c in "_-./ " else "_" for c in name): float(value)}


def log(found: dict[str, Any], files: list[Path]) -> list[str]:
    os.environ.setdefault("MLFLOW_ALLOW_FILE_STORE", "true")
    import mlflow
    mlflow.set_tracking_uri(common.TRACKING.as_uri())
    mlflow.set_experiment("speech-detect-correct")
    about = {"seed": common.SEED, "draws": common.DRAWS, "recordings": 262, "test_speakers": 27,
             "models": "faster-whisper tiny.en cpu float32; whisper-large-v3-turbo mps float16"}
    more = {"confidence": {"bins": confidence.BINS, "word_confidence_turbo": "lowest token probability"},
            "agreement": {"size_rule": settings.SIZE_RULE}, "vote": {"method": "word network, majority vote"},
            "bias": {"prompt_tokens_at_most": bias.LIMIT, "built_from": "train speakers", "chosen_on": "dev speakers"},
            "correction": {"language_model": LLM, "beams": 5, "temperature": 0}}
    ids = []
    for name, value in found.items():
        if name not in more:
            continue
        path = common.save(f"result_{name}.json", value)
        with mlflow.start_run(run_name=name) as run:
            mlflow.log_params({**about, **more[name]})
            mlflow.log_metrics(flat(value))
            mlflow.log_artifact(str(path))
            if name == "bias":
                mlflow.log_artifact(str(RUNS / "prompts.json"))
            if name == "correction":
                mlflow.log_text(correct.RULES, "prompt.txt")
            for file in files if name == "confidence" else []:
                mlflow.log_artifact(str(file))
            ids.append(run.info.run_id)
    return ids


def main() -> None:
    scorer = Scorer()
    found = {"splits": {s: {"recordings": len(rows), "speakers": len({r.speaker for r in rows}),
                            "amounts": sum(len(scorer.items[r.id].true_quantities) for r in rows)}
                        for s, rows in scorer.by_split.items()},
             "small_test": {m: {"test": scorer.summary(scorer.by_split["test"], texts),
                                "all": scorer.summary(scorer.everything, texts)}
                            for m, texts in small_test_texts(scorer).items()},
             "texts_with_confidence": {m: scorer.summary(scorer.by_split["test"], texts_of(f"{m}_words")) for m in MODELS}}
    for name, step in (("confidence", experiment_confidence), ("agreement", experiment_agreement),
                       ("vote", experiment_vote), ("bias", experiment_bias), ("correction", experiment_correction)):
        found[name] = step(scorer)
        print(name, "scored", flush=True)
    files = charts(found)
    found["mlflow_runs"] = log(found, files)
    common.save("results.json", found)
