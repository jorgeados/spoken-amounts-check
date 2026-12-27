"""The numbers of the page, compared with a small case that is counted by hand."""

import pytest
from build import QUICK, dataset, metadata_row

from speechunits.check_results import verdict
from speechunits.measure import finding, gate, measure
from speechunits.pairs import SecondSystem
from speechunits.readings import align_all, label_all
from speechunits.score import EVERY_DIGIT, HALF_PERCENT


def run(data, rule=HALF_PERCENT):
    transcripts = align_all(data)
    return measure(data, label_all(data, transcripts, rule), SecondSystem(transcripts), rule, QUICK)


@pytest.fixture
def by_hand(tmp_path):
    """Three systems of two companies, four recordings of four speakers.

    Recording   truth      A (company X)   B (company Y)   C (company X)
    r1          15 bar     50 bar          15 bar          50 bar
    r2          $20        $20             $28             $20
    r3          5 liters   5 liters        5 liters        no unit
    r4          30%        13%             13%             30%
    """
    rows = [metadata_row("r1", "s1", "Set it to fifteen bar now.", [("measurement", "fifteen bar", "15 bar")]),
            metadata_row("r2", "s2", "Pay twenty dollars today.", [("currency_amount", "twenty dollars", "$20.00")]),
            metadata_row("r3", "s3", "Add five liters of oil.", [("measurement", "five liters", "5 L")]),
            metadata_row("r4", "s4", "Take thirty percent off.", [("percentage", "thirty percent", "30%")])]
    texts = "Set it to {} now.", "Pay {} today.", "Add {} of oil.", "Take {} off."
    written = {"A": ("50 bar", "$20", "5 liters", "13%"), "B": ("15 bar", "$28", "5 L", "13%"),
               "C": ("50 bar", "$20.00", "5", "30%")}
    company = {"A": "X", "B": "Y", "C": "X"}
    return dataset(tmp_path, rows, {
        name: (company[name], {f"r{k + 1}": text.format(words[k]) for k, text in enumerate(texts)})
        for name, words in written.items()})


def test_the_labels_of_the_case_by_hand(by_hand):
    labels = run(by_hand)["all"]["labels"]
    all_ = labels["all"]
    assert (all_["readings"], all_["wrong"], all_["silent"], all_["visible"]) == (12, 6, 5, 1)
    assert (all_["quantities"], all_["quantities_wrong"], all_["quantities_silent"]) == (4, 4, 3)
    assert all_["silent_share"]["value"] == pytest.approx(5 / 6)
    assert labels["money"]["silent"] == 1 and labels["percentage"]["silent"] == 2


def test_the_second_system_of_the_case_by_hand(by_hand):
    """Pairs of different companies: A with B, C with B, B with A, B with C. A and C are one company."""
    second = run(by_hand)["all"]["second_system"]
    assert second["pairs"] == 4
    # 16 readings, 1 of them visible (C on r3). Silent: A 2, C 1, B 2 and 2. Missed: A with B and B with A on r4.
    # Needless: A with B on r2; C with B on r2 and r4; B with A on r1; B with C on r1 and r3 (no unit there).
    assert second["counts"] == {"readings": 16, "judged": 15, "silent": 7, "caught": 5, "needless": 6}
    assert second["catch"]["value"] == pytest.approx(5 / 7)
    assert second["needless_per_100"]["value"] == pytest.approx(100 * 6 / 16)
    assert second["price"]["value"] == pytest.approx(6 / 5)
    assert second["random_catch"]["value"] == pytest.approx(11 / 15)
    assert second["better_than_random"]["value"] == pytest.approx(5 / 7 - 11 / 15)
    assert second["verdict"] == "useless", "here asking at random would catch more"
    assert second["plain_average_of_pairs"] == pytest.approx((1 / 2 + 1 + 1 / 2 + 1) / 4)
    assert second["same_wrong_quantity_from_two_companies"] == 1, "r4: both wrote 13%"


def test_the_risk_list_of_the_case_by_hand(by_hand):
    """It asks about 50 bar, 15 bar, 13% and 30%, whatever the truth is."""
    risk = run(by_hand)["all"]["risk_list"]
    assert risk["counts"] == {"readings": 12, "judged": 11, "silent": 5, "caught": 4, "needless": 2}


def test_the_example_is_the_biggest_silent_error(by_hand):
    example = run(by_hand)["example"]
    assert example["true"] == "15 bar"
    assert "50 bar" in example["written"] and "15 bar" in example["second"]
    assert example["factor"] == pytest.approx(50 / 15)
    assert example["second_asks"] and (example["others"], example["others_that_disagree"]) == (1, 1)


