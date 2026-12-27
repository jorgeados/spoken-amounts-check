import numpy as np
import pytest
from sklearn.metrics import roc_auc_score

from detectcorrect import common, confidence


def test_auroc_is_the_one_of_scikit_learn_also_with_ties():
    rng = np.random.default_rng(1)
    p = rng.integers(0, 20, 500) / 20
    wrong = rng.random(500) < 0.4 * (1 - p) + 0.05
    assert confidence.auroc(p, wrong) == pytest.approx(roc_auc_score(wrong, -p))
    assert confidence.auroc(np.array([0.1, 0.9]), np.array([True, False])) == 1.0
    assert confidence.auroc(np.array([0.1, 0.9]), np.array([False, False])) is None


def test_calibration_error():
    error, curve = confidence.calibration(np.array([0.95, 0.95, 0.95, 0.95]), np.array([True, True, True, False]))
    assert error == pytest.approx(0.2)
    assert [(c["n"], c["right"]) for c in curve] == [(4, 0.75)]
    assert confidence.calibration(np.array([1.0, 0.0]), np.array([True, False]))[0] == 0


def test_platt_repairs_an_overconfident_model():
    rng = np.random.default_rng(2)
    p = rng.uniform(0.5, 1, 4000)
    right = rng.random(4000) < p - 0.3
    before = confidence.calibration(p[2000:], right[2000:])[0]
    after = confidence.calibration(confidence.platt(p[:2000], right[:2000], p[2000:]), right[2000:])[0]
    assert before > 0.25 and after < 0.06


def test_risk_coverage_reads_the_lowest_confidence_first():
    rows = confidence.risk_coverage(np.array([0.9, 0.2, 0.8, 0.1]), np.array([True, False, False, True]), (0, 25, 50))
    assert [(r["read"], r["wrong_left"]) for r in rows] == [(0, 2), (1, 1), (2, 1)]


def test_split_is_by_speaker_and_covers_all():
    rows = {s: common.recordings(s) for s in ("train", "dev", "test")}
    speakers = [{r.speaker for r in found} for found in rows.values()]
    assert sum(map(len, rows.values())) == 262 == len(common.recordings())
    assert not speakers[0] & speakers[1] and not speakers[0] & speakers[2] and not speakers[1] & speakers[2]


def test_interval_resamples_speakers_and_repeats():
    speakers, bad = ["a"] * 5 + ["b"] * 5 + ["c"] * 5, [1] * 5 + [0] * 10
    first = common.bootstrap(speakers, common.rate(bad, [1] * 15))
    assert first == common.bootstrap(speakers, common.rate(bad, [1] * 15))
    assert first["value"] == pytest.approx(1 / 3) and first["low"] == 0 and first["high"] == 1 and first["speakers"] == 3


def test_a_run_goes_on_where_it_stopped(tmp_path):
    class Item:
        def __init__(self, i):
            self.id = i

    seen = []

    def work(item):
        seen.append(item.id)
        if item.id == "b" and seen.count("b") == 1:
            raise ValueError("no")
        return {"text": item.id}

    items = [Item(i) for i in "abc"]
    assert common.run_items("x", items, work, tmp_path) == 1
    with (tmp_path / "x.jsonl").open("a") as file:
        file.write('{"id": "c", "stat')
    assert common.run_items("x", items, work, tmp_path) == 0
    assert seen == ["a", "b", "c", "b"]
    assert set(common.finished(tmp_path / "x.jsonl")) == {"a", "b", "c"}
