import asyncio

import numpy as np
from phonestream import client, metrics, server
from phonestream.agreement import LocalAgreement, Word
from phonestream.config import RATE
from phonestream.session import CHUNK, Session, Settings, join


def words(text: str, start: float = 0.0) -> list[Word]:
    return [Word(start + i, start + i + 0.9, w) for i, w in enumerate(text.split())]


def said(items) -> str:
    return " ".join(w.text for w in items)


def test_a_word_is_settled_when_two_decodes_agree():
    a = LocalAgreement()
    assert a.add(words("send four")) == []
    assert said(a.add(words("send forty dollars"))) == "send"
    assert said(a.add(words("send forty dollars now"))) == "forty dollars"
    assert said(a.finish()) == "now"


def test_settled_words_do_not_come_back_and_are_not_taken_back():
    a = LocalAgreement()
    a.add(words("one two"))
    a.add(words("one two three"))
    a.add([Word(1.95, 2.0, "two"), *words("three four", 2.05)])  # "two" again, a little later than before
    a.finish(words("ONE too three four"))
    assert said(a.settled) == "one two three four"


def test_a_word_stretched_by_a_pause_does_not_swallow_the_next_word():
    a = LocalAgreement()
    first = [Word(0, 1, "same"), Word(1, 4, "address...")]  # the model stretched the word over the pause
    a.add(first)
    a.add(first)
    assert said(a.settled) == "same address..."
    a.finish([Word(0, 1, "same"), Word(1, 2, "address"), Word(3.2, 3.6, "comes"), Word(3.6, 4.4, "back")])
    assert said(a.settled) == "same address... comes back"


def test_after_a_cut_the_decode_begins_with_the_last_settled_word():
    a = LocalAgreement()
    a.add(words("one two three"))
    a.add(words("one two three"))
    a.trimmed()
    a.finish(words("three four", 2))
    assert said(a.settled) == "one two three four"


def test_a_long_utterance_is_cut_and_loses_nothing():
    session = Session(lambda sound, prompt="": numbered(session, sound), Settings(longest=5.0), Loud())
    sound = np.concatenate([np.zeros(RATE), np.full(20 * RATE, 0.5), np.zeros(RATE)]).astype(np.float32)
    settled = []
    longest = 0
    for i in range(0, len(sound), 320):
        if session.push(sound[i:i + 320]) or session.due():
            settled += [w[2] for w in session.step()["new"]]
        longest = max(longest, len(session.sound))
    assert settled == [f"w{i}" for i in range(20)]
    assert longest < 9 * RATE


def test_with_context_the_words_before_are_heard_again_but_settled_once():
    heard = []

    def model(sound, prompt=""):
        found = numbered(session, sound)
        heard.append([w.text for w in found])
        return found

    session = Session(model, Settings(context=5.0), Loud())
    sound = np.concatenate([np.full(12 * RATE, 0.5), np.zeros(RATE)]).astype(np.float32)
    sound[4 * RATE:5 * RATE] = 0  # a pause: word 3 falls into it, and the stand-in still "hears" it
    settled = []
    for i in range(0, len(sound), 320):
        if session.push(sound[i:i + 320]) or session.due():
            settled += [w[2] for w in session.step()["new"]]
    assert "w1" in heard[-1] and "w10" in heard[-1]
    assert settled == [w for w in dict.fromkeys(settled)] and settled[:3] == ["w0", "w1", "w2"] and settled[-1] == "w10"


def numbered(session, sound) -> list[Word]:
    """The model stand-in for a long call: word k is spoken in second k+1, whatever part of the sound is left."""
    base = session.offset / RATE
    end = base + len(sound) / RATE
    return [Word(k + 1 - base, k + 1.9 - base, f"w{k}") for k in range(20) if k + 1 >= base and k + 1.9 <= end]


def test_an_amount_is_one_word():
    pieces = [(0, 1, " $47"), (1, 2, ",950"), (2, 3, ".80"), (3, 4, " is"), (4, 5, " due.")]
    assert [w.text for w in join(pieces)] == ["$47,950.80", "is", "due."]
    assert join(pieces)[0].end == 3


