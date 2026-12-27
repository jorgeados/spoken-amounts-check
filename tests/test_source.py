"""Part E of SCORING.md: what is loaded, what is refused, and what is left out."""

import json

import pytest
from build import dataset, metadata_row, released_file, write_metadata

from speechunits.released import BadData, read_released
from speechunits.source import System, files_without_doubles, load, load_reference, load_systems

BAR = ("measurement", "fifteen bar", "15 bar")
FEE = ("currency_amount", "eight dollars and five cents", "$8.05")


def test_the_true_quantities_stand_at_their_place(tmp_path):
    rows = [metadata_row("r1", "s1", "Pay eight dollars and five cents, then set line four to fifteen bar.",
                         [FEE, ("plain_number", "four", "4"), BAR])]
    [item] = load_reference(write_metadata(tmp_path, rows)).items
    fee, bar = item.true_quantities
    assert (fee.type, bar.type) == ("money", "measurement")
    assert (fee.index, bar.index) == (0, 2), "the place among all values, which links it to the decisions"
    assert item.said[slice(*bar.spoken_at)] == "fifteen bar"
    assert [item.reference.pieces[place] for place in fee.places] == list(fee.parts)
    assert item.speaker == "s1"


def test_the_same_words_twice_give_two_places(tmp_path):
    rows = [metadata_row("r1", "s1", "Go from fifteen bar down, then back to fifteen bar.", [BAR, BAR])]
    [item] = load_reference(write_metadata(tmp_path, rows)).items
    first, second = item.true_quantities
    assert first.spoken_at[1] <= second.spoken_at[0]
    assert first.places < second.places


def test_healthcare_recordings_are_refused(tmp_path):
    rows = [metadata_row("r1", "s1", "It is fifteen bar.", [BAR]),
            metadata_row("r2", "s1", "It is fifteen bar.", [BAR], domain="healthcare_admin"),
            metadata_row("r3", "s1", "It is fifteen bar.", [BAR], "dense_mixed_stress", "clinic_billing_call")]
    reference = load_reference(write_metadata(tmp_path, rows))
    assert [item.id for item in reference.items] == ["r1"]
    assert reference.refused == 2
    assert reference.in_file["measurement"] == 3, "the count before the refusal is compared with the paper"


@pytest.mark.parametrize("spoken, written, why", [
    ("eight twenty eight", "$8.28", "no quantity in the spoken form"),
    ("fifteen bar", "level 15", "no quantity in the written form"),
    ("fifteen bar", "50 bar", "the spoken and the written form differ"),
    ("fifteen bar", "15 to 20 bar", "the spoken and the written form differ"),
])
def test_a_quantity_that_cannot_be_judged_is_left_out_with_its_reason(tmp_path, spoken, written, why):
    rows = [metadata_row("r1", "s1", f"Take {spoken} now.", [("measurement", spoken, written)])]
    reference = load_reference(write_metadata(tmp_path, rows))
    assert reference.quantities == 0
    assert why in reference.left_out[0].why
    assert reference.share_left_out == 1.0


def test_an_unknown_type_of_value_stops_the_run(tmp_path):
    rows = [metadata_row("r1", "s1", "It is fifteen bar.", [("pressure_value", "fifteen bar", "15 bar")])]
    with pytest.raises(BadData, match="pressure_value"):
        load_reference(write_metadata(tmp_path, rows))


def test_each_system_counts_once_and_the_main_folder_wins(tmp_path):
    for folder, files in {"main": {"a": "1", "b": "2"}, "older": {"a": "1", "b": "changed", "c": "3"}}.items():
        (tmp_path / folder).mkdir()
        for name, text in files.items():
            (tmp_path / folder / f"{name}.json").write_text(text)
    chosen, doubles = files_without_doubles([tmp_path / "main", tmp_path / "older"])
    assert {name: path.parent.name for name, path in chosen.items()} == {"a": "main", "b": "main", "c": "older"}
    assert doubles == ["a (the same bytes)", "b (another content)"]


def test_one_system_under_two_names_stops_the_run(tmp_path):
    rows = [metadata_row("r1", "s1", "It is fifteen bar.", [BAR])]
    with pytest.raises(BadData, match="the same transcripts"):
        dataset(tmp_path, rows, {"a": ("X", {"r1": "It is 15 bar."}), "b": ("Y", {"r1": "It is 15 bar."})})


def test_the_files_and_the_list_of_systems_must_agree(tmp_path):
    rows = [metadata_row("r1", "s1", "It is fifteen bar.", [BAR])]
    data = dataset(tmp_path, rows, {"a": ("X", {"r1": "It is 15 bar."})})
    assert data.items[0].transcripts == {"a": "It is 15 bar."}
    assert data.benchmark_scores == {"a": 1.0}
    reference = load_reference(tmp_path / "metadata.jsonl")
    with pytest.raises(BadData, match=r"not listed: \['a'\]; listed systems without a file: \['z'\]"):
        load(reference, [tmp_path / "predictions"], [System("z", "Z", "main")])


@pytest.mark.parametrize("damage, message", [
    (lambda d: d["items"].clear(), "every recording"),
    (lambda d: d["items"].append(d["items"][0]), "every recording"),
    (lambda d: d["items"][0]["entity_matches"][0].update(canonical="50 bar"), "not those of the metadata"),
    (lambda d: d["items"][0]["entity_matches"][0].update(target_index=1), "not those of the metadata"),
    (lambda d: d["items"][0].pop("model_transcript"), "another layout"),
    (lambda d: d["aggregate"].update(present_entity_count=0), "its own totals"),
])
def test_a_damaged_file_stops_the_run_and_shows_no_transcript(tmp_path, damage, message):
    rows = [metadata_row("r1", "s1", "It is fifteen bar.", [BAR])]
    document = released_file(rows, {"r1": "It is 15 bar, secret words."}, {"r1": [True]})
    path = tmp_path / "a.json"
    path.write_text(json.dumps(document))
    assert read_released(path, {"r1": ["15 bar"]})["r1"].decisions[0].right
    damage(document)
    path.write_text(json.dumps(document))
    with pytest.raises(BadData, match=message) as stop:
        read_released(path, {"r1": ["15 bar"]})
    assert "secret" not in str(stop.value)


def test_the_list_of_systems_matches_the_files_that_the_data_gate_fetches():
    from pathlib import Path

    from speechunits import datagate
    listed = {system.id: system for system in load_systems()}
    fetched = {Path(file.path).stem: file.path for source in datagate.sources() for file in source.files
               if file.path.startswith("baselines/")}
    assert listed.keys() == fetched.keys()
    assert len(listed) == 28
    assert sum(system.group == "main" for system in listed.values()) == 23
    assert {name for name, path in fetched.items() if path.startswith("baselines/predictions/")} >= \
        {name for name, system in listed.items() if system.group == "main"}
