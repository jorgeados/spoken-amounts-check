# Small speech test

Runs two open speech models on 262 public recordings on a laptop, and scores them beside 28 released speech systems:
word error rate, and how many spoken amounts are wrong.

The result is in `RESULTS.md` and `results.html`. The rules are in `rules/RULES-v1.md`.

This folder stands beside the larger step 1 program (`speechunits`, one folder up). It uses that program's reader and scorer
without a change, and it does not start or freeze that program's own run.

## Run it

```bash
cd small-test
PY=~/.venvs/speech-units-check/bin/python
$PY -m speechaudio run       # both models, only what is missing. Use --only NAME for one model
$PY -m speechaudio score     # stops when a frozen file changed
$PY -m speechaudio report    # RESULTS.md and results.html
$PY -m pytest -q -p no:cacheprovider tests
```

Python packages: `faster-whisper`, `av<17` (faster-whisper 1.2.1 fails with av 19), `transformers`, `torch`, `jiwer`,
`soundfile`, `accelerate`, `pytest`. Nothing is downloaded by the program: both models are opened from local files.

## Files

| Where | What |
|---|---|
| `speechaudio/data.py` | Loads the recordings, refuses healthcare rows |
| `speechaudio/transcribe.py` | Runs the models, one log line for each call |
| `speechaudio/wer.py`, `amounts.py`, `score.py` | The scoring |
| `speechaudio/freeze.py` | Hashes of the rules, the scoring code and the data |
| `speechaudio/report.py` | Builds the report from the saved numbers |
| `~/.local/share/speech-units-check/runs/small-test/` | Written by the program, not part of this repository: `ours_*.jsonl` (transcripts and seconds), `results.json`, `labels.jsonl`, `word_errors.jsonl`, `disagreements.json`, `freeze.json`, `results-first-score.json` (before the repair) |

The recordings and transcripts come from VoiceCodeBench by BeSimple AI (https://arxiv.org/abs/2608.28916). Its audio must
not be used for voice cloning. No audio is stored here.
