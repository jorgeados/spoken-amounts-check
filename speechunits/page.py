"""Build the result page: one dark, self-contained HTML file. It reads the saved results and nothing else.

A page about invented data can never look like a result. It has a banner, a badge on every section, and none of the
sentences that only the page about the released transcripts may claim.
"""

import json
from collections.abc import Callable, Mapping
from html import escape
from pathlib import Path
from string import Template
from typing import Any

from .chart import chart
from .config import Config
from .render import bullets, factor, interval, measured, percent, points, questions, table
from .score import EVERY_DIGIT, HALF_PERCENT

TEMPLATE = Path(__file__).with_name("page.html")
Numbers = Mapping[str, Any]
QUESTION = "Does the wrong amount still look right?"
VOICE_ARENA = "https://voicearena.com/entity-bench/leaderboard"
CLAIM = ("We found no public count, in human speech, of how many wrong spoken amounts still look right, or of how "
         "many a second speech system catches. So this page gives a first count on the transcripts released by "
         "VoiceCodeBench.")
WORDS = {
    "Quantity": "Money, a percentage, or a number with a unit. The sentences on this page also say “amount” for it.",
    "Reading": "One quantity in one transcript. One quantity in 22 systems gives 22 readings.",
    "Silent error": "The written quantity is wrong, but it is still a valid quantity of the same kind. The speaker "
                    "said “fifteen bar” and the transcript says “50 bar”. No program notices it.",
    "Visible error": "The quantity is missing, broken, or of another kind. A simple program can notice it.",
    "Check": "A cheap step that decides if the caller must confirm a quantity.",
    "Needless question": "The check asks, but the quantity was right.",
}
VERDICTS = {
    "beats random": "Beats random",
    "useless": "Useless: it does not beat random",
    "cannot tell": "Cannot tell: the gain could be zero",
    "nothing to catch": "Nothing to catch",
}
CREDITS = (
    '<a href="https://arxiv.org/abs/2608.28916">VoiceCodeBench</a> made the recordings, the true values and the '
    "transcripts that are counted here. Its paper recommends a check on amounts before an action. The files are on "
    '<a href="https://huggingface.co/datasets/besimple-ai/voice-code-bench">Hugging Face</a> under the MIT licence.',
    f'<a href="{VOICE_ARENA}">Voice Arena</a> is the closest work. It shows how often its ten best systems agree on '
    "spoken amounts, in seven English accents.",
    '<a href="https://kclpure.kcl.ac.uk/ws/files/352269625/Final_manuscript.pdf">Medical dictation studies</a> have '
    "used an error class since 2001 for errors that change the meaning in a way that is not obvious. The link leads "
    "to one of 2025. The idea of a silent error is theirs, not ours.",
    '<a href="https://github.com/salimkt/claimcall">claimcall</a> counts “silent errors” in simulated calls, with and '
    "without reading the values back.",
    '<a href="https://github.com/LucaDeAng/spoken-entities-it">spoken-entities-it</a> counts “silent wrong” values in '
    "synthetic Italian speech, and tests validators.",
)
LIMITS = (
    "The recordings are clean and read aloud from a script, in English. Real calls may be worse.",
    "The claim covers these released systems and no others. Systems change, and a new version can do better.",
    "All systems hear the same recordings, so their errors are not independent. The intervals respect that.",
    "One released transcript stands for each system. We did not measure how much a system changes from run to run.",
    "The check compares two finished transcripts. A live call would need both systems at once.",
    "The data card of the benchmark warns against conclusions about groups of speakers. So there is no result by "
    "accent.",
)


