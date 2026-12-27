import numpy as np
import pytest

from detectcorrect import bias, common, correct, decode, rover, truth, windows
from speechaudio import data


@pytest.fixture(scope="module")
def rows():
    return {r.id: r for r in common.recordings()}


@pytest.fixture(scope="module")
def items():
    from speechaudio import settings
    from speechunits.source import load_reference
    return {i.id: i for i in load_reference(settings.METADATA).items}


def test_vote_takes_the_majority_and_drops_a_single_extra_word():
    assert rover.vote(["pay $47.18 now", "pay $67.18 now", "pay $67.18 now"]) == "pay $67.18 now"
    assert rover.vote(["the red box is here", "the red box here", "the red box here"]) == "the red box here"
    assert rover.vote(["send it today", "send today", "send it today please"]) == "send it today"
    assert rover.vote(["a b", "a c"]) == "a b"  # a tie goes to the first
    assert rover.vote(["one text"]) == "one text"


def test_guard_refuses_new_numbers_and_lost_text():
    candidates = ["pay $1,250.75 on May 3", "pay $1,215.75 on May 3"]
    assert correct.guard(candidates, "pay $1,215.75 on May 3") == ""
    assert correct.guard(candidates, "pay $1250.75 on May 3") == ""  # only the comma went away
    assert "1251.75" in correct.guard(candidates, "pay $1,251.75 on May 3")
    assert correct.guard(["one two three four five six seven"], "one two") == "length"
    assert correct.guard(candidates, "") == "empty"


def test_a_refused_answer_is_replaced_by_the_first_hypothesis(monkeypatch):
    monkeypatch.setattr(correct, "ask", lambda c: "pay $9")
    row = correct.correct_windows([{"nbest": [{"text": "pay $5"}, {"text": "pay $6"}]}])
    assert (row["text"], row["guarded"]) == ("pay $9", "pay $5") and row["refusals"][0]


def test_the_true_text_has_no_error_against_itself(rows, items):
    for r in list(rows.values())[::10]:
        for text in (r.written, r.spoken):
            assert all(e.right for e in truth.entities_in(r, text)), r.id
            assert all(a.label == "kept" for a in truth.amounts_in(items[r.id], text)), r.id


def test_a_changed_amount_is_wrong_and_the_second_system_flags_it(rows, items):
    r = next(r for r in rows.values() if "$947.20" in r.written)
    good, bad = (truth.amounts_in(items[r.id], t) for t in (r.written, r.written.replace("$947.20", "$747.20")))
    changed = [(a, b) for a, b in zip(good, bad, strict=True) if b.label != "kept"]
    assert len(changed) == 1
    wrong_text, right_text = r.written.replace("$947.20", "$747.20"), r.written
    for first, second in ((wrong_text, right_text), (right_text, wrong_text)):
        found = truth.disagreements(first, second)
        assert len(found.first) == 1 and not found.second
        assert truth.flagged(found, *(changed[0] if first == right_text else changed[0][::-1]))
    assert truth.disagreements(right_text, right_text) == truth.Flags(set(), set())
    lost = truth.disagreements(r.written.replace("$947.20", "that"), right_text)  # the first system lost the amount
    assert not lost.first and len(lost.second) == 1
    a, b = changed[0][1].span
    assert "747.20" in r.written.replace("$947.20", "$747.20")[a:b]
    wrong = [e for e in truth.entities_in(r, r.written.replace("$947.20", "$747.20")) if not e.right]
    assert len(wrong) == 1


def test_word_labels_accept_both_forms(rows):
    r = rows["technical_it_dev_016"]
    for text in (r.written, r.spoken):
        assert not any(w.wrong for w in truth.judge_words(r, [[" " + w, 0.5] for w in text.split()])[1])
    words = [[" " + w, 0.5] for w in r.written.replace("ledger service", "letter service").split()]
    text, judged = truth.judge_words(r, words)
    assert [text[w.start:w.end] for w in judged if w.wrong] == ["letter"]


def test_lowest_confidence_in_a_place():
    text, places = truth.place_words([[" pay", 0.9], [" $5", 0.4], [".20", 0.2], [" now", 0.1]])
    assert text == " pay $5.20 now"
    assert truth.lowest((5, 10), places) == 0.2
    assert truth.lowest((14, 14), places) == 0.0


def test_tokens_become_words_with_the_lowest_probability():
    assert decode.words_of_tokens([" Pay", " $", "5", ".", "20", " now"], [.9, .8, .7, .95, .6, .5]) == \
        [(" Pay", .9), (" $5.20", .6), (" now", .5)]


def test_windows_cover_everything_and_cut_in_the_quiet():
    sound = np.random.default_rng(3).normal(0, 0.1, 70 * windows.RATE).astype(np.float32)
    sound[25 * windows.RATE:26 * windows.RATE] = 0
    found = windows.cuts(sound)
    assert found[0][0] == 0 and found[-1][1] == len(sound)
    assert all(a[1] == b[0] for a, b in zip(found, found[1:]))
    assert 25 <= found[0][1] / windows.RATE <= 26
    assert all((b - a) / windows.RATE <= windows.LONGEST for a, b in found)


def test_prompts_come_from_train_speakers_only():
    train = common.recordings("train")
    sentences = bias.example_sentences(train)
    text = " ".join(r.written for r in train)
    assert sentences and all(s in text for s in sentences)
    import json
    saved = json.loads((common.RUNS / "prompts.json").read_text())
    assert {i for i in saved["built_from"]} == {r.id for r in train}


def test_no_healthcare_row_is_used():
    assert len(data.recordings()) == 262
    assert not any(r.domain == "healthcare_admin" for r in common.recordings())
