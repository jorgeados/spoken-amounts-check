"""The command line. No test here uses the network or the real runs of the owner."""

import io
import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from speechunits import __main__ as cli
from speechunits import config, datagate, run
from speechunits.score import HALF_PERCENT

ROOT = Path(__file__).parents[1]


@pytest.fixture(autouse=True)
def own_folders(tmp_path, monkeypatch):
    monkeypatch.setenv("SPEECH_UNITS_CHECK_HOME", str(tmp_path / "runs"))
    monkeypatch.setenv("SPEECH_UNITS_CHECK_DATA", str(tmp_path / "data"))

    def no_network(url):
        raise AssertionError(f"a test wanted to load {url}")
    monkeypatch.setattr(datagate, "_get", no_network)


def test_the_demo_builds_a_page_and_says_that_the_data_is_invented(tmp_path, capsys):
    assert cli.main(["demo", "--out", str(tmp_path / "demo.html")]) == 0
    said = capsys.readouterr().out
    assert said.startswith("INVENTED DATA")
    assert "150 of 150 right" in said
    assert "INVENTED DATA" in (tmp_path / "demo.html").read_text(encoding="utf-8")


def test_open_shows_the_page_in_the_browser(demo, monkeypatch):
    opened = []
    monkeypatch.setattr(cli.webbrowser, "open", opened.append)
    folder = config.runs_home() / "step1"
    folder.mkdir(parents=True)
    shutil.copy(demo.folder / "run" / run.RESULTS, folder)
    assert cli.main(["show"]) == 0
    assert opened == [(folder / "page.html").as_uri()]


def test_the_demo_page_in_the_repository_is_the_one_that_the_program_builds(tmp_path):
    """The page in docs is never edited by hand and never out of date."""
    cli.main(["demo", "--out", str(tmp_path / "demo.html")])
    assert (tmp_path / "demo.html").read_bytes() == (ROOT / "docs/demo-invented-data.html").read_bytes()


@pytest.mark.parametrize("command", [["files"], ["step1", "--freeze", "half_percent"]])
def test_without_a_typed_yes_nothing_is_fetched_and_nothing_runs(command, tmp_path, monkeypatch, capsys):
    monkeypatch.setattr("sys.stdin", io.StringIO("no\n"))
    assert cli.main(command) == 1
    assert "nothing was downloaded" in capsys.readouterr().err
    assert not (tmp_path / "data").exists() and not (tmp_path / "runs").exists()


@pytest.mark.parametrize("options", [[], ["--freeze", "every_digit"]])
def test_nobody_freezes_the_rules_by_accident_or_with_the_wrong_size_rule(options, tmp_path, capsys):
    assert cli.main(["step1", *options]) == 1
    assert "step1 --freeze half_percent" in capsys.readouterr().err
    assert not (tmp_path / "runs").exists()


def test_step1_from_the_freeze_to_the_page(demo, monkeypatch, capsys):
    """The released files are replaced by invented ones, so the page must carry the banner."""
    monkeypatch.setattr(cli, "_released_inputs", lambda with_older_copy: demo.planted.inputs)
    folder = config.runs_home() / "step1"
    assert cli.main(["step1", "--freeze", "half_percent"]) == 1
    assert "No check was computed" in capsys.readouterr().err
    assert (folder / run.FROZEN).exists() and not (folder / "page.html").exists()

    path = folder / run.DISAGREEMENTS
    lines = path.read_text(encoding="utf-8").splitlines()
    path.write_text("\n".join([lines[0], *(line + "below 0.5%" for line in lines[1:])]) + "\n", encoding="utf-8")
    assert cli.main(["step1"]) == 0, "the freeze is there, so the flag is not needed again"
    assert "INVENTED DATA" in (folder / "page.html").read_text(encoding="utf-8")


def test_show_without_a_run_points_to_the_demo(capsys):
    assert cli.main(["show"]) == 1
    assert "speechunits demo" in capsys.readouterr().err


def test_show_builds_the_page_of_the_last_run_with_the_chosen_option(demo, tmp_path, capsys):
    folder = config.runs_home() / "step1"
    folder.mkdir(parents=True)
    shutil.copy(demo.folder / "run" / run.RESULTS, folder)
    assert cli.main(["show", "--no-open"]) == 0
    assert (folder / "page.html").exists()


def test_compare_reads_two_texts(capsys):
    assert cli.main(["compare", "fifteen bar", "fifty bar"]) == 0
    assert "silent, 3.3 times too much" in capsys.readouterr().out
    assert cli.main(["compare", "nothing here", "fifty bar"]) == 1


def test_planted_reports_both_size_rules(capsys):
    assert cli.main(["planted"]) == 0
    assert capsys.readouterr().out.count("150 of 150") == 2


def test_repair_without_a_freeze_says_so(capsys):
    assert cli.main(["repair", "a reason"]) == 1
    assert "Nothing is frozen yet" in capsys.readouterr().err


def test_repair_logs_a_change_of_the_size_rule(demo, monkeypatch, capsys):
    folder = config.runs_home() / "step1"
    folder.mkdir(parents=True)
    shutil.copy(demo.folder / "run" / run.FROZEN, folder)
    assert cli.main(["repair", "nothing changed"]) == 1
    changed = config.Config("pooled", "every_digit", ())
    monkeypatch.setattr(config, "load", lambda: changed)
    assert cli.main(["repair", "cents count"]) == 0
    assert "size_rule" in capsys.readouterr().out
    [repair] = json.loads((folder / run.FROZEN).read_text())["repairs"]
    assert repair["why"] == "cents count" and repair["after_results"] is False


def test_the_module_starts_from_the_project_folder():
    done = subprocess.run([sys.executable, "-m", "speechunits", "--help"], cwd=ROOT, capture_output=True, text=True,
                          check=True)
    assert all(command in done.stdout for command in ("demo", "files", "step1", "show", "planted", "compare", "repair"))


@pytest.mark.parametrize("text, message", [
    ('[decisions]\ncompany_names = "pooled"\nsize_rule = "half_percent"\nsise_rule = "x"\n', "sise_rule"),
    ('[decisions]\ncompany_names = "pooled"\n', "size_rule"),
    ('[decisions]\ncompany_names = "all"\nsize_rule = "half_percent"\n', "'all'"),
    ('[decisions]\ncompany_names = "pooled"\nsize_rule = "half_percent"\n[show]\nside_by_side = ["voice"]\n', "voice"),
    ('[decisions]\ncompany_names = "pooled"\nsize_rule = "half_percent"\n[limits]\ngate = 3\n', "limits"),
])
def test_an_unknown_key_or_option_in_the_settings_is_an_error(tmp_path, text, message):
    path = tmp_path / "experiment.toml"
    path.write_text(text)
    with pytest.raises(ValueError, match=message):
        config.load(path)


def test_the_settings_of_the_project_are_the_plan():
    settings = config.load()
    assert settings.company_names == "pooled" and settings.size_rule == HALF_PERCENT