def test_changed_words_count_everything_behind_the_first_difference():
    assert metrics.changed([["a"], ["a", "b"], ["a", "c", "d"], ["A", "c", "d."]]) == 1
    assert metrics.changed([["a", "b", "c"], ["x", "b", "c"]]) == 3
    assert metrics.corrected([["a", "b", "c"], ["x", "b", "c", "d"]]) == 1
    assert metrics.corrected([["a", "b", "c"], ["a", "c"]]) == 1


class Loud:
    """A stand-in for the voice detector: loud sound is speech."""

    def __call__(self, chunk):
        return float(np.abs(chunk).max() > 0.1)


def steps_of(sound: np.ndarray) -> list[Word]:
    """A stand-in for the model: one word for each second of loud sound that is complete."""
    loud = np.flatnonzero(np.abs(sound) > 0.1)
    first = loud[0] / RATE if len(loud) else 0
    return [Word(first + i, first + i + 0.9, f"w{i}") for i in range(int(len(loud) / RATE + 0.05))]


def play(early: bool) -> list[dict]:
    session = Session(lambda sound, prompt="": steps_of(sound), Settings(early=early), Loud())
    sound = np.concatenate([np.zeros(RATE), np.full(int(3.4 * RATE), 0.5), np.zeros(2 * RATE)]).astype(np.float32)
    events = []
    for i in range(0, len(sound), 320):
        if session.push(sound[i:i + 320]) or session.due():
            events.append(session.step())
    return events


def test_an_utterance_opens_settles_and_closes():
    events = play(early=True)
    final = events[-1]
    assert [e["type"] for e in events].count("final") == 1 and final["type"] == "final"
    assert [w[2] for e in events for w in e["new"]] == ["w0", "w1", "w2"]
    assert abs(final["speech_start"] - 1) < 2 * CHUNK / RATE and abs(final["speech_end"] - 4.4) < 2 * CHUNK / RATE
    assert final["heard_to"] - final["speech_end"] >= 0.5


def test_the_early_decode_saves_the_work_at_the_end():
    assert play(early=True)[-1]["decoded"] is False
    assert play(early=False)[-1]["decoded"] is True


def slow(sound, prompt=""):
    import time
    time.sleep(0.1)
    return steps_of(sound)


def over_the_network(pace: str, monkeypatch) -> tuple[list[dict], dict]:
    monkeypatch.setattr("phonestream.session.Voice", Loud)
    sound = np.concatenate([np.zeros(RATE // 2), np.full(2 * RATE, 0.5), np.zeros(RATE)])
    raw = (sound * 32767).astype("<i2").tobytes()

    async def go():
        listening = await server.serve(slow)
        url = f"ws://127.0.0.1:{listening.sockets[0].getsockname()[1]}"
        found = await client.send(url, "pcm16", [raw[i:i + 640] for i in range(0, len(raw), 640)], {"pace": pace})
        listening.close()
        return found

    return asyncio.run(go())


def test_both_paces_give_the_same_text_and_nearly_the_same_times(monkeypatch):
    (real, _), (virtual, work) = over_the_network("real", monkeypatch), over_the_network("virtual", monkeypatch)
    assert work["frames"] == 175
    for events in (real, virtual):
        assert [w[2] for e in events for w in e["new"]] == ["w0", "w1"]
        assert all(e["t"] >= e["heard_to"] for e in events)  # no text about sound that has not arrived
    # The computer can be busy with other work, so one late event is allowed: the median has to agree.
    assert abs(len(real) - len(virtual)) <= 1
    assert np.median([abs(a["t"] - b["t"]) for a, b in zip(real, virtual, strict=False)]) < 0.08


def test_a_slow_model_delays_the_text_in_the_virtual_pace(monkeypatch):
    events, _ = over_the_network("virtual", monkeypatch)
    decoded = [e for e in events if e["decoded"]]
    assert all(e["t"] - e["heard_to"] >= 0.1 for e in decoded)
