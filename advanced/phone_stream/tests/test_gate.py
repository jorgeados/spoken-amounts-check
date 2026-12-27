import json
from types import SimpleNamespace

from phonestream import gate
from phonestream.config import RUNS
from speechaudio import data, transcribe


def rows(errors: int, wrong: int = 0, count: int = 20) -> dict:
    return {f"r{i}": {"speaker": f"s{i // 2}", "errors": errors, "words": 100, "wrong": wrong if i == 0 else 0, "amounts": 2}
            for i in range(count)}


def test_the_same_run_passes():
    assert gate.decide(rows(10), rows(10), 0.5, 1)["passed"]


def test_a_small_loss_inside_the_margin_passes():
    assert gate.decide(rows(11), rows(10), 1.5, 1)["passed"]


def test_more_word_errors_fail():
    found = gate.decide(rows(12), rows(10), 0.5, 1)
    assert not found["passed"] and "2.00 points worse" in found["reasons"][0]


def test_more_wrong_amounts_fail_even_with_fewer_word_errors():
    found = gate.decide(rows(5, wrong=2), rows(10), 0.5, 1)
    assert not found["passed"] and "2 more wrong amounts" in found["reasons"][0]


def test_a_missing_recording_fails():
    assert not gate.decide(rows(10, count=19), rows(10), 0.5, 1)["passed"]


def test_an_empty_run_fails():
    assert not gate.decide({}, rows(10), 0.5, 1)["passed"]


def test_the_command_returns_exit_code_1_for_a_worse_run(tmp_path, monkeypatch):
    """The whole way: transcripts in a log, the real scorer, the exit code."""
    monkeypatch.setattr(gate, "BASELINES", tmp_path)
    chosen = [r for r in data.recordings() if r.domain == "finance_billing"][:6]

    def write(name: str, change) -> str:
        path = tmp_path / name
        path.write_text("".join(json.dumps({"id": r.id, "status": "ok", "text": change(r.written)}) + "\n" for r in chosen))
        assert len(transcribe.finished(path)) == 6
        return str(path)

    good = write("good.jsonl", str)
    bad = write("bad.jsonl", lambda text: " ".join(text.split()[::2]))
    options = {"wer_margin": 0.5, "amounts_margin": 1, "out": None, "baseline": "b"}
    assert gate.command(SimpleNamespace(command="baseline", name="b", run=good)) == 0
    assert gate.command(SimpleNamespace(command="gate", run=good, **options)) == 0
    assert gate.command(SimpleNamespace(command="gate", run=bad, **options)) == 1
    assert RUNS not in tmp_path.parents
