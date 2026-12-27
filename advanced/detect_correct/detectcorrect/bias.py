"""Build the prompts for contextual biasing, from the written texts of the train speakers only."""

import re
from collections import Counter

from speechaudio import wer
from speechaudio.data import Recording, our_texts

from . import common, truth

LIMIT = 200  # tokens of Whisper; the model keeps at most 223 in front of a window
BASE = {"tiny": "tiny_bias_none", "turbo": "turbo_words"}


def missed_terms(train: list[Recording], texts: dict[str, str]) -> list[str]:
    """Words of the true texts that the model missed on train speakers, by how often and how much of the time."""
    missed, all_ = Counter(), Counter()
    form: dict[str, str] = {}
    for r in train:
        said = truth.tokens(texts[r.id])
        good = truth.hits(r.written, said)
        for i, (word, a, b) in enumerate(truth.tokens(r.written)):
            all_[word] += 1
            missed[word] += i not in good
            form.setdefault(word, r.written[a:b])
    enough = [w for w in missed if missed[w] >= 2 and len(w) >= 4 and w.isalpha()]
    return [form[w] for w in sorted(enough, key=lambda w: (-missed[w] * missed[w] / all_[w], w))]


def example_sentences(train: list[Recording]) -> list[str]:
    """Whole sentences that show how values are written. Greedy: the sentence that adds the most new kinds of values."""
    pool = []
    for r in train:
        for m in re.finditer(r"\S.*?[.?!](?=\s|$)", r.written):
            kinds = {e.type for e in truth.entities()[r.id] if m.start() <= e.written_at[0] and e.written_at[1] <= m.end()}
            if kinds:
                pool.append((m.group(), kinds))
    result: list[str] = []
    covered: set[str] = set()
    while pool:
        text, kinds = max(pool, key=lambda x: (len(x[1] - covered) / len(x[0]), x[0]))
        if not kinds - covered:
            break
        result.append(text)
        covered |= kinds
    return result


def fit(parts: list[str], glue: str, limit: int) -> str:
    """As many parts as fit into the limit, in their order."""
    from speechaudio import settings
    from transformers import WhisperTokenizer
    tokenizer = WhisperTokenizer.from_pretrained(settings.TURBO, local_files_only=True)
    text = ""
    for part in parts:
        longer = text + glue + part if text else part
        if len(tokenizer.encode(longer, add_special_tokens=False)) <= limit:
            text = longer
    return text


def build() -> None:
    train = common.recordings("train")
    texts, _ = our_texts("ours_whisper_tiny_en", [r.id for r in train])
    turbo_texts, _ = our_texts("ours_whisper_large_v3_turbo", [r.id for r in train])
    terms = missed_terms(train, {i: texts[i] + " " for i in texts})
    hard = [t for t in missed_terms(train, turbo_texts) if t in terms]
    terms = hard + [t for t in terms if t not in hard]
    sentences = example_sentences(train)
    prompts = {"terms": fit(terms, ", ", LIMIT), "examples": fit(sentences, " ", LIMIT),
               "both": fit(terms, ", ", LIMIT // 2) + ". " + fit(sentences, " ", LIMIT // 2)}
    common.save("prompts.json", {"built_from": [r.id for r in train], "speakers": len({r.speaker for r in train}),
                                 "prompts": prompts})
    for name, text in prompts.items():
        print(name, ":", text, flush=True)


def word_errors(rows: list[Recording], name: str) -> float:
    done = common.finished(common.RUNS / f"{name}.jsonl")
    counts = [wer.count(r.written, done[r.id]["text"]) for r in rows]
    return sum(sum(c[:3]) for c in counts) / sum(c[3] for c in counts)


def dev_rates(model: str) -> dict[str, float]:
    names = {"none": BASE[model], **{n: f"{model}_bias_{n}" for n in ("terms", "examples", "both")}}
    return {n: word_errors(common.recordings("dev"), run) for n, run in names.items()}


def chosen(model: str) -> str:
    """The prompt with the lowest word error rate on the dev speakers."""
    rates = dev_rates(model)
    return min((n for n in rates if n != "none"), key=rates.__getitem__)
