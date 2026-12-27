"""Step 1 from the files to the results, on invented data with planted labels."""

import csv
import json
from dataclasses import replace

import pytest
from build import QUICK

from speechunits import freeze, invented, run
from speechunits.score import EVERY_DIGIT, HALF_PERCENT, SIZE_RULES
from speechunits.source import load, load_reference


def write_small(folder):
    """A small data set, for tests where the numbers do not matter. One error is below 0.5%: the size rules differ."""
    for seed in range(100):
        planted = invented.write(folder / f"seed{seed}", recordings=32, systems=invented.SYSTEMS[:5], seed=seed)
        if planted.reasons[HALF_PERCENT]:
            return planted
    raise AssertionError("no seed gives a small error")


def start(inputs, out, rule=HALF_PERCENT, reasons=None, say=lambda _: None):
    return run.step1(inputs, out, rule, invented.DEMO_DAY, QUICK, reasons or {}, say=say)


@pytest.mark.parametrize("size_rule", SIZE_RULES)
def test_every_planted_label_is_found(size_rule, tmp_path):
    """The invented texts carry about 1,300 readings with known labels, with wrong words around them."""
    from speechunits.readings import align_all, label_all
    planted = invented.write(tmp_path, seed=11)
    data = load(load_reference(planted.inputs.metadata), planted.inputs.folders, planted.inputs.systems)
    readings = label_all(data, align_all(data), size_rule)
    found = {(r.recording, r.quantity, r.system): (r.label.name, r.label.factor) for r in readings}
    expected = planted.labels[size_rule]
    assert found.keys() == expected.keys() and len(found) > 1000
    for key, (name, factor) in expected.items():
        assert found[key][0] == name, key
        if factor is not None:
            assert found[key][1] == pytest.approx(factor, rel=1e-3), key


def test_the_results_hold_both_size_rules_and_say_that_the_data_is_invented(demo):
    assert demo.results["data"]["invented"] is True
    assert demo.results["size_rule"] == HALF_PERCENT
    half, every = (demo.results["by_size_rule"][rule]["all"]["labels"]["all"] for rule in SIZE_RULES)
    assert half["readings"] == every["readings"]
    assert every["silent"] > half["silent"], "small errors are errors when every digit counts"
    planted = demo.planted.labels[HALF_PERCENT].values()
    counted = demo.results["freeze"]["count_after"]
    assert counted["silent"] == sum(name == "silent" for name, _ in planted)
    assert counted["wrong"] == sum(name != "kept" for name, _ in planted)
    assert demo.results["data"]["refused_recordings"] == 9
    assert demo.results["data"]["doubles"] == [f"{name} (the same bytes)" for name in invented.DOUBLES]


def test_the_same_files_give_the_same_results_byte_for_byte(demo, tmp_path):
    again = start(demo.planted.inputs, tmp_path, reasons=demo.planted.reasons[HALF_PERCENT])
    assert again.read_bytes() == (demo.folder / "run" / run.RESULTS).read_bytes()


def test_the_gate_stops_the_project_when_there_are_too_few_silent_errors(tmp_path):
    careful = tuple(replace(s, wrong=0.004, confused=0.0) for s in invented.SYSTEMS)
    planted = invented.write(tmp_path / "data", systems=careful)
    said = []
    results = json.loads(start(planted.inputs, tmp_path / "run", reasons=planted.reasons[HALF_PERCENT],
                               say=said.append).read_text())
    gate = results["by_size_rule"][HALF_PERCENT]["gate"]
    assert 0 < gate["different_quantities"] < 12 and not gate["go"]
    assert "Stop. Record nothing." in said[-1]


def test_an_open_disagreement_stops_the_run_before_any_check(tmp_path):
    inputs, out = write_small(tmp_path).inputs, tmp_path / "run"
    with pytest.raises(run.Stop, match="No check was computed"):
        start(inputs, out)
    assert not (out / run.RESULTS).exists()
    path = out / run.DISAGREEMENTS
    with path.open(encoding="utf-8", newline="") as file:
        rows = list(csv.DictReader(file))
    assert rows and all(row["our_label"] == "kept" and row["benchmark"] == "wrong" for row in rows)

    for row in rows:
        row["why"] = "Below 0.5%, so it is kept."
    with path.open("w", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, run.COLUMNS)
        writer.writeheader()
        writer.writerows(rows)
    assert start(inputs, out).exists(), "with the reasons, the same call goes on"
    assert "Below 0.5%" in path.read_text(encoding="utf-8"), "and the reasons stay in the file"


