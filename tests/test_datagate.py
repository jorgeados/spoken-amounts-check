"""The data gate asks before it downloads, and it checks every file. No test uses the network."""

from dataclasses import replace

import pytest

from speechunits import datagate
from speechunits.datagate import Refused, RemoteFile, Source, fetch, git_blob, is_complete

CONTENT = {"data/a.txt": b"spoken words", "LICENSE": b"MIT"}


def source(**changes) -> Source:
    files = tuple(RemoteFile(path, len(data), git_blob(data)) for path, data in CONTENT.items())
    return replace(Source("set", "a test set", "https://example.org", "abcdef123", "https://example.org/{version}/{path}",
                          "MIT", "https://example.org/LICENSE", "2026-12-24", True, files), **changes)


class Web:
    """Stands in for the network and remembers what was asked."""

    def __init__(self, content=CONTENT):
        self.content = content
        self.urls = []

    def get(self, url: str) -> bytes:
        self.urls.append(url)
        return self.content[url.removeprefix("https://example.org/abcdef123/")]


def quiet(_: str) -> None:
    pass


def test_the_checksum_is_the_one_that_git_prints():
    assert git_blob(b"hello\n") == "ce013625030ba8dba906f756967f9e9ca394464a"


@pytest.mark.parametrize("answer", ["", "no", "y", "yes please"])
def test_nothing_is_downloaded_without_a_typed_yes(tmp_path, answer):
    web, shown = Web(), []
    with pytest.raises(Refused, match="nothing was downloaded"):
        fetch([source()], tmp_path, ask=lambda _: answer, get=web.get, say=shown.append)
    assert web.urls == [] and list(tmp_path.iterdir()) == []
    assert "MIT" in shown[0] and "abcdef123" in shown[0], "the licence and the version are shown before the question"


def test_no_keyboard_means_no_yes(tmp_path):
    def closed(_: str) -> str:
        raise EOFError
    web = Web()
    with pytest.raises(Refused):
        fetch([source()], tmp_path, ask=closed, get=web.get, say=quiet)
    assert web.urls == []


def test_a_source_without_a_licence_is_refused_before_the_question(tmp_path):
    questions = []
    with pytest.raises(Refused, match="no stated licence"):
        fetch([source(licence="")], tmp_path, ask=lambda q: questions.append(q) or "yes", get=Web().get, say=quiet)
    assert questions == []


def test_after_a_yes_the_files_are_saved_and_not_fetched_again(tmp_path):
    web = Web()
    fetch([source()], tmp_path, ask=lambda _: "yes", get=web.get, say=quiet)
    assert is_complete(source(), tmp_path)
    assert (tmp_path / "set/data/a.txt").read_bytes() == b"spoken words"
    assert len(web.urls) == 2

    def no_question(_: str) -> str:
        raise AssertionError("everything is there, so there is nothing to ask")
    fetch([source()], tmp_path, ask=no_question, get=web.get, say=quiet)
    assert len(web.urls) == 2


def test_a_stopped_download_goes_on_with_the_missing_file(tmp_path):
    fetch([source()], tmp_path, ask=lambda _: "yes", get=Web().get, say=quiet)
    (tmp_path / "set/LICENSE").unlink()
    web = Web()
    fetch([source()], tmp_path, ask=lambda _: "yes", get=web.get, say=quiet)
    assert web.urls == ["https://example.org/abcdef123/LICENSE"]


@pytest.mark.parametrize("content", [b"spoken word!", b"longer than listed"])
def test_a_file_that_changed_online_is_not_saved(tmp_path, content):
    web = Web({**CONTENT, "data/a.txt": content})
    with pytest.raises(Refused, match="not the file that"):
        fetch([source()], tmp_path, ask=lambda _: "yes", get=web.get, say=quiet)
    assert not (tmp_path / "set/data/a.txt").exists()
    assert not is_complete(source(), tmp_path)


def test_the_real_list_names_licence_version_and_checksum_for_every_file():
    for real in datagate.sources():
        assert "MIT" in real.licence and len(real.version) == 40
        assert all(len(file.git_blob) == 40 and file.bytes > 0 for file in real.files)
        assert "{version}" in real.download and "{path}" in real.download
        assert not any(file.path.startswith("data/audio") for file in real.files), "no audio is fetched"
    assert sum(real.bytes for real in datagate.sources()) == pytest.approx(21e6, rel=0.01)
