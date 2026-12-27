import pytest
from speechunits.align import line
from speechunits.quantity import read
from speechunits.readings import align_all, label_all
from speechunits.source import Item, TrueQuantity

from speechaudio import amounts, data, score, settings, wer

needs_data = pytest.mark.skipif(not (settings.METADATA.exists() and settings.TURBO.exists()),
                                reason="the public data is not on this computer")


def item(said="set the pressure to fifteen bar and wait for the green light"):
    start = said.index("fifteen bar")
    quantity = TrueQuantity("q", 0, "measurement", "fifteen bar", "15 bar", (start, start + 11), tuple(read("15 bar")),
                            (4,))
    return Item("a", "s", "x", said, line(said), (quantity,))


@pytest.mark.parametrize(("text", "label"), [
    ("Set the pressure to 15 bar and wait for the green light.", "kept"),
    ("Set the pressure to fifteen bar and wait for the green light.", "kept"),
    ("Set the pressure to 50 bar and wait for the green light.", "silent"),
    ("Set the pressure to 15 and wait for the green light.", "visible"),
    ("Set the pressure to 15 meters and wait for the green light.", "visible"),
    ("Set the pressure and wait for the green light.", "visible"),
    ("", "visible"),
])
def test_one_amount(text, label):
    [reading] = amounts.read_transcript(item(), text, settings.SIZE_RULE, settings.STRICT_RULE)
    assert reading.label.name == label


def test_equal_values_share_the_best_rank():
    assert score.rank({"a": 0.1, "b": 0.1, "c": 0.2, "d": 0.0}) == {"a": 2, "b": 2, "c": 4, "d": 1}


def test_examples_start_with_the_largest_silent_error_and_show_each_recording_once():
    def reading(recording, text):
        [found] = amounts.read_transcript(item(), text, settings.SIZE_RULE, settings.STRICT_RULE)
        return amounts.Reading(recording, *(getattr(found, f) for f in
                               ("quantity", "type", "true", "label", "strict", "said", "written")))
    small, large = "Set the pressure to 16 bar and wait", "Set the pressure to 150 bar and wait"
    chosen = score.choose_examples({"m": [reading("r1", ""), reading("r2", small), reading("r2", large),
                                          reading("r3", small)]}, {})
    assert [(row["recording"], row["label"]) for row in chosen] == [("r2", "silent"), ("r3", "silent"), ("r1", "visible")]
    assert chosen[0]["factor"] == pytest.approx(10)


@needs_data
def test_word_errors_by_hand():
    assert wer.count("Send it to the red door, please.", "send it to a red door") == (1, 1, 0, 7)
    assert wer.count("five words are said here", "") == (0, 5, 0, 5)
    assert wer.count("It costs $20.", "It costs twenty dollars") == (0, 0, 0, 3)
    assert wer.count("The colour is grey", "the color is gray") == (0, 0, 0, 4)


@needs_data
def test_the_labels_are_those_of_the_step_1_program():
    """The same transcript gets the same label here as in the larger program one folder up."""
    _, released = data.released()
    transcripts = align_all(released)
    for rule, field in ((settings.SIZE_RULE, "label"), (settings.STRICT_RULE, "strict")):
        theirs = {(r.system, r.recording, r.quantity): r.label for r in label_all(released, transcripts, rule)}
        ours = {(s.id, r.recording, r.quantity): getattr(r, field) for s in released.systems for i in released.items
                for r in amounts.read_transcript(i, i.transcripts[s.id], settings.SIZE_RULE, settings.STRICT_RULE)}
        assert ours == theirs


def test_the_pooled_numbers_leave_out_a_system_with_most_amounts_wrong():
    [right] = amounts.read_transcript(item(), "Set the pressure to 15 bar and wait", "half_percent", "every_digit")
    [silent] = amounts.read_transcript(item(), "Set the pressure to 50 bar and wait", "half_percent", "every_digit")
    [visible] = amounts.read_transcript(item(), "Set the pressure and wait", "half_percent", "every_digit")
    benchmark = {("good", "a", "q"): False, ("weak", "a", "q"): False}
    found = score.pool({"good": [right, silent], "weak": [right, visible, visible]}, benchmark)
    assert found["systems_left_out"] == ["weak"]
    assert (found["readings"], found["wrong"], found["silent"], found["silent_confirmed"]) == (2, 1, 1, 1)


@needs_data
def test_the_lower_of_both_forms_is_taken_for_each_recording():
    recording = data.Recording("a", "a.wav", 1.0, "d", "e", "x", "s", "call 212-555-0100 now", "call two one two now")
    empty = Item("a", "s", "x", "call", line("call"), ())
    result, _, _ = score.score_system({"a": "call two one two now"}, [recording], {"a": empty})
    assert result["wer_spoken"] == result["wer_lower_of_both"] == 0 < result["wer"]["value"]
