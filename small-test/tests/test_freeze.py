import pytest

from speechaudio import freeze


def test_a_changed_file_stops_and_a_repair_needs_a_reason(tmp_path):
    rule, manifest = tmp_path / "rules.md", tmp_path / "freeze.json"
    rule.write_text("one")
    freeze.freeze("rules", {"rules.md": rule}, manifest)
    freeze.freeze("rules", {"rules.md": rule}, manifest)
    rule.write_text("two")
    with pytest.raises(freeze.Changed, match="rules.md"):
        freeze.freeze("rules", {"rules.md": rule}, manifest)
    stage = freeze.freeze("rules", {"rules.md": rule}, manifest, why="a typo")
    assert stage["repairs"][0]["why"] == "a typo"
    freeze.freeze("rules", {"rules.md": rule}, manifest)
