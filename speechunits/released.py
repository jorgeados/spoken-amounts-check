"""Read one released file: the transcripts of one system, and the benchmark's own decisions.

The layout, as found in all 28 files: `items` holds one entry for each recording, with `audio_id`,
`model_transcript` and `entity_matches`. A match has `target_index` (the place of the true value in the metadata),
`canonical` (its written form), `present` (is it right in the transcript?) and a `reason`. The file also gives its
own totals in `aggregate`. The reader checks all of it, so a file with another layout or a missing row stops the run.
"""

import json
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path


class BadData(Exception):
    """The files are not what the program expects. The message never shows a transcript."""


@dataclass(frozen=True)
class Decision:
    right: bool
    reason: str


@dataclass(frozen=True)
class Released:
    """What the benchmark released for one recording and one system."""

    text: str
    decisions: tuple[Decision, ...]  # one for each true value, in the order of the metadata


def read_released(path: Path, values: Mapping[str, Sequence[str]]) -> dict[str, Released]:
    """The transcripts and decisions of one system, by recording.

    `values` gives the written forms of the true values of each recording. They must stand in the file in the same
    order, because the place is the only link between a decision and its value.
    """
    try:
        document = json.loads(path.read_text(encoding="utf-8"))
        result = {}
        for row in document["items"]:
            matches = row["entity_matches"]
            if [match["target_index"] for match in matches] != list(range(len(matches))) or \
                    [match["canonical"] for match in matches] != list(values.get(row["audio_id"], ())):
                raise BadData(f"{path.name}: the values of recording {row['audio_id']} are not those of the metadata")
            result[row["audio_id"]] = Released(
                row["model_transcript"], tuple(Decision(match["present"], match["reason"]) for match in matches))
        totals = document["aggregate"]["present_entity_count"], document["aggregate"]["entity_count"]
    except (KeyError, TypeError) as missing:
        raise BadData(f"{path.name} has another layout: {missing!r}") from missing
    if result.keys() != values.keys() or len(document["items"]) != len(values):
        raise BadData(f"{path.name} does not hold every recording exactly once")
    decisions = [decision.right for row in result.values() for decision in row.decisions]
    if (sum(decisions), len(decisions)) != totals:
        raise BadData(f"{path.name}: {sum(decisions)} of {len(decisions)} values are right, but the file gives "
                      f"{totals[0]} of {totals[1]} as its own totals")
    return result
