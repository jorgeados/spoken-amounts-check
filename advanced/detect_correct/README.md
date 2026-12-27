# Catch and correct recognition errors

This part asks two questions about the recordings of the small speech test. Can a program see which words, values and
spoken amounts a speech model got wrong? And can it repair them? The answers are in `RESULTS.md`.

It imports `speechaudio` (loader and scoring of the small test) and `speechunits` (reader for amounts) without a change.

## Techniques

| Technique | File | In one line |
|---|---|---|
| Word confidence | `decode.py`, `confidence.py` | Word probabilities of tiny.en and token scores of large-v3-turbo; area under the ROC curve, calibration error, Platt scaling, risk against coverage |
| Second system as a check | `truth.py` (`disagreements`) | An amount is flagged when the other system does not confirm it. The flag never uses the true text |
| Word vote | `rover.py` | The idea of ROVER: one network of word places from several transcripts, then the majority word |
| Contextual biasing | `bias.py` | A prompt with vocabulary and example sentences from the train speakers only, chosen on the dev speakers |
| Generative error correction | `correct.py` | The local model qwen2.5:7b reads the 5 best hypotheses of a window and repairs the text; a guard refuses numbers that no hypothesis has |
| Experiment log | `experiments.py` | Each experiment is one run in MLflow |

## Run it

```bash
cd advanced/detect_correct
./run.sh tiny-words tiny-beams prompts tiny-bias            # tiny.en, on the CPU
./run.sh turbo-words turbo-beams turbo-bias-dev turbo-bias-test   # large-v3-turbo, on the Apple GPU
./run.sh correct-tiny correct-turbo                         # needs Ollama with qwen2.5:7b on this computer
PY=~/.venvs/speech-units-check/bin/python
$PY -m detectcorrect report                                 # results.json, charts, MLflow
$PY -m detectcorrect.format_check                           # does the language model repair hearing or spelling
$PY -m detectcorrect.tables --write                         # RESULTS.md from RESULTS.template.md and results.json
$PY -m pytest -q -p no:cacheprovider tests
```

Each decoding step writes one JSON line for each finished recording and goes on where it stopped. Nothing is downloaded.
The program writes logs, transcripts, `results.json` and the charts to `~/.local/share/speech-units-check/runs/advanced/detect_correct/`.
The MLflow experiment is `speech-detect-correct` in `~/.local/share/speech-units-check/mlruns`. None of this is part of the repository.

## How things are counted

- Speakers are split by a hash: 52 train, 6 dev, 27 test speakers (161, 17 and 84 recordings).
- A **word** is wrong when it matches neither the written nor the spoken form of the true text at its place.
- An **amount** (money, percentage, number with a unit) is labelled by the scorer of the small test.
- An **entity value** is every value that the benchmark marks: names, codes, dates, addresses, phone numbers, amounts. It is
  right when its letters and digits stand at its place, in the written or the spoken form. This rule is our own, so
  the counts cannot be compared with the numbers that the benchmark publishes.
- The confidence of an amount or value is the lowest word probability at its place. The true text shows the place.
- For the beam search and the prompts a recording is cut at quiet places into windows of 18 to 29 seconds. The small test
  let the model walk through the whole recording instead, so its word error rate is a little different.
