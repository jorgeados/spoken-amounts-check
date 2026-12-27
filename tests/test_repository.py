"""Small checks on the files of the project itself."""

import re
import subprocess
import tomllib
from pathlib import Path

ROOT = Path(__file__).parents[1]
TEXT = {".py", ".md", ".toml", ".html", ".jsonl", ".yml", ""}


def tracked_files() -> list[Path]:
    """What git would publish: everything that .gitignore does not leave out."""
    listed = subprocess.run(["git", "ls-files", "--cached", "--others", "--exclude-standard"], cwd=ROOT,
                            capture_output=True, text=True, check=False).stdout.split("\n")
    files = [ROOT / name for name in listed if name] or [p for p in ROOT.rglob("*") if p.is_file()]
    return [path for path in files if path.is_file() and path.suffix in TEXT and "__pycache__" not in path.parts]


def test_no_file_holds_a_home_folder_an_email_address_or_a_long_dash():
    patterns = {"a home folder": r"/Users/\w+|/home/\w+", "an email address": r"[\w.]+@[\w-]+\.[a-z]{2,}",
                "a long dash": "\u2014"}
    files = tracked_files()
    assert len(files) > 30
    for path in files:
        text = path.read_text(encoding="utf-8")
        for name, pattern in patterns.items():
            assert not re.search(pattern, text), f"{path.name} holds {name}"


def test_no_released_transcript_and_no_private_note_would_be_published():
    names = {path.name for path in tracked_files()}
    assert not names & {"PROGRESS.md", "metadata.jsonl", "labels.jsonl", "disagreements.csv", "results.json"}


def test_the_program_needs_only_the_standard_library():
    project = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    assert project["project"]["dependencies"] == []
