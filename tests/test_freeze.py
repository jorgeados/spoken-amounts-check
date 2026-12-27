"""A frozen file that changes stops the program, and a repair leaves a trace."""

from datetime import date

import pytest

from speechunits.freeze import RULE_FILES, SIZE_RULE, Changed, freeze_or_verify, log_repair, rule_files

DAY = date(2026, 12, 26)


@pytest.fixture
def files(tmp_path):
    rules, data = tmp_path / "rules.md", tmp_path / "data.json"
    rules.write_text("half a percent")
    data.write_text("transcripts")
    return tmp_path / "frozen.json", {"rules.md": rules}, {"data.json": data}


def test_unchanged_files_pass_again_and_keep_the_day_of_the_freeze(files):
    manifest, rules, data = files
    frozen = freeze_or_verify(manifest, rules, "half_percent", data, DAY)
    assert freeze_or_verify(manifest, rules, "half_percent", data, date(2027, 1, 5)) == frozen
    assert frozen["frozen_on"] == "2026-12-26"


def test_a_changed_rule_stops_the_run_until_it_is_logged(files):
    manifest, rules, data = files
    freeze_or_verify(manifest, rules, "half_percent", data, DAY)
    rules["rules.md"].write_text("one percent")
    with pytest.raises(Changed, match=r"rules\.md"):
        freeze_or_verify(manifest, rules, "half_percent", data, DAY)
    assert log_repair(manifest, rules, "half_percent", "a typing mistake", DAY, after_results=False) == ["rules.md"]
    [repair] = freeze_or_verify(manifest, rules, "half_percent", data, DAY)["repairs"]
    assert repair == {"on": "2026-12-26", "why": "a typing mistake", "files": ["rules.md"], "after_results": False}


def test_another_size_rule_counts_as_a_change(files):
    manifest, rules, data = files
    freeze_or_verify(manifest, rules, "half_percent", data, DAY)
    with pytest.raises(Changed, match=SIZE_RULE):
        freeze_or_verify(manifest, rules, "every_digit", data, DAY)


@pytest.mark.parametrize("change", ["other", None])
def test_changed_or_missing_data_can_not_be_repaired(files, change):
    manifest, rules, data = files
    freeze_or_verify(manifest, rules, "half_percent", data, DAY)
    if change:
        data["data.json"].write_text(change)
    else:
        data = {}
    with pytest.raises(Changed, match=r"data\.json.*Fetch them again"):
        freeze_or_verify(manifest, rules, "half_percent", data, DAY)
    with pytest.raises(Changed, match="no frozen file changed"):
        log_repair(manifest, rules, "half_percent", "please", DAY, after_results=False)


def test_a_repair_needs_a_reason(files):
    manifest, rules, data = files
    freeze_or_verify(manifest, rules, "half_percent", data, DAY)
    before = manifest.read_text()
    rules["rules.md"].write_text("one percent")
    with pytest.raises(Changed, match="needs a reason"):
        log_repair(manifest, rules, "half_percent", "  ", DAY, after_results=False)
    assert manifest.read_text() == before


def test_every_program_file_that_can_change_a_number_is_frozen():
    """A new module must be listed as frozen, or be named here as one that only shows or fetches things."""
    shows_or_fetches = {"__init__.py", "__main__.py", "chart.py", "config.py", "datagate.py", "freeze.py",
                        "invented.py", "page.py", "render.py"}
    modules = {path.name for path in (rule_files()["SCORING.md"].parent / "speechunits").glob("*.py")}
    frozen = {name.removeprefix("speechunits/") for name in RULE_FILES if name.endswith(".py")}
    assert modules == frozen | shows_or_fetches
    assert all(path.is_file() for path in rule_files().values())