def test_a_system_with_fewer_than_half_right_is_shown_but_not_averaged(tmp_path):
    rows = [metadata_row(f"r{k}", f"s{k}", "It is fifteen bar here.", [("measurement", "fifteen bar", "15 bar")])
            for k in range(4)]
    good = {f"r{k}": f"It is 15 bar here{'.' * k}" for k in range(4)}
    half = good | {"r0": "It is 50 bar here.", "r1": "It is 50 bar here."}
    weak = half | {"r2": "It is 50 bar here."}
    numbers = run(dataset(tmp_path, rows, {"good": ("X", good), "half": ("Y", half), "weak": ("Z", weak)}))
    assert {row["id"]: row["averaged"] for row in numbers["by_system"]} == {"good": True, "half": True, "weak": False}
    assert numbers["all"]["systems"] == 2
    assert numbers["all"]["labels"]["all"]["readings"] == 8
    assert numbers["all"]["second_system"]["pairs"] == 2


def test_one_company_alone_gives_no_pair_and_no_crash(tmp_path):
    rows = [metadata_row("r1", "s1", "It is fifteen bar.", [("measurement", "fifteen bar", "15 bar")])]
    second = run(dataset(tmp_path, rows, {"A": ("X", {"r1": "It is 15 bar."})}))["all"]["second_system"]
    assert second["pairs"] == 0 and second["counts"]["readings"] == 0
    assert second["catch"]["value"] is None and second["verdict"] == "nothing to catch"


def test_the_gate_counts_different_quantities_and_not_readings(by_hand):
    decision = run(by_hand)["gate"]
    assert decision["different_quantities"] == 3, "5 silent readings stand on 3 quantities"
    assert not decision["go"]


def test_the_stop_rule_of_step_1_stands_at_12():
    stop, go = gate(11), gate(12)
    assert not stop["go"] and stop["what_happens"].startswith("Stop. Record nothing.")
    assert go["go"] and go["what_happens"].startswith("Go on.")
    assert stop["limit"] == go["limit"] == 12


@pytest.mark.parametrize("verdict_, low, high, expected", [
    ("beats random", 0.60, 0.95, True), ("beats random", 0.40, 0.95, False), ("cannot tell", 0.60, 0.95, False),
    ("useless", 0.60, 0.95, False), ("beats random", None, None, False),
])
def test_there_is_a_finding_only_when_the_check_beats_random_and_the_interval_is_narrow(verdict_, low, high, expected):
    result = finding({"verdict": verdict_, "catch": {"by_speaker": {"low": low, "high": high}}})
    assert result["finding"] is expected
    assert bool(result["why_not"]) is not expected


@pytest.mark.parametrize("value, low, expected", [
    (0.5, 0.1, "beats random"), (0.5, -0.1, "cannot tell"), (0.5, None, "cannot tell"), (0.0, -0.2, "useless"),
    (-0.1, -0.2, "useless"), (None, None, "nothing to catch"),
])
def test_the_verdict_on_a_check(value, low, expected):
    assert verdict({"value": value, "by_speaker": {"low": low, "high": 0.9}}) == expected


def test_the_size_rule_changes_the_labels_and_the_check(tmp_path):
    rows = [metadata_row("r1", "s1", "Pay four thousand dollars and five cents now.",
                         [("currency_amount", "four thousand dollars and five cents", "$4000.05")]),
            metadata_row("r2", "s2", "Pay six dollars now.", [("currency_amount", "six dollars", "$6.00")])]
    data = dataset(tmp_path, rows, {"A": ("X", {"r1": "Pay $4,000.09 now.", "r2": "Pay $6 now."}),
                                    "B": ("Y", {"r1": "Pay $4,000.05 now.", "r2": "Pay $6.00 now."})})
    half, every = run(data, HALF_PERCENT)["all"], run(data, EVERY_DIGIT)["all"]
    assert (half["labels"]["all"]["silent"], every["labels"]["all"]["silent"]) == (0, 1)
    assert half["kept_not_exact"] == 1 and every["kept_not_exact"] == 0
    assert (half["second_system"]["counts"]["needless"], every["second_system"]["counts"]["needless"]) == (0, 1)
    assert every["second_system"]["counts"]["caught"] == 1
    assert every["sizes"]["steps"]["off by up to 0.5%"] == 1
