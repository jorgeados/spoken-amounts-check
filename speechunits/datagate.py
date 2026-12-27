"""The data gate: show what would be downloaded, wait for a typed yes, and check every file.

Only the owner types the yes. A source without a licence is refused before the question. Each file must have the
size and the checksum that `sources.toml` lists, so a file that changed online is never used by accident.
"""

import hashlib
import json
import tomllib
import urllib.parse
import urllib.request
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

SOURCES = Path(__file__).parents[1] / "sources.toml"
MANIFEST = "manifest.json"


class Refused(Exception):
    """The gate stopped. Nothing after this point was downloaded."""


@dataclass(frozen=True)
class RemoteFile:
    path: str
    bytes: int
    git_blob: str


@dataclass(frozen=True)
class Source:
    name: str
    what: str
    page: str
    version: str
    download: str
    licence: str
    licence_url: str
    checked_on: str
    may_republish: bool
    files: tuple[RemoteFile, ...]

    @property
    def bytes(self) -> int:
        return sum(file.bytes for file in self.files)

    def folder(self, home: Path) -> Path:
        return home / self.name


def sources(path: Path = SOURCES) -> list[Source]:
    rows = tomllib.loads(path.read_text(encoding="utf-8"))["source"]
    return [Source(files=tuple(RemoteFile(**file) for file in row.pop("file")),
                   **{**row, "checked_on": str(row["checked_on"])}) for row in rows]


def git_blob(data: bytes) -> str:
    """The checksum that git, GitHub and Hugging Face print for a file."""
    return hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest()


def is_complete(source: Source, home: Path) -> bool:
    """True when every file is there with the listed checksum. This needs no network."""
    folder = source.folder(home)
    return all((folder / file.path).is_file() and git_blob((folder / file.path).read_bytes()) == file.git_blob
               for file in source.files)


def describe(source: Source) -> str:
    return "\n".join([
        f"{source.name}: {source.what}",
        f"  from      {source.page}",
        f"  version   {source.version}",
        f"  size      {source.bytes / 1e6:.1f} MB in {len(source.files)} files",
        f"  licence   {source.licence or 'none stated'} ({source.licence_url}), checked on {source.checked_on}"])


def _get(url: str) -> bytes:
    request = urllib.request.Request(url, headers={"User-Agent": "speech-units-check"})
    with urllib.request.urlopen(request, timeout=60) as answer:
        data: bytes = answer.read()
    return data


def _answer(ask: Callable[[str], str], question: str) -> str:
    """The typed answer. No keyboard means no yes."""
    try:
        return ask(question).strip().lower()
    except EOFError:
        return ""


def fetch(wanted: list[Source], home: Path, ask: Callable[[str], str] = input,
          get: Callable[[str], bytes] = _get, say: Callable[[str], None] = print) -> None:
    """Download what is missing, after one typed yes for everything that is shown.

    Files that are already there with the right checksum are not fetched again, so a stopped download goes on
    where it stopped.
    """
    missing = [source for source in wanted if not is_complete(source, home)]
    if not missing:
        say("All files are there, and their checksums match. Nothing is downloaded.")
        return
    for source in missing:
        if not source.licence:
            raise Refused(f"{source.name} has no stated licence, so it is not downloaded")
        say(describe(source) + "\n")
    say(f"The files go to {home}")
    if _answer(ask, f"Download {sum(s.bytes for s in missing) / 1e6:.1f} MB? Type yes: ") != "yes":
        raise Refused("no typed yes, so nothing was downloaded")
    for source in missing:
        _fetch_one(source, home, get, say)


def _fetch_one(source: Source, home: Path, get: Callable[[str], bytes], say: Callable[[str], None]) -> None:
    folder = source.folder(home)
    manifest = {}
    for file in source.files:
        target = folder / file.path
        if target.is_file() and git_blob(target.read_bytes()) == file.git_blob:
            data = target.read_bytes()
        else:
            data = get(source.download.format(version=source.version, path=urllib.parse.quote(file.path)))
            if len(data) != file.bytes or git_blob(data) != file.git_blob:
                raise Refused(f"{file.path} is not the file that sources.toml lists. It was not saved")
            target.parent.mkdir(parents=True, exist_ok=True)
            part = target.with_name(target.name + ".part")
            part.write_bytes(data)
            part.replace(target)
            say(f"  saved {file.path}")
        manifest[file.path] = {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}
    (folder / MANIFEST).write_text(json.dumps(manifest, indent=1, sort_keys=True) + "\n", encoding="utf-8")