class Page:
    """The sections of the page, in their order."""

    def __init__(self, results: Numbers, config: Config) -> None:
        self.results = results
        self.config = config
        self.data = results["data"]
        self.invented = bool(self.data["invented"])
        self.numbers = results["by_size_rule"][results["size_rule"]]
        self.all = self.numbers["all"]

    def card(self, title: str, *content: str) -> str:
        badge = '<span class="badge">invented data</span>' if self.invented else ""
        return f'<section class="card"><h2>{title}{badge}</h2>{"".join(content)}</section>'

    def top(self) -> str:
        """The limit line, the closest work, the headline and the plain counts."""
        banner = limit = ""
        if self.invented:
            banner = ('<div class="banner" role="note"><strong>INVENTED DATA</strong>Nobody said these sentences, and '
                      "no speech system wrote these transcripts. This page shows how the program works. Its numbers "
                      "are no result.</div>")
            limit = ("Invented transcripts in the layout of VoiceCodeBench. No recording and no speech system stands "
                     "behind them.")
        else:
            limit = ("Transcripts released by VoiceCodeBench, clean recordings. Other people made the recordings and "
                     "the transcripts. We only count.")
        words = "".join(f"<dt>{word}</dt><dd>{meaning}</dd>" for word, meaning in WORDS.items())
        return (f'{banner}<p class="limit">{limit}</p><h1>{QUESTION}</h1>'
                f'<p class="quiet">Closest work: <a href="{VOICE_ARENA}">Voice Arena</a> shows how often its ten best '
                f"systems agree on spoken amounts. It tests no check.</p>{self.headline()}"
                f"{'' if self.invented else f'<p>{CLAIM}</p>'}"
                f'<details><summary>What the words mean</summary><dl class="words">{words}</dl></details>')

    def headline(self) -> str:
        """The sentence that was fixed before the run, and the counts behind its three numbers."""
        labels, second = self.all["labels"]["all"], self.all["second_system"]
        silent, catch, needless = labels["silent_share"], second["catch"], second["needless_per_100"]
        counts = second["counts"]
        sentence = (f"Of {labels['wrong']:,} wrong amounts from {self.all['systems']} speech systems, "
                    f"{percent(silent['value'])} still looked right. Asking a second system caught "
                    f"{percent(catch['value'])} of those, for {questions(needless['value'])} needless questions per "
                    "100 amounts.")
        tiles = (
            (percent(silent["value"]), "of the wrong amounts still looked right",
             f"{labels['silent']:,} of {labels['wrong']:,} wrong readings. "
             f"95% interval {interval(silent, 'by_speaker', True)}"),
            (percent(catch["value"]), "of these silent errors were caught by a second system",
             f"{counts['caught']:,} of {counts['silent']:,}, over {second['pairs']:,} pairs of systems. "
             f"95% interval {interval(catch, 'by_speaker', True)}"),
            (questions(needless["value"]), "needless questions per 100 amounts",
             f"That is {questions(second['price']['value'])} for each silent error caught. "
             f"95% interval {interval(needless, 'by_speaker', False)} per 100"))
        boxes = "".join(f'<div class="tile"><div class="number">{number}</div><div class="label">{label}</div>'
                        f'<div class="quiet">{detail}</div></div>' for number, label, detail in tiles)
        return (f'<p class="headline">{"Invented example: " if self.invented else ""}{sentence}</p>'
                f'<div class="tiles">{boxes}</div>')

    def checks(self) -> str:
        second, risk = self.all["second_system"], self.all["risk_list"]

        def row(name: str, color: str, check: Numbers) -> list[str]:
            return [f'<span class="key" style="background:var({color})"></span>{name}',
                    measured(check["catch"]), measured(check["needless_per_100"], as_percent=False),
                    measured(check["price"], as_percent=False),
                    f'<span class="value">{percent(check["random_catch"]["value"])} caught</span><span class="range">'
                    f'{questions(check["random_needless_per_100"]["value"])} needless per 100</span>',
                    VERDICTS[check["verdict"]]]

        both = second["same_wrong_quantity_from_two_companies"]
        return self.card(
            "Errors caught against needless questions",
            "<figure><figcaption>One dot for each check, with its 95% intervals by speaker. Higher is better, and "
            "further left is cheaper. A check is only worth something above the dashed line.</figcaption>",
            chart(second, risk), "</figure>",
            bullets(("<strong>Second system</strong>: it asks when two systems from different companies wrote "
                     "different quantities. It doubles the cost of speech recognition.",
                     "<strong>Risk list</strong>: it asks when the quantity has cents, a decimal point, or a number "
                     "such as 13 or 30. It costs nothing.")),
            table("All ranges are 95% intervals. “By speaker” resamples the speakers, “by sentence” resamples the "
                  "recordings.",
                  ["Check", "Silent errors caught", "Needless questions per 100 amounts",
                   "Needless questions for each error caught", "Asking at random, equally often", "Verdict"],
                  [row("Second system", "--second", second), row("Risk list", "--risk", risk)]),
            f"<p>Every ordered pair of systems from different companies counts once: {second['pairs']:,} pairs. The "
            f"number above pools all of them. The plain average of the {second['pairs_with_a_silent_error']:,} pairs "
            f"that have a silent error is {percent(second['plain_average_of_pairs'])}.</p>",
            f"<p>In {both:,} different quantities, systems of two companies wrote the same wrong quantity. A second "
            "system cannot help there.</p>")

    def example(self) -> str:
        example = self.numbers["example"]
        title = "The biggest silent error, picked by rule"
        if example is None:
            return self.card(title, "<p>There is no silent error to show.</p>")
        rows = (
            ("The speaker said", escape(example["said"])),
            ("The true quantity", escape(example["true"])),
            ("The transcript says", escape(example["written"])),
            ("Size of the error", factor(example["factor"])),
            ("A second system wrote", escape(example["second"]) or "nothing at this place"),
            ("The check", "It asks, because the second system disagrees" if example["second_asks"] else
             "It stays silent, because the second system wrote the same wrong quantity"),
            ("All other companies", f"{example['others_that_disagree']} of {example['others']} systems wrote another "
             "quantity here, or none"))
        return self.card(title, '<dl class="example">',
                         *(f"<dt>{name}</dt><dd>{text}</dd>" for name, text in rows), "</dl>")

    def amounts(self) -> str:
        names = {"money": "Money", "percentage": "Percentages", "measurement": "Measurements with units", "all": "All"}
        rows = []
        for key, name in names.items():
            n = self.all["labels"][key]
            rows.append([name, f"{n['readings']:,}", f"{n['wrong']:,}", f"{n['silent']:,}", f"{n['visible']:,}",
                         f"{n['quantities_silent']:,} of {n['quantities']:,}", measured(n["silent_share"])])
        sizes = self.all["sizes"]
        middle = "" if sizes["middle"] is None else (
            f"<p>The middle silent error is {factor(sizes['middle']).removesuffix(' much')} much or too small. Half of "
            "them are bigger.</p>")
        reasons = ", ".join(f"{name} ({count:,})" for name, count in self.all["visible_reasons"].items()) or "none"
        return self.card(
            "Which amounts go wrong, and by how much",
            table(f"Readings of {self.all['systems']} systems from {self.all['companies']} companies.",
                  ["Type", "Readings", "Wrong", "Silent", "Visible", "Different quantities with a silent error",
                   "Silent errors among the wrong ones"], rows, numbers_from=1),
            "<h3>How big the silent errors are</h3>",
            table("Three times too much and three times too small count as the same size.",
                  ["Written size against true size", "Silent errors"],
                  [[name.capitalize(), f"{count:,}"] for name, count in sizes["steps"].items()], numbers_from=1),
            middle, f'<p class="quiet">Why the visible errors are visible: {reasons}.</p>')

    def size_rules(self) -> str:
        """Both answers to "when is a wrong size an error?", because the choice changes every number."""
        by_rule = self.results["by_size_rule"]
        rules = {HALF_PERCENT: "A difference of at most 0.5% is no error",
                 EVERY_DIGIT: "In the same unit, every digit counts"}

        def row(title: str, cell: Callable[[Numbers], str]) -> list[str]:
            return [title, *(cell(by_rule[rule]) for rule in rules)]

        small = by_rule[EVERY_DIGIT]["all"]["sizes"]["steps"]["off by up to 0.5%"]
        return self.card(
            "When is a wrong size an error?",
            table("The left rule is the one we started with. The right rule allows 0.5% only after a conversion.",
                  ["", *(f"{text}{' (used on this page)' if rule == self.results['size_rule'] else ''}"
                         for rule, text in rules.items())],
                  [row("Wrong readings", lambda n: f"{n['all']['labels']['all']['wrong']:,}"),
                   row("Silent errors", lambda n: f"{n['all']['labels']['all']['silent']:,}"),
                   row("Different quantities with a silent error", lambda n: f"{n['gate']['different_quantities']:,}"),
                   row("Silent errors among the wrong readings",
                       lambda n: measured(n["all"]["labels"]["all"]["silent_share"])),
                   *(row(title, cell) for title, cell in SECOND_SYSTEM_ROWS)]),
            f"<p>Under the right rule, {small:,} silent errors are off by at most 0.5%. The left rule calls them "
            "right. A wrong number of cents in a large amount is such a case.</p>")

    def groups(self) -> str:
        """The result with and without the extra systems, and the ten best in counts only."""
        main, ten = self.numbers["main"], self.numbers["ten_best"]
        extra = self.all["systems"] - main["systems"]
        best, counts = ten["labels"]["all"], ten["second_system"]["counts"]
        rows = [["Silent errors among the wrong readings",
                 *(measured(group["labels"]["all"]["silent_share"]) for group in (self.all, main))]]
        rows += [[title, *(cell({"all": group}) for group in (self.all, main))] for title, cell in SECOND_SYSTEM_ROWS]
        return self.card(
            "Does the choice of systems change the answer?",
            table("The extra systems are older, and they may be weaker. So both results stand here.",
                  ["", f"All {self.all['systems']} averaged systems",
                   f"Without the {extra} extra systems ({main['systems']})"], rows),
            f"<h3>Among the {ten['systems']} best systems</h3>",
            "<p>Nobody would buy a weak second system. The best systems make few errors, so here are counts and no "
            f"percentages. They have {best['silent']:,} silent errors in {best['readings']:,} readings, on "
            f"{best['quantities_silent']:,} different quantities. Over their {ten['second_system']['pairs']:,} pairs, "
            f"the second system asked about {counts['caught']:,} of {counts['silent']:,} silent errors, and it asked "
            f"{counts['needless']:,} needless questions in {counts['readings']:,} readings.</p>")

    def gate(self) -> str:
        gate, finding = self.numbers["gate"], self.numbers["finding"]
        if finding["finding"]:
            verdict = ("There is something to publish: the second system beats asking at random, and the interval of "
                       "its catch rate is at most 50 points wide.")
        else:
            verdict = f"There is no finding to publish, because {' and '.join(finding['why_not'])}."
        return self.card(
            "The stop rule, fixed before the run",
            f"<p>The project goes on only if {gate['limit']} or more different quantities have a silent error. There "
            f"are <strong>{gate['different_quantities']}</strong>. {gate['what_happens']}</p><p>{verdict}</p>",
            "<p>On invented data this rule decides nothing. It stands here to show that the program applies it.</p>"
            if self.invented else "")

    def names(self) -> str:
        """An open decision: may the page name the companies whose systems were wrong?"""
        left_out = self.data["systems"] - self.all["systems"]
        pooled = (f"<p>{self.all['systems']} systems of {self.all['companies']} companies are averaged, and {left_out} "
                  f"more {'is' if left_out == 1 else 'are'} left out of the averages. This page names no company, "
                  "because it is about checks and no ranking. The source lists all systems by name.</p>")
        named = table("A system with fewer than half of the quantities right is in no average.",
                      ["System", "Company", "Readings", "Kept", "Silent", "Visible", "Averaged"],
                      [[escape(s["id"]), escape(s["company"]), f"{s['readings']:,}", f"{s['kept']:,}",
                        f"{s['silent']:,}", f"{s['visible']:,}", "yes" if s["averaged"] else "no"]
                       for s in self.numbers["by_system"]], numbers_from=2)
        if "company_names" not in self.config.side_by_side:
            return self.card("The systems", named if self.config.company_names == "named" else pooled)
        return self.card(
            "Open decision: may the page name the companies?",
            '<p class="quiet">Both options are shown. A page with results shows one of them.</p><div class="options">',
            f'<div class="option"><h3>Option A, recommended: pooled</h3>{pooled}</div>',
            f'<div class="option"><h3>Option B: by name</h3>{named}</div></div>')

    def predictions(self) -> str:
        write = {"percent": percent, "questions": questions, "points": points}
        rows = []
        for p in self.numbers["predictions"]:
            if self.invented:
                outcome = "Not tested"
            elif p["came_true"] is None:
                outcome = "Cannot tell"
            else:
                outcome = "Came true" if p["came_true"] else "Did not come true"
                outcome += "" if p["sure"] else ", but the interval leaves it open"
            rows.append([p["text"], write[p["unit"]](p["value"]), outcome])
        note = " Invented data cannot test them." if self.invented else ""
        return self.card(
            "What we expected, written before the run",
            table(f"The predictions are frozen with the rules. The numbers in them are our estimates.{note}",
                  ["Prediction", "Invented number" if self.invented else "Measured", "What happened"], rows))

    def tested(self) -> str:
        planted, freeze, agreement = self.results["planted"], self.results["freeze"], self.results["agreement"]
        items = [
            f"{planted['pairs']} planted transcript pairs with known labels were written before the reader, and three "
            f"were made harder later. The program labels {planted['right']} of them right, and it calls "
            f"{planted['hidden']} of their silent errors “kept”. The tests also run broken copies of the program on "
            "these pairs, and every broken copy must fail.",
            f"The rules, the checks and the predictions were frozen on {escape(freeze['frozen_on'])}, before a "
            f"transcript was scored: {freeze['rule_files']} rule files and {freeze['data_files']} data files with "
            "their hashes. A changed file stops the program.",
            "Before the freeze we knew the error totals that VoiceCodeBench publishes, the agreement figure of Voice "
            "Arena, and the true quantities. We had read no transcript of a wrong quantity.",
            "The benchmark has its own right or wrong decision for every reading. Our label differs in "
            f"{agreement['different']:,} of {agreement['readings']:,} readings. Every one was read, and its reason is "
            "written down.",
            f"The program refused {self.data['refused_recordings']} healthcare recordings. It left out "
            f"{self.data['left_out']} quantities that it cannot read in the true text.",
            "One command rebuilds every number from the saved transcripts. It calls no model."]
        if freeze["repairs"]:
            before, after = freeze["count_before"], freeze["count_after"]
            late = any(repair["after_results"] for repair in freeze["repairs"])
            items.append(
                f"Repairs after the freeze: {len(freeze['repairs'])} "
                f"({'; '.join(escape(repair['why']) for repair in freeze['repairs'])}). "
                f"Before them: {before['wrong']:,} wrong readings, {before['silent']:,} of them silent. "
                f"After them: {after['wrong']:,} and {after['silent']:,}."
                + (" At least one repair came after the results were known." if late else ""))
        note = "<p>In this demo, all of it ran on invented data.</p>" if self.invented else ""
        return self.card("How this was tested", note, bullets(items))

    def html(self) -> str:
        lead = "<p>The page about the released transcripts will say this:</p>" if self.invented else ""
        parts = [self.top(), self.checks(), self.example(), self.amounts(), self.size_rules(), self.groups(),
                 self.gate(), self.names(), self.predictions(), self.tested(),
                 self.card("Limits", lead, bullets(LIMITS)), self.card("Credits", lead, bullets(CREDITS)),
                 "<footer>Built with coding agents. Code under the MIT licence.</footer>"]
        title = f"INVENTED DATA: {QUESTION}" if self.invented else QUESTION
        return Template(TEMPLATE.read_text(encoding="utf-8")).substitute(title=title, body="\n".join(parts))


def _second_system(name: str, as_percent: bool) -> Callable[[Numbers], str]:
    return lambda numbers: measured(numbers["all"]["second_system"][name], as_percent)


SECOND_SYSTEM_ROWS = (
    ("Silent errors that a second system catches", _second_system("catch", True)),
    ("Needless questions per 100 amounts", _second_system("needless_per_100", False)),
    ("Needless questions for each error caught", _second_system("price", False)),
)


def build(results: Path, out: Path, config: Config) -> Path:
    """Write the page for saved results."""
    out.write_text(Page(json.loads(results.read_text(encoding="utf-8")), config).html(), encoding="utf-8")
    return out