def test_every_digit_agrees_with_the_benchmark_where_half_a_percent_does_not(demo, tmp_path):
    results = json.loads(start(demo.planted.inputs, tmp_path, EVERY_DIGIT).read_text())
    assert results["agreement"]["different"] == 0
    assert demo.results["agreement"]["different"] == len(demo.planted.reasons[HALF_PERCENT]) > 0


def test_a_reader_that_understands_too_little_stops_before_a_transcript_is_opened(tmp_path):
    planted = write_small(tmp_path)
    path = planted.inputs.metadata
    path.write_text(path.read_text(encoding="utf-8").replace('%"', ' blobs"'), encoding="utf-8")
    for folder in planted.inputs.folders:
        for file in folder.glob("*.json"):
            file.write_text("this file must not be opened")
    with pytest.raises(run.Stop, match="No transcript was opened"):
        start(planted.inputs, tmp_path / "run")
    left_out = json.loads((tmp_path / "run" / run.REFERENCE).read_text())["left_out"]
    assert left_out and all(row["written"].endswith("blobs") for row in left_out)


def test_a_file_with_another_number_of_quantities_than_published_stops_the_run(demo, tmp_path):
    wrong = replace(demo.planted.inputs, published={**demo.planted.inputs.published, "money": 1})
    with pytest.raises(run.Stop, match="the benchmark says"):
        start(wrong, tmp_path)


def test_checking_the_files_scores_nothing(demo, tmp_path):
    said = []
    run.check_files(demo.planted.inputs, tmp_path, say=said.append)
    assert [path.name for path in tmp_path.iterdir()] == [run.REFERENCE]
    assert not any("silent" in line or "wrong" in line for line in said)


def test_the_freeze_holds_every_data_file_also_the_doubles(demo):
    frozen = json.loads((demo.folder / "run" / run.FROZEN).read_text())["data"]
    assert {f"{folder}/invented_a_batch.json" for folder in (invented.MAIN, invented.OLDER)} <= frozen.keys()
    assert "metadata.jsonl" in frozen and len(frozen) == 1 + len(invented.SYSTEMS) + len(invented.DOUBLES)


def test_a_changed_transcript_stops_the_next_run(tmp_path):
    planted = write_small(tmp_path)
    reasons = planted.reasons[HALF_PERCENT]
    start(planted.inputs, tmp_path / "run", reasons=reasons)
    file = planted.inputs.folders[0] / "invented_b_batch.json"
    file.write_text(file.read_text(encoding="utf-8").replace("Hi", "Hello"), encoding="utf-8")
    with pytest.raises(freeze.Changed, match=r"predictions/invented_b_batch\.json"):
        start(planted.inputs, tmp_path / "run", reasons=reasons)


def test_a_repair_is_logged_and_the_page_gets_the_count_before_and_after(tmp_path):
    planted = write_small(tmp_path)
    out, reasons = tmp_path / "run", planted.reasons[HALF_PERCENT]
    before = json.loads(start(planted.inputs, out, reasons=reasons).read_text())["freeze"]
    with pytest.raises(freeze.Changed, match="size_rule"):
        start(planted.inputs, out, EVERY_DIGIT)
    freeze.log_repair(out / run.FROZEN, freeze.rule_files(), EVERY_DIGIT, "cents count", invented.DEMO_DAY, True)
    after = json.loads(start(planted.inputs, out, EVERY_DIGIT).read_text())["freeze"]
    assert before["repairs"] == []
    assert after["repairs"] == [{"on": "2026-12-25", "why": "cents count", "files": [freeze.SIZE_RULE],
                                 "after_results": True}]
    assert after["count_before"] == before["count_after"]
    assert after["count_after"]["silent"] > after["count_before"]["silent"]
