"""The page: dark, self-contained, honest about invented data, and with the numbers of the results."""

import copy
import json
import re
from html.parser import HTMLParser

import pytest

from speechunits import config, page, render
from speechunits.score import EVERY_DIGIT, HALF_PERCENT

PRIVATE = config.Config("pooled", HALF_PERCENT, ("company_names", "size_rule"))
PUBLIC = config.Config("pooled", HALF_PERCENT, ())


class Reader(HTMLParser):
    """Collects the visible text, the links and everything that the browser would load."""

    def __init__(self, html: str):
        super().__init__()
        self.words, self.links, self.loads, self.open = [], [], [], []
        self.feed(html)
        self.close()

    def handle_starttag(self, tag, attributes):
        found = dict(attributes)
        if tag == "a":
            self.links.append(found["href"])
        self.loads += [f"{tag} {name}" for name in ("src", "srcset", "data", "poster", "action") if name in found]
        self.loads += [tag] if tag in ("script", "link", "iframe", "img", "object", "embed") else []
        if tag != "meta":
            self.open.append(tag)

    def handle_endtag(self, tag):
        assert self.open.pop() == tag, f"</{tag}> closes the wrong element"

    def handle_data(self, data):
        if not {"style", "title"} & {*self.open}:
            self.words.append(data)

    @property
    def text(self) -> str:
        return " ".join(" ".join(self.words).split())


def built(results, settings, tmp_path) -> str:
    source = tmp_path / "results.json"
    source.write_text(json.dumps(results), encoding="utf-8")
    return page.build(source, tmp_path / "page.html", settings).read_text(encoding="utf-8")


@pytest.fixture
def released(demo):
    """The same numbers with the mark of the released data, only to test how such a page is written."""
    results = copy.deepcopy(demo.results)
    results["data"]["invented"] = False
    return results


def test_a_page_about_invented_data_says_so_everywhere_and_claims_nothing(demo, tmp_path):
    html = built(demo.results, PRIVATE, tmp_path)
    text = Reader(html).text
    assert "<title>INVENTED DATA" in html
    assert text.index("INVENTED DATA") < text.index("wrong amounts from"), "the banner stands above the numbers"
    cards = html.count('<section class="card">')
    assert cards > 8 and html.count('<span class="badge">invented data</span>') == cards
    assert "Invented example: Of" in text
    assert page.CLAIM not in text and "We found no public count" not in text
    assert "Came true" not in text and "Did not come true" not in text
    assert "On invented data this rule decides nothing." in text


def test_a_page_about_released_transcripts_makes_the_allowed_claim_and_nothing_about_invented_data(released, tmp_path):
    text = Reader(built(released, PUBLIC, tmp_path)).text
    assert page.CLAIM in text
    assert text.index("Transcripts released by VoiceCodeBench") < text.index(page.QUESTION), "the limit comes first"
    assert text.index("Voice Arena") < text.index("wrong amounts from"), "the closest work comes before our numbers"
    assert "nvented" not in text
    assert "Came true" in text


def test_the_headline_has_the_fixed_words_and_the_measured_numbers(released, tmp_path):
    text = Reader(built(released, PUBLIC, tmp_path)).text
    everything = released["by_size_rule"][HALF_PERCENT]["all"]
    labels, second = everything["labels"]["all"], everything["second_system"]
    share = round(100 * labels["silent"] / labels["wrong"])
    caught = round(100 * second["counts"]["caught"] / second["counts"]["silent"])
    needless = 100 * second["counts"]["needless"] / second["counts"]["readings"]
    assert (f"Of {labels['wrong']} wrong amounts from {everything['systems']} speech systems, {share}% still looked "
            f"right. Asking a second system caught {caught}% of those, for {needless:.1f} needless questions per 100 "
            "amounts.") in text
    assert f"{labels['silent']} of {labels['wrong']} wrong readings." in text


def test_a_catch_rate_never_stands_without_the_needless_questions(released, tmp_path):
    """Rule R-11 of the plan. Every table with a catch rate has a column or a row for the questions."""
    html = built(released, PRIVATE, tmp_path)
    tables = re.findall(r"<table>.*?</table>", html, re.DOTALL)
    with_catch = [t for t in tables if "errors caught" in t or "second system catches" in t]
    assert len(with_catch) == 4, "the checks, the size rules, the groups of systems, the predictions"
    assert all("needless questions per 100 amounts" in t.lower() for t in with_catch)


