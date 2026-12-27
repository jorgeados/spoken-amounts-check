# spoken-amounts-check

Tests how well speech recognition gets spoken amounts right, such as "$947.20" or "80.4 pounds".

**In short**

- The larger open model got 1 of 130 amounts wrong, the smallest one 13.
- A second speech system, used as an alarm, caught 128 of the 143 wrong amounts of 26 released systems. It also flagged 9.5% of the correct ones, and raised many flags where no amount was said.
- No technique measurably lowered the number of wrong amounts.
- **Not measured:** real phone calls, live callers, or any product in use. The recordings are read aloud, and the phone sound and the noise were made on a laptop.

## What was measured on real recordings

The recordings are 262 public ones by 85 speakers (4.95 hours) from [VoiceCodeBench](https://arxiv.org/abs/2608.28916). They hold 130 amounts. Two open models ran on a laptop, Whisper tiny.en and Whisper large-v3-turbo. Rows marked "test" use only the 84 recordings of 27 speakers that were held out from all fitting and tuning; they hold 46 amounts. The word error rate counts wrong, missing and added words against the words that were said. Lower is better.

| Question | Result | Recordings |
|---|---|---|
| How many amounts are wrong? | tiny.en 13 of 130, large-v3-turbo 1 of 130. Word error rate: 20.96% and 10.94% | all 262 |
| And in the transcripts of 26 released systems? (2 more got fewer than half of the amounts right and are left out) | 143 of 3,380 readings are wrong (4.2%) | all 262 |
| What does simulated phone sound cost? | Word error rate of large-v3-turbo 10.9% to 11.5%, of tiny.en 19.9% to 21.4%. Neither loss is proved | test |
| What do added voices in the background cost, at 10 dB? | large-v3-turbo 10.9% to 14.3%, tiny.en 19.9% to 44.2% | test |
| Does streaming work (tiny.en, simulated phone sound, one computer)? | Final text 0.83 s after the end of speech (median, simulated time), but the word error rate is 29.8% against 23.3% for whole files. One recording with an endless loop makes most of that gap | 42 of test |
| Does a second system notice wrong amounts? | tiny.en as the checker caught 128 of 143 wrong amounts of the 26 systems, and flagged 307 of 3,237 correct ones (9.5%). It also raised 1,261 flags where no amount was said | all 262 |

- **Advanced tests:** [all results, reviewed](advanced/RESULTS.md) ([page](advanced/results.html)), and the parts [phone sound, noise and streaming](advanced/phone_stream/RESULTS.md) and [catch and correct](advanced/detect_correct/RESULTS.md).
- **Small test:** [two models beside 28 released systems](small-test/RESULTS.md) ([page](small-test/results.html)).

GitHub shows the two pages as source code. Download them and open them in a browser.

**Left out:** this public version does not hold one test that was done, the fine-tuning of a speech model on a part of these recordings, because the makers' dataset card lists training and fine-tuning speech models under prohibited or out-of-scope use.

## Limits

- **Read speech.** The speakers read scripts aloud, in English, in clean sound. No real call was used.
- **Simulated conditions.** The phone sound and the noise were made on a laptop. The stream ran on that laptop too, without a network.
- **Few speakers and few amounts.** 27 held-out speakers say 46 amounts. One amount more or less is 2.2 points.
- **One run.** Each model ran once. The 95% intervals in the result files show the spread over speakers, not over runs.
- **One source.** The recordings used for fitting and tuning and the test recordings come from the same makers. Nothing was tried on other speech.
- **Nobody listened.** No person listened to the recordings or checked the labels.
- **What never ran:** phone sound together with pink noise, most noise levels for large-v3-turbo, and streaming with large-v3-turbo. Phone sound together with babble ran on 33 of the 84 recordings. The full list is in [What is missing](advanced/phone_stream/RESULTS.md#what-is-missing).
- **The older program has never done its own run.** `speechunits/`, described below, works on transcripts only. Its frozen run on the released files, with its own checks and page, never happened. The small test borrowed its reader and scorer for the counts above. Their split into silent and visible errors is less sure than the count of wrong amounts, as [the small test explains](small-test/RESULTS.md#what-came-out).

The rest of this page describes that older program. Every number that its demo shows comes from invented data, and the demo says so.

## The question

A caller says "fifteen bar" and the speech system writes "50 bar". Nothing looks broken, so no program notices. We call this a silent error. If the system writes "15 meters" or only "15", a simple program can notice it. We call that a visible error.

VoiceCodeBench and Voice Arena already count wrong amounts. We found no public count, in human speech, of how many wrong spoken amounts still look right, or of how many a second speech system catches. The program in `speechunits/` is built to make that count on the transcripts that VoiceCodeBench released.

## Try it

Python 3.12 or newer. No packages, no key, no download.

```bash
python -m speechunits demo --open                      # all of step 1 on invented data, and a page that says so
python -m speechunits compare "fifteen bar" "50 bar"   # silent, 3.3 times too much
```

The page of the demo is also in [docs/demo-invented-data.html](docs/demo-invented-data.html).

## How it works

1. **Read.** The reader finds money, percentages and numbers with a unit. It knows that "one hundred fifty psi", "150 P.S.I." and "150 pounds per square inch" are equal, and that "1.50" and "150" are not. It never guesses a missing unit.
2. **Compare.** Both quantities are converted to one unit, and the program compares what they measure and how big they are. An engineer calls this dimensional analysis. Every reading gets one label: kept, silent error or visible error. A silent error also gets its size, for example "1,000 times too much".
3. **Check.** Two cheap checks decide whether to ask the caller again. One compares the transcript with the transcript of a system from another company. The other asks about amounts that are easily misheard. A check never sees the true text.
4. **Count.** For each check: the errors it catches, the needless questions it asks, and what asking at random would give. Intervals resample whole speakers, because all systems hear the same recordings.

All rules are written down in [SCORING.md](SCORING.md).

## Why you can trust the scorer

- 150 invented transcript pairs with known labels were written before the reader. The scorer must get at least 148 right, and it must not call a single silent error "kept". [What changed later](planted/README.md) is listed.
- Eight broken copies of the program run on the same pairs. One ignores the decimal point, one ignores the unit, one hears "fifteen" as "fifty". The pairs must reject all eight.
- More than 14,000 numbers and quantities are written in many spellings by separate code, and read back.
- An invented data set with more than 1,000 planted labels goes through the whole program. Every label must come back.
- A small case is counted by hand, down to the last needless question.

## Run it on the released transcripts

```bash
python -m speechunits step1 --freeze half_percent
```

The command shows what it would download (20.9 MB of text files, MIT licence, no audio) and waits for a typed yes. It checks every file against a checksum. Then it freezes the rules with their hashes, labels all readings, and stops until every disagreement with the benchmark's own decisions has a written reason. Run `python -m speechunits step1` again to go on: only then does it compute the checks and build the page. If a frozen file changes, it stops.

The freeze is a one-way step, so `--freeze` must name the size rule that is set in `experiment.toml`. Decide about it before the run.

There is a stop rule, fixed before the run: if fewer than 12 different quantities have a silent error, the project ends there.

`python -m speechunits files` does the download and checks that the files can be read. It scores nothing.

## Settings

[experiment.toml](experiment.toml) holds two open decisions. `size_rule` says when a wrong size is an error: over 0.5%, or at every wrong digit. The results always show both. `company_names` says whether the page names the companies.

## Tests

```bash
pip install pytest
python -m pytest -q
```

This runs the tests of `speechunits/`. The other parts have their own tests, and their README files give the commands: [small-test](small-test/README.md), [phone_stream](advanced/phone_stream/README.md) and [detect_correct](advanced/detect_correct/README.md). Those need more packages, and some need the VoiceCodeBench texts or the files of the Whisper model.

## Limits of the transcript program

- Healthcare recordings are refused, and no dose is ever scored. That leaves 130 of the 186 quantities: 69 money amounts, 50 percentages and 11 measurements.
- English only.
- It analyzes transcripts that other people made. It is no speech product and no test of live calls.

## Close work

- [Voice Arena](https://voicearena.com/entity-bench/leaderboard) is the closest. It shows how often its ten best systems agree on spoken amounts. It tests no check.
- [Medical dictation studies](https://kclpure.kcl.ac.uk/ws/files/352269625/Final_manuscript.pdf) have used an error class since 2001 for errors that change the meaning in a way that is not obvious.
- [claimcall](https://github.com/salimkt/claimcall) counts "silent errors" in simulated calls. [spoken-entities-it](https://github.com/LucaDeAng/spoken-entities-it) counts "silent wrong" values in synthetic speech.

Personal project, not peer-reviewed. Built with coding agents.

The repository is called spoken-amounts-check. The Python project and the data folders on the computer keep the older name speech-units-check.

## License

MIT for the code. No audio, no model and no complete transcript file of VoiceCodeBench is stored here. The result files quote short parts of its texts. The notice stands in [NOTICE.md](NOTICE.md). The recordings must not be used for voice cloning. The benchmark's dataset card lists training and fine-tuning speech models as a prohibited or out-of-scope use; the notice says how this repository stands to that.
