# Speech recognition under phone conditions

Tests two open speech models under simulated phone conditions: the narrow sound of a phone line (made with ffmpeg),
added noise, and a stream on one computer. No real call was used. A regression gate stops a new run that is worse
than the stored baseline.

The numbers are in `RESULTS.md`. Loading and scoring come from `../../small-test` (package `speechaudio`) without a change.

## Run it

```bash
cd advanced/phone_stream
PY=~/.venvs/speech-units-check/bin/python
./run_batches.sh tiny            # whole files, all sound conditions, tiny.en. A stopped run goes on where it was
./run_batches.sh turbo           # the same for large-v3-turbo, test speakers
./run_dev.sh                     # streaming settings, dev speakers only
./run_test.sh                    # streaming, test speakers
$PY -m phonestream score         # results.json, the picture and RESULTS.md (words from report.md.txt)
$PY -m phonestream.checks        # the three extra numbers (partial_*.json)
./run_gates.sh                   # the regression gate on real runs
$PY -m phonestream log           # everything to MLflow (experiment "phone_stream")
$PY -m pytest -q -p no:cacheprovider tests
```

Packages added to the shared environment: `websockets` 17.4 and `mlflow` 3.19.0. `ffmpeg` has to be installed. Nothing is
downloaded: both models are opened from local files.

## Files

| Where | What |
|---|---|
| `phonestream/audio.py` | Phone copies (ffmpeg, 300 to 3,400 Hz, 8 kHz, G.711 mu-law), pink noise, babble, mixing at a fixed ratio |
| `phonestream/batch.py` | Whole-file runs, one log line for each recording |
| `phonestream/agreement.py` | Local agreement: a word is settled when two decodes in a row agree |
| `phonestream/session.py` | One call: voice activity detection, end of the utterance, repeated decoding |
| `phonestream/server.py`, `client.py` | The WebSocket server and client, 20 ms frames |
| `phonestream/metrics.py`, `score.py`, `chart.py` | Delays, changed words, word error rate, paired differences, the picture |
| `phonestream/gate.py`, `baselines/` | The regression gate and the stored baselines (counts only, no text) |
| `phonestream/track.py` | Logs everything to MLflow |
| `~/.local/share/speech-units-check/runs/advanced/phone_stream/` | Written by the program, not part of this repository: phone copies, transcripts, stream events, `results.json`, gate decisions |

## How the time of a stream is counted

The server knows two paces. With `real`, the client sends each 20 ms frame at its true moment and the server reads the clock.
With `virtual`, the client sends as fast as it can and the server keeps the time: frame k arrives at k x 20 ms, every piece
of work moves the clock by its measured seconds, and work that starts at a moment hears only the frames that have arrived
by then. A slow decode therefore delays the text in both. `RESULTS.md` compares the two on the same recordings.

## The regression gate

```bash
$PY -m phonestream baseline --name tiny_clean --run RUN.jsonl
$PY -m phonestream gate --baseline tiny_clean --run NEW.jsonl --wer-margin 0.5 --amounts-margin 1 [--split test]
```

Exit code 0: passed. Exit code 1: the word error rate is more than 0.5 points worse, or there are more than 1 additional
wrong amounts, or a recording has no transcript. It compares the same recordings in pairs and prints the 95% interval.

The recordings come from VoiceCodeBench by BeSimple AI. They must not be used for voice cloning, and their licence
must go with every copy. No audio is stored in this folder.

One test compares the two paces by the clock. It can fail when the computer is very busy; run it again then.
