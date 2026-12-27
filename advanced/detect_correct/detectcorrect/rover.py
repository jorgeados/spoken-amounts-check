"""A word vote over several transcripts (the idea of ROVER: one network of word places, then a majority vote)."""

from collections import Counter
from collections.abc import Sequence

NOTHING = ""  # this transcript has no word at this place
Place = list[tuple[str, str]]  # for each transcript so far: the word as compared, and as written


def _key(word: str) -> str:
    return word.lower().strip(".,;:!?\"'()[]") or word


def _add(network: list[Place], words: list[str], before: int) -> list[Place]:
    """Align one more transcript with the network. An equal word at a place costs nothing, everything else costs 1."""
    keys = [_key(w) for w in words]
    known = [{k for k, _ in place} for place in network]
    n, m = len(network), len(words)
    skip = [0 if NOTHING in k else 1 for k in known]
    cost = [[0] * (m + 1) for _ in range(n + 1)]
    for i in range(1, n + 1):
        cost[i][0] = cost[i - 1][0] + skip[i - 1]
    for j in range(1, m + 1):
        cost[0][j] = j
    for i in range(1, n + 1):
        row, above = cost[i], cost[i - 1]
        for j in range(1, m + 1):
            row[j] = min(above[j - 1] + (keys[j - 1] not in known[i - 1]), above[j] + skip[i - 1], row[j - 1] + 1)
    result: list[Place] = []
    i, j = n, m
    while i or j:
        if i and j and cost[i][j] == cost[i - 1][j - 1] + (keys[j - 1] not in known[i - 1]):
            i, j = i - 1, j - 1
            result.append([*network[i], (keys[j], words[j])])
        elif i and cost[i][j] == cost[i - 1][j] + skip[i - 1]:
            i -= 1
            result.append([*network[i], (NOTHING, NOTHING)])
        else:
            j -= 1
            result.append([(NOTHING, NOTHING)] * before + [(keys[j], words[j])])
    return result[::-1]


def vote(texts: Sequence[str]) -> str:
    """The majority word at each place. A tie goes to the transcript that stands first in the list."""
    network: list[Place] = [[(_key(w), w)] for w in texts[0].split()]
    for before, text in enumerate(texts[1:], 1):
        network = _add(network, text.split(), before)
    result = []
    for place in network:
        votes = Counter(k for k, _ in place)
        most = max(votes.values())
        result.append(next(w for k, w in place if votes[k] == most))
    return " ".join(w for w in result if w)
