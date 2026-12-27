"""Write RESULTS.md and results.html from the saved numbers. Every number comes from results.json."""

import html
import json
import tomllib
from collections.abc import Sequence
from typing import Any

from . import PROJECT, settings

COMMANDS = """cd small-test
PY=~/.venvs/speech-units-check/bin/python
$PY -m speechaudio freeze      # stops if the rules changed
$PY -m speechaudio run         # transcribes only what is missing (both models)
$PY -m speechaudio score       # scores all systems, writes results.json
$PY -m speechaudio report      # writes RESULTS.md and results.html
$PY -m pytest -q -p no:cacheprovider tests"""
# The frozen scoring also counts by accent. No table shows that.
FIELDS = {"domain": "Domain", "difficulty": "Difficulty"}
Table = tuple[list[str], list[list[str]]]


def pct(value: float | None, digits: int = 1) -> str:
    return "n/a" if value is None else f"{100 * value:.{digits}f}%"


def name(system: str) -> str:
    return settings.OURS.get(system, system)


def archived() -> set[str]:
    """The released systems that the benchmark's current list no longer holds: group "extra" in systems.toml."""
    systems = tomllib.loads((PROJECT / "systems.toml").read_text(encoding="utf-8"))["system"]
    return {s["id"] for s in systems if s["group"] == "extra"}


def where_the_transcripts_come_from(results: dict[str, Any]) -> str:
    released, old = results["data"]["released_systems"], len(archived() & set(results["systems"]))
    return (f"The makers of the benchmark made the released transcripts, between May and October 2026, with the "
            f"settings that each of their files records. These services change, so a row describes a system as it "
            f"was on that day, not as it is now. ‡ marks {old} of the {released} systems that the benchmark's "
            f"current list of {released - old} no longer holds: their transcripts come from its folder of the paper, "
            f"or from an older copy of the benchmark (its GitHub repository, commit ee178c2).")


def ranking(results: dict[str, Any]) -> Table:
    old = archived()
    rows = []
    for system, s in sorted(results["systems"].items(), key=lambda pair: (pair[1]["wer"]["value"], pair[0])):
        w, a = s["wer"], s["amounts"]
        weak = " †" if system in results["released_pooled"]["systems_left_out"] else ""
        marks = (" ‡" if system in old else "") + weak
        rows.append([str(s["rank_by_wer"]), name(system) + marks, pct(w["value"], 2),
                     f"{pct(w['low'])} to {pct(w['high'])}", pct(s["wer_spoken"]),
                     f"{pct(s['wer_lower_of_both'])} (rank {s['rank_by_wer_lower_of_both']})", str(s["rank_by_amounts"]),
                     f"{a['wrong']} of {a['all']}", pct(a["value"]), f"{pct(a['low'])} to {pct(a['high'])}",
                     str(a["silent"]), str(a["visible"]), str(a["wrong_every_digit"]),
                     str(a.get("wrong_by_the_benchmark", "not judged"))])
    return ["Rank by word errors", "System", "Word error rate (written form)", "95% interval", "Against the spoken form",
            "Lower of both forms (added later)", "Rank by amounts", "Wrong amounts", "Amount error rate", "95% interval",
            "Silent", "Visible", "Wrong if every digit counts", "Wrong by the benchmark's decision"], rows


def our_runs(results: dict[str, Any]) -> Table:
    rows = []
    for system in settings.OURS:
        s = results["systems"][system]
        r = s["run"]
        rows.append([name(system), r["device"], r["precision"], f"{r['finished']} of {results['data']['recordings']}",
                     str(r["failed_calls"]), f"{r['compute_seconds'] / 60:.1f} min", f"{r['audio_seconds'] / 3600:.2f} h",
                     f"{r['times_faster_than_the_audio']:.0f} times", r["library"], r["version"][:12]])
    return ["Model", "Device", "Precision", "Recordings", "Failed calls", "Compute", "Audio", "Faster than the audio",
            "Library", "Model version"], rows


