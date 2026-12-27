"""The second-system check for every pair of systems. Rules F3 and G2 of SCORING.md."""

import statistics
from collections import defaultdict
from collections.abc import Sequence
from typing import Any

from .align import pair
from .check_results import Resampling, Tally
from .checks import second_system_asks
from .quantity import Quantity
from .readings import Reading, Transcripts
from .score import KEPT, SILENT
from .source import System


class SecondSystem:
    """Compares two transcripts of one recording with each other. The true text is not used."""

    def __init__(self, transcripts: Transcripts) -> None:
        self.lines = {key: written.line for key, written in transcripts.items()}
        self._opposite: dict[tuple[str, str, str], dict[int, int]] = {}

    def opposite(self, recording: str, in_use: str, second: str) -> dict[int, int]:
        """For each quantity of the system in use: what stands at the same place in the second transcript.

        Two transcripts are aligned once, for both directions. Only the quantities are remembered, because a
        whole alignment for every pair would fill the memory.
        """
        if (recording, in_use, second) not in self._opposite:
            mine, other = self.lines[recording, in_use].pieces, self.lines[recording, second].pieces
            found = pair(self.lines[recording, in_use], self.lines[recording, second])
            self._opposite[recording, in_use, second] = {
                i: j for i, j in found.items() if isinstance(mine[i], Quantity)}
            self._opposite[recording, second, in_use] = {
                j: i for i, j in found.items() if isinstance(other[j], Quantity)}
        return self._opposite[recording, in_use, second]

    def asks(self, reading: Reading, second: str, size_rule: str) -> bool:
        """Would the second system lead to a question about this reading?"""
        mine, other = self.lines[reading.recording, reading.system], self.lines[reading.recording, second]
        opposite = self.opposite(reading.recording, reading.system, second)
        for quantity, place in reading.written(mine):
            there = opposite.get(place)
            if second_system_asks(quantity, None if there is None else other.pieces[there], size_rule):
                return True
        return False


def all_pairs(readings: Sequence[Reading], systems: Sequence[System], check: SecondSystem, size_rule: str,
              how: Resampling) -> dict[str, Any]:
    """The check over all ordered pairs of systems from different companies. Each pair counts once."""
    by_system: dict[str, list[Reading]] = defaultdict(list)
    for reading in readings:
        by_system[reading.system].append(reading)
    tally, rates, pairs = Tally(), [], 0
    missed_by_both: set[tuple[str, str]] = set()
    for in_use in systems:
        for second in systems:
            if in_use.company == second.company:
                continue
            pairs += 1
            answers = []
            for reading in by_system[in_use.id]:
                asks = reading.label.name in (KEPT, SILENT) and check.asks(reading, second.id, size_rule)
                tally.add(reading, asks)
                if reading.label.name == SILENT:
                    answers.append(asks)
                    if not asks:
                        missed_by_both.add(reading.key)
            if answers:
                rates.append(sum(answers) / len(answers))
    return {**tally.result(how), "pairs": pairs, "pairs_with_a_silent_error": len(rates),
            "plain_average_of_pairs": statistics.mean(rates) if rates else None,
            "same_wrong_quantity_from_two_companies": len(missed_by_both)}
