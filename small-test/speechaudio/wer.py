"""Word error rate after one stated normalization. Rule 3."""

import json
from collections.abc import Callable
from functools import cache

import jiwer

from . import settings

Counts = tuple[int, int, int, int]  # substitutions, deletions, insertions, reference words


@cache
def normalizer() -> Callable[[str], str]:
    from transformers.models.whisper.english_normalizer import EnglishTextNormalizer
    return EnglishTextNormalizer(json.loads((settings.TURBO / "normalizer.json").read_text(encoding="utf-8")))


def count(reference: str, transcript: str) -> Counts:
    """The word errors of one recording."""
    normal = normalizer()
    result = jiwer.process_words(" ".join(normal(reference).split()), " ".join(normal(transcript).split()))
    return result.substitutions, result.deletions, result.insertions, \
        result.hits + result.substitutions + result.deletions