def by_type(results: dict[str, Any]) -> Table:
    rows = []
    for system in settings.OURS:
        types = results["systems"][system]["by_type"]
        rows.append([name(system), *(f"{types[t]['wrong']} of {types[t]['all']}"
                                     for t in ("money", "percentage", "measurement"))])
    return ["Model", "Money", "Percentages", "Measurements with a unit"], rows


def group_table(results: dict[str, Any], field: str) -> Table:
    tables = [results["systems"][system]["groups"][field] for system in settings.OURS]
    rows = []
    for group, first in tables[0].items():
        cells = [group, str(first["recordings"]), str(first["speakers"])]
        for table in tables:
            cells += [pct(table[group]["wer"]), f"{table[group]['amounts_wrong']} of {table[group]['amounts']}" if table[group]["amounts"]
                      else "no amounts"]
        rows.append(cells)
    return [FIELDS[field], "Recordings", "Speakers", "tiny.en: word error rate", "tiny.en: wrong amounts",
            "large-v3-turbo: word error rate", "large-v3-turbo: wrong amounts"], rows


def what_happened(example: dict[str, Any]) -> str:
    if example["label"] != "silent":
        return f"Visible error: {example['reason']}"
    factor = example["factor"]
    if factor >= 2:
        return f"Silent error: {factor:,.3g} times too much"
    if 0 < factor <= 0.5:
        times = 1 / factor
        return f"Silent error: {times:,.0f} times too small" if times >= 100 else f"Silent error: {times:.3g} times too small"
    return f"Silent error: {abs(factor - 1):.1%} too {'much' if factor > 1 else 'small'}"


def limits(results: dict[str, Any]) -> list[str]:
    d = results["data"]
    return [
        "One public test (VoiceCodeBench), in English. Another test can give another order.",
        "Clean speech, read aloud from a script. Real calls are noisier, and people speak differently when they do not read.",
        "No live calls, no streaming and no phone sound were tested.",
        "We ran only two models, both open. The other transcripts were made and released by the benchmark.",
        f"There are only {d['amounts']} true amounts. One amount more or less moves the amount error rate by "
        f"{100 / d['amounts']:.1f} points, so neighbours in the ranking are not really different.",
        "All systems heard the same recordings, and many speakers read several of them. The intervals respect the "
        "speakers. They do not show how much a model changes from run to run: each model ran once.",
        "The word error rate depends on the normalization and on the form of the reference. A system that writes "
        "numbers as words loses many places against the written form, although it heard them right.",
        "Some silent labels are too strict or do not look right to a reader. When the word dollars is missing, or when a "
        "number is broken in two, the program reads only the part that has a unit: for \"947 and 20 cents\" it reads 20 "
        "cents. Examples 1, 3 and 5 show such broken numbers. The program also does not accept \"13.3 in\" "
        "for 13.3 inches. Whether a whole sentence sounds plausible was not judged.",
        "In one recording (legal_insurance_government_027) the transcripts of many systems show that the speaker repeats "
        "parts of the amount. The only wrong amount of large-v3-turbo is there.",
        "The speech models may have seen similar texts in training. We cannot check that.",
        "The rules also planned a table by accent. The public version leaves it out, because most of those groups hold "
        "very few speakers and the benchmark's data card warns against conclusions about groups of speakers.",
        f"Healthcare is left out: the 35 recordings of that domain and 3 recordings of clinic billing calls. So "
        f"{d['recordings']} recordings are scored, and not the 265 that were downloaded.",
        "No person listened to the recordings or checked the labels. The program alone decided what is a silent error.",
        "The checks of the older program one folder up (a second system, a risk list) were not run here."]


