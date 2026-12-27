import json

from speechaudio.data import Recording
from speechaudio.transcribe import finished, run


def recording(name):
    return Recording(name, f"{name}.wav", 2.0, "d", "light", "x", "s", "text", "text")


def test_an_interrupted_run_goes_on_and_logs_failures(tmp_path):
    log, calls = tmp_path / "log.jsonl", []

    def model(sound):
        calls.append(sound)
        if sound == "b.wav" and calls.count("b.wav") == 1:
            raise RuntimeError("no memory")
        return f" text of {sound} "

    todo = [recording(n) for n in "abc"]
    options = {"decode": lambda path: path.name, "audio": tmp_path, "say": lambda _: None}
    assert run(todo, log, model, {"model": "m", "device": "cpu"}, **options) == 1
    rows = [json.loads(line) for line in log.read_text().splitlines()]
    assert [(r["id"], r["status"]) for r in rows] == [("a", "ok"), ("b", "error"), ("c", "ok")]
    assert "no memory" in rows[1]["error"] and rows[0]["text"] == "text of a.wav"
    assert run(todo, log, model, {"model": "m", "device": "cpu"}, **options) == 0
    assert calls == ["a.wav", "b.wav", "c.wav", "b.wav"]
    assert set(finished(log)) == {"a", "b", "c"}


def test_a_line_that_a_crash_cut_off_runs_again(tmp_path):
    log = tmp_path / "log.jsonl"
    log.write_text('{"id": "a", "status": "ok", "text": "x"}\n{"id": "b", "sta')
    assert set(finished(log)) == {"a"}
    run([recording("a"), recording("b")], log, lambda s: "y", {"model": "m"}, decode=str, audio=tmp_path,
        say=lambda _: None)
    assert finished(log)["b"]["text"] == "y"
