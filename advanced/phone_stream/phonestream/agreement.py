"""Local agreement: a word is shown as settled only when two decodes in a row agree on it.

The method is the one known from whisper-streaming (Machacek, Dabre, Bojar 2023, "Turning Whisper into Real-Time
Transcription System"), written new here. Settled words are never taken back.
"""

from dataclasses import dataclass, field


@dataclass(frozen=True)
class Word:
    start: float  # seconds of the call
    end: float
    text: str


def key(text: str) -> str:
    """Two decodes agree on a word when it is the same without case and outer punctuation."""
    return text.casefold().strip(" .,;:!?\"'()[]-") or text.strip()


def common(a: list[Word], b: list[Word]) -> int:
    """How many words at the start are the same."""
    count = 0
    for x, y in zip(a, b, strict=False):
        if key(x.text) != key(y.text):
            break
        count += 1
    return count


@dataclass
class LocalAgreement:
    settled: list[Word] = field(default_factory=list)
    tail: list[Word] = field(default_factory=list)  # the last decode behind the settled words
    gone: int = 0  # settled words whose sound was cut away

    def trimmed(self) -> None:
        """The sound before the last settled word is gone, so later decodes begin with that word."""
        self.gone = len(self.settled) - 1

    def _behind(self, words: list[Word]) -> list[Word]:
        """Drop the words of a new decode that are settled already.

        The two are matched by their texts. The first version matched by time, as whisper-streaming does, and lost words:
        when a speaker pauses, the model stretches the word before the pause, and the next word seemed to be settled.
        """
        heard = self.settled[self.gone:]
        if not heard or not words:
            return words
        a, b = [key(w.text) for w in heard], [key(w.text) for w in words]
        costs = list(range(len(b) + 1))  # edits between no settled word and the first j new words
        for i, x in enumerate(a, 1):
            row = [i]
            for j, y in enumerate(b, 1):
                row.append(min(costs[j - 1] + (x != y), costs[j] + 1, row[j - 1] + 1))
            costs = row
        least = min(costs)
        border = heard[-1].end
        # Where several places fit equally well, the time decides.
        best = min((j for j, c in enumerate(costs) if c == least),
                   key=lambda j: abs((words[j].start if j < len(words) else words[-1].end) - border))
        return words[best:]

    def add(self, words: list[Word]) -> list[Word]:
        """Take a new decode. Returns the words that are settled now."""
        fresh = self._behind(words)
        n = common(self.tail, fresh)
        new, self.tail = fresh[:n], fresh[n:]
        self.settled += new
        return new

    def finish(self, words: list[Word] | None = None) -> list[Word]:
        """The utterance is over: everything of the last decode is settled."""
        new = self.tail if words is None else self._behind(words)
        self.settled += new
        self.tail = []
        return new