def agreement(results: dict[str, Any]) -> str:
    a = results["benchmark_agreement"]
    return (f"The benchmark released its own decision, right or wrong, for each amount. Our program decides the same in "
            f"{a['readings'] - a['different']:,} of {a['readings']:,} cases ({pct(1 - a['different'] / a['readings'])}). "
            f"In {a['only_below_half_a_percent']} of the {a['different']} other cases only cents are wrong, and the rule of "
            f"0.5% forgives them. In {a['ours_wrong_benchmark_right']} cases our program is stricter than the benchmark, "
            f"mostly because the word dollars is missing or the number is broken in two. The command "
            f"`score` writes all cases to `disagreements.json`, which is not part of this repository.")


def about_the_word_ranking(results: dict[str, Any]) -> str:
    s = results["systems"]
    live, nova = s["openai_gpt_live_transcribe_streaming"], s["deepgram_nova3"]
    turbo = s["ours_whisper_large_v3_turbo"]
    published = results["published_wer_on_300_recordings"]
    return (f"Read the rank by word errors with care: it also measures how a system writes numbers. "
            f"`openai_gpt_live_transcribe_streaming` has {pct(live['wer']['value'])} against the written form and "
            f"{pct(live['wer_spoken'])} against the spoken form. `deepgram_nova3` has {pct(nova['wer']['value'])} and "
            f"{pct(nova['wer_spoken'])}; the benchmark itself publishes {pct(published['deepgram_nova3'])} for it, with its own "
            f"method and on all 300 recordings. So we added one column after the run: for each recording, the reference form "
            f"that gives the lower rate. There, large-v3-turbo has {pct(turbo['wer_lower_of_both'])} and rank "
            f"{turbo['rank_by_wer_lower_of_both']} of {len(s)}.")


def main_points(results: dict[str, Any]) -> list[str]:
    n = len(results["systems"])
    points = []
    for system in settings.OURS:
        s = results["systems"][system]
        w, a = s["wer"], s["amounts"]
        shared = sum(other["rank_by_amounts"] == s["rank_by_amounts"] for other in results["systems"].values()) > 1
        points.append(f"{name(system)}: word error rate {pct(w['value'], 2)} (95% interval {pct(w['low'])} to "
                      f"{pct(w['high'])}), rank {s['rank_by_wer']} of {n}. Wrong amounts: {a['wrong']} of {a['all']} "
                      f"({pct(a['value'])}, interval {pct(a['low'])} to {pct(a['high'])}), {'shared ' if shared else ''}rank {s['rank_by_amounts']} of "
                      f"{n}. Silent errors among them: {a['silent']}. If every digit counts: {a['wrong_every_digit']} wrong.")
    p = results["released_pooled"]
    points.append(f"{p['systems']} released systems together: {p['wrong']} of {p['readings']:,} readings wrong "
                  f"({pct(p['wrong'] / p['readings'])}). {p['silent']} are labelled silent, on "
                  f"{p['different_amounts_silent']} different amounts. The benchmark's own decision also calls "
                  f"{p['silent_confirmed']} of them wrong, on {p['different_amounts_silent_confirmed']} different amounts. "
                  f"{len(p['systems_left_out'])} systems are not in this count, because they got fewer than half of the "
                  "amounts right.")
    turbo = results["systems"]["ours_whisper_large_v3_turbo"]
    points.append(f"The rank by word errors depends on how a system writes numbers. With a kinder count, added after the "
                  f"run, large-v3-turbo falls to rank {turbo['rank_by_wer_lower_of_both']}. See the note above the big table.")
    points.append("Trust the count of wrong amounts more than the split into silent and visible. A second agent read all "
                  "11 silent labels of tiny.en: in 6 of them the model wrote a number in broken pieces, which a reader "
                  "would notice.")
    return points


def _day(stamp: str) -> str:
    """The day of a time stamp. The report shows days; the run folder keeps the full times."""
    return stamp[:10]