def test_the_page_is_dark_and_loads_nothing(demo, tmp_path):
    html = built(demo.results, PRIVATE, tmp_path)
    reader = Reader(html)
    assert reader.open == [], "every element is closed"
    assert reader.loads == [], "no script, picture, font or style from anywhere"
    assert "@import" not in html and "url(" not in html
    assert "color-scheme: dark" in html
    background = re.search(r"--page: #([0-9a-f]{6})", html).group(1)
    assert all(int(background[k:k + 2], 16) < 0x30 for k in (0, 2, 4))


def test_all_works_that_must_be_credited_are_linked(released, tmp_path):
    links = Reader(built(released, PUBLIC, tmp_path)).links
    for part in ("arxiv.org/abs/2608.28916", "voicearena.com", "kclpure.kcl.ac.uk", "github.com/salimkt/claimcall",
                 "github.com/LucaDeAng/spoken-entities-it"):
        assert any(part in link for link in links), part


def test_the_page_names_no_company_unless_the_owner_chose_that(released, tmp_path):
    private = Reader(built(released, PRIVATE, tmp_path)).text
    pooled = Reader(built(released, PUBLIC, tmp_path)).text
    named = Reader(built(released, config.Config("named", HALF_PERCENT, ()), tmp_path)).text
    assert "Company A" not in pooled and "This page names no company" in pooled
    assert "Company A" in named and "This page names no company" not in named
    assert "Open decision" in private and "Company A" in private and "This page names no company" in private
    assert "Open decision" not in pooled + named


def test_both_size_rules_stand_side_by_side(released, tmp_path):
    text = Reader(built(released, PUBLIC, tmp_path)).text
    assert "A difference of at most 0.5% is no error (used on this page)" in text
    released["size_rule"] = EVERY_DIGIT
    text = Reader(built(released, PUBLIC, tmp_path)).text
    assert "In the same unit, every digit counts (used on this page)" in text
    every = released["by_size_rule"][EVERY_DIGIT]["all"]["labels"]["all"]
    assert f"Of {every['wrong']} wrong amounts" in text


def test_text_from_a_transcript_can_not_become_html(released, tmp_path):
    released["by_size_rule"][HALF_PERCENT]["example"]["written"] = "<script>alert(1)</script> 50 bar"
    html = built(released, PUBLIC, tmp_path)
    assert "<script" not in html and "&lt;script&gt;" in html


def test_a_repair_shows_the_count_before_and_after(released, tmp_path):
    released["freeze"] |= {"repairs": [{"on": "2026-12-27", "why": "12 & 50 read as one", "files": ["x"],
                                        "after_results": True}],
                           "count_before": {"readings": 9, "wrong": 8, "silent": 7},
                           "count_after": {"readings": 9, "wrong": 6, "silent": 5}}
    text = Reader(built(released, PUBLIC, tmp_path)).text
    assert "12 & 50 read as one" in text
    assert "Before them: 8 wrong readings, 7 of them silent. After them: 6 and 5." in text
    assert "At least one repair came after the results were known." in text


def test_a_page_without_any_silent_error_still_works(released, tmp_path):
    numbers = released["by_size_rule"][HALF_PERCENT]
    nothing = {"value": None, "by_speaker": {"low": None, "high": None, "groups": 0},
               "by_sentence": {"low": None, "high": None, "groups": 0}}
    numbers["example"] = None
    empty = ("catch", "price", "random_catch", "better_than_random", "random_needless_per_100")
    for check in ("second_system", "risk_list"):
        numbers["all"][check] |= dict.fromkeys(empty, nothing)
        numbers["all"][check]["verdict"] = "nothing to catch"
    text = Reader(built(released, PUBLIC, tmp_path)).text
    assert "There is no silent error to show." in text and "no value" in text


@pytest.mark.parametrize("value, words", [
    (50 / 15, "3.3 times too much"), (0.001, "1,000 times too small"), (100, "100 times too much"),
    (1.004, "0.4% too much"), (0.95, "5.3% too small"), (-1, "the minus sign is lost or added"), (None, "not known"),
])
def test_the_size_of_an_error_in_words(value, words):
    assert render.factor(value) == words


def test_small_shares_keep_a_decimal():
    assert [render.percent(x) for x in (0, 0.032, 0.5, 1, None)] == ["0%", "3.2%", "50%", "100%", "no value"]
