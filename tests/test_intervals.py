"""Rules G5 and G6 of SCORING.md."""

import random

import pytest

from speechunits.intervals import Interval, ratio, resample, share_interval, wilson

SHARE = {"share": ratio(0, 1)}


def test_wilson_gives_the_known_values():
    assert wilson(9, 12) == pytest.approx((0.468, 0.911), abs=0.001)  # a worked example: about 47 to 91
    assert wilson(0, 10) == pytest.approx((0.0, 0.2775), abs=0.001)
    assert wilson(20, 20) == pytest.approx((0.8389, 1.0), abs=0.001)
    assert wilson(0, 0) == (0.0, 1.0)


def test_the_value_is_the_pooled_ratio_and_the_interval_surrounds_it():
    groups = {"a": [1, 10], "b": [9, 10], "c": [5, 20]}
    interval = resample(groups, SHARE, draws=2000, seed=0)["share"]
    assert interval.value == pytest.approx(15 / 40)
    assert 0 < interval.low < interval.value < interval.high < 1
    assert interval.groups == 3


def test_the_same_seed_gives_the_same_interval_in_any_order_of_the_groups():
    groups = {f"s{i}": [i % 3, 5] for i in range(30)}
    backwards = dict(reversed(groups.items()))
    assert resample(groups, SHARE, 500, seed=7) == resample(backwards, SHARE, 500, seed=7)
    assert resample(groups, SHARE, 500, seed=7) != resample(groups, SHARE, 500, seed=8)


def test_groups_make_the_interval_wider_than_single_readings():
    """Ten readings that always agree are one observation, not ten."""
    rng = random.Random(0)
    answers = [rng.random() < 0.3 for _ in range(40)]
    by_group = {f"s{i}": [10 * answer, 10] for i, answer in enumerate(answers)}
    by_reading = {f"r{i}.{k}": [int(answer), 1] for i, answer in enumerate(answers) for k in range(10)}
    wide, narrow = (resample(groups, SHARE, 1000, seed=0)["share"] for groups in (by_group, by_reading))
    assert wide.value == narrow.value
    assert wide.width > 2 * narrow.width


def test_the_interval_covers_the_truth_about_95_times_in_100():
    """300 invented experiments with a known truth: 60 speakers who differ, and 1 to 6 readings for each."""
    rng = random.Random(1)
    hits = 0
    for experiment in range(300):
        groups = {}
        for speaker in range(60):
            chance, n = rng.choice([0.1, 0.5]), rng.randrange(1, 7)  # the truth is 0.3
            groups[f"s{speaker}"] = [sum(rng.random() < chance for _ in range(n)), n]
        interval = resample(groups, SHARE, draws=300, seed=experiment)["share"]
        hits += interval.low <= 0.3 <= interval.high
    assert 0.90 <= hits / 300 <= 0.98


def test_no_interval_when_most_draws_have_nothing_to_count():
    groups = {f"s{i}": [0, 0] for i in range(30)} | {"only": [1, 2]}
    interval = resample(groups, SHARE, 500, seed=0)["share"]
    assert interval.value == 0.5
    assert interval.low is None and interval.high is None
    assert interval.groups == 1
    assert resample({}, SHARE, 500, seed=0)["share"] == Interval(None, None, None, 0)


def test_when_all_groups_agree_the_wilson_interval_shows_the_doubt():
    groups = {f"s{i}": [2, 2] for i in range(12)}
    plain = resample(groups, SHARE, 500, seed=0)["share"]
    assert (plain.low, plain.high) == (1.0, 1.0), "resampling alone would claim to be certain"
    honest = share_interval(plain)
    assert (honest.low, honest.high) == pytest.approx(wilson(12, 12))
    assert share_interval(Interval(0.2, 0.3, 0.4, 5)) == Interval(0.2, 0.3, 0.4, 5)