def frozen() -> str:
    f = json.loads((settings.RUNS / "freeze.json").read_text(encoding="utf-8"))
    rule = next(iter(f["rules"]["sha256"].values()))
    text = (f"The rules were frozen on {_day(f['rules']['frozen_at'])}, before our runs (SHA-256 `{rule}`). The scoring "
            f"code and the data were frozen on {_day(f['scoring']['frozen_at'])}, before the first score.")
    repairs = [(stage, repair) for stage in f for repair in f[stage]["repairs"]]
    if not repairs:
        return text + " Nothing was changed after that."
    return text + " Changes after that: " + " ".join(
        f"({i}) {_day(repair['at'])}, {', '.join(repair['files'])}: {repair['why']}"
        for i, (_, repair) in enumerate(repairs, 1))


def md_table(table: Table) -> str:
    head, rows = table
    clean = [[cell.replace("|", "/").replace("\n", " ") for cell in row] for row in rows]
    return "\n".join(["| " + " | ".join(head) + " |", "|" + "---|" * len(head),
                      *("| " + " | ".join(row) + " |" for row in clean)])


def sections(results: dict[str, Any]) -> list[tuple[str, list[Any]]]:
    """The report as headings with paragraphs (str), lists (list), tables (tuple) and code (dict)."""
    d = results["data"]
    examples: Table = (["#", "Recording", "Model", "True amount", "Spoken text", "What the model wrote", "Result"],
                       [[str(i), e["recording"], name(e["system"]), e["true"], e["said"], e["written"] or "(nothing)",
                         what_happened(e)] for i, e in enumerate(results["examples"], 1)])
    return [
        ("What came out", [main_points(results)]),
        ("What was run", [
            f"Two open speech models ran on a laptop on {d['recordings']} public recordings by {d['speakers']} speakers "
            f"({d['audio_seconds'] / 3600:.2f} hours of audio). The same program then scored them beside "
            f"{d['released_systems']} speech systems whose transcripts the benchmark had already released.",
            our_runs(results),
            f"Recordings, texts and released transcripts: VoiceCodeBench by BeSimple AI, commit 8edfa39 "
            f"(https://arxiv.org/abs/2608.28916). It holds {d['recordings_in_the_test']} recordings. {d['refused']} are "
            f"refused: 35 of the healthcare domain and 3 clinic billing calls. The {d['amounts']} amounts are money, "
            f"percentages and numbers with a unit. {d['amounts_left_out']} amounts were left out because the reader "
            "cannot read them.",
            where_the_transcripts_come_from(results),
            f"Word error rate: {results['normalizer']}, then jiwer. Intervals resample the speakers, "
            f"{results['draws']:,} times. When all speakers give the same answer, the table shows the Wilson interval.",
            frozen()]),
        ("All systems on the same recordings", [
            "A silent error is a wrong amount that still looks right (another size, the same kind of unit). A visible error is "
            "missing, broken, or has another unit. A difference of at most 0.5% is no error. One column shows the count "
            "when each digit must be right. Equal rates share a rank. The names of the released systems are the names of "
            "their files. † fewer than half of the amounts right. ‡ no longer in the benchmark's current list of "
            "systems.",
            about_the_word_ranking(results), ranking(results),
            agreement(results)]),
        ("Five examples of a wrong amount", [
            "Chosen by a rule that was fixed before the run: our two models only, silent errors first, the largest first, each "
            "recording once. The size of the error in examples 1, 3 and 5 is not real: the model wrote the number in pieces, and "
            "the program compared only one piece (for example 1, only the 20 cents).", examples]),
        ("Our two models by group", [
            by_type(results), *(group_table(results, field) for field in FIELDS),
            "No group here has fewer than 5 speakers. Still, read the groups as a description only."]),
        ("Limits", [limits(results)]),
        ("Repeat it", [{"code": COMMANDS}, "The rules stand in `rules/RULES-v1.md`. The program writes logs, labels and "
                       "numbers to `~/.local/share/speech-units-check/runs/small-test/`. They are not part of this repository."]),
    ]


TITLE = "Small speech test: two open models on public recordings"
ABOUT = "Personal project, not peer-reviewed. Built with coding agents."


def markdown(results: dict[str, Any]) -> str:
    parts = [f"# {TITLE}", f"{ABOUT} Scored on {_day(results['scored_at'])}."]
    for heading, blocks in sections(results):
        parts.append(f"## {heading}")
        for block in blocks:
            if isinstance(block, list):
                parts.append("\n".join(f"- {point}" for point in block))
            elif isinstance(block, tuple):
                parts.append(md_table(block))
            elif isinstance(block, dict):
                parts.append(f"```bash\n{block['code']}\n```")
            else:
                parts.append(block)
    return "\n\n".join(parts) + "\n"


STYLE = """:root{color-scheme:dark}
*{box-sizing:border-box}
body{margin:0;background:#0f1318;color:#e3e8ee;font:16px/1.55 system-ui,sans-serif}
main{max-width:1440px;margin:0 auto;padding:32px 20px 64px}
h1{font-size:28px;line-height:1.25;margin:0 0 4px}h2{font-size:20px;margin:40px 0 10px;color:#fff}
p,li{max-width:80ch}.muted{color:#a3afbd}
.wide{overflow-x:auto;margin:14px 0;border:1px solid #2b3440;border-radius:8px}
table{border-collapse:collapse;width:100%;font-size:13px;background:#151b22}
th,td{padding:6px 7px;text-align:left;vertical-align:top;border-bottom:1px solid #2b3440}
th{background:#1d2530;color:#c9d4e0;font-weight:600}
td{font-variant-numeric:tabular-nums}tr:last-child td{border-bottom:0}
tr.ours td{background:#17324a;color:#fff}
code,pre{font-family:ui-monospace,Menlo,monospace;font-size:13.5px;overflow-wrap:anywhere}
code{background:#1d2530;padding:1px 5px;border-radius:4px;color:#d5e6f7}
pre{background:#0a0d11;border:1px solid #2b3440;border-radius:8px;padding:14px;overflow-x:auto;color:#d5e6f7}
a{color:#7cc0ff}"""


def _inline(text: str) -> str:
    pieces = html.escape(text).split("`")
    return "".join(f"<code>{piece}</code>" if i % 2 else piece for i, piece in enumerate(pieces))


def _html_table(table: Table, mark: Sequence[str]) -> str:
    head, rows = table
    body = "".join(f"<tr{' class=ours' if any(cell in mark for cell in row) else ''}>"
                   + "".join(f"<td>{_inline(cell)}</td>" for cell in row) + "</tr>" for row in rows)
    return (f"<div class=wide tabindex=0><table><thead><tr>{''.join(f'<th scope=col>{_inline(h)}</th>' for h in head)}"
            f"</tr></thead><tbody>{body}</tbody></table></div>")


def page(results: dict[str, Any]) -> str:
    parts = []
    for heading, blocks in sections(results):
        parts.append(f"<h2>{_inline(heading)}</h2>")
        for block in blocks:
            if isinstance(block, list):
                parts.append("<ul>" + "".join(f"<li>{_inline(point)}</li>" for point in block) + "</ul>")
            elif isinstance(block, tuple):
                marked = list(settings.OURS.values()) if block[0][0].startswith("Rank") else []
                parts.append(_html_table(block, marked))
            elif isinstance(block, dict):
                parts.append(f"<pre>{html.escape(block['code'])}</pre>")
            else:
                parts.append(f"<p>{_inline(block)}</p>")
    return (f"<!DOCTYPE html>\n<html lang=en><head><meta charset=utf-8><meta name=viewport "
            f"content='width=device-width,initial-scale=1'><title>{TITLE}</title><style>{STYLE}</style></head><body><main>"
            f"<h1>{TITLE}</h1><p class=muted>{ABOUT} Scored on {_day(results['scored_at'])}.</p>"
            + "\n".join(parts) + "</main></body></html>\n")


def build() -> None:
    results = json.loads((settings.RUNS / "results.json").read_text(encoding="utf-8"))
    (settings.HERE / "RESULTS.md").write_text(markdown(results), encoding="utf-8")
    (settings.HERE / "results.html").write_text(page(results), encoding="utf-8")
    print("wrote RESULTS.md and results.html")
