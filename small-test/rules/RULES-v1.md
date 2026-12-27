# Rules of the small speech test, version 1

Written before any transcript was scored and before our two runs started. `freeze.json` in the run folder holds the hash and
the time of this file (stage "rules", before the runs) and of the scoring code and the data (stage "scoring", before the
first score). The program refuses to score when one of them changed.

What was known at this time: the error totals that the benchmark publishes (129 wrong of 4,092 readings in 22 systems).
Nobody had looked at which transcripts hold an error. Two recordings had been transcribed once to see that both models
run on this computer; only the number of words was looked at, and those texts were not kept.

## 1. Recordings

- The public test VoiceCodeBench has 300 recordings. The 35 recordings of the domain `healthcare_admin` are refused.
- The 3 recordings of the scenario `clinic_billing_call` are refused too, as section 4.3 of the plan asks. They sit in the
  domain `dense_mixed_stress`, so they are part of the 265 downloaded files. They are neither transcribed nor scored.
- That leaves 262 recordings by 85 speakers. Every system is scored on the same 262.

## 2. Spoken amounts

- An amount is money, a percentage, or a number with a unit. A plain number, a date, a time or a code is no amount.
- Reading, comparing and labelling follow `SCORING.md`, parts A to E, one folder up. Its reader and scorer are used
  without a change. In short: an amount is found by aligning the transcript with the true text, and both are converted to
  one unit.
- Each amount in each transcript gets one label:
  - **right**: the same size and the same unit, in any spelling ("15 PSI" for "fifteen pounds per square inch").
  - **silent error**: a valid amount of the same kind with another size ("50 bar" for "15 bar"). It still looks right.
  - **visible error**: the amount is missing, broken, without its unit, or of another kind.
- **Amount error rate** = (silent errors + visible errors) / all amounts.
- **The size rule that counts is `half_percent`**: a difference of at most 0.5% is no error. This is the rule of the plan
  and the setting in `experiment.toml`. The stricter rule `every_digit` (each digit counts) stands beside it in the table.
- "Fluent and plausible" is decided by the program alone: same kind of unit, another size. No person and no language model
  judged whether the whole sentence sounds natural. That judgement is skipped.
- A true amount that the reader cannot read is left out for every system, before any transcript is opened, and counted.

## 3. Word error rate

- Normalization, the same for every text and every system: `EnglishTextNormalizer` of the Python package `transformers`
  (`transformers.models.whisper.english_normalizer`) with the spelling table `normalizer.json` of
  `openai/whisper-large-v3-turbo`.
- Counting: `jiwer.process_words`. The rate = (substitutions + deletions + insertions) / reference words, summed over all
  recordings (not an average of the rates of the recordings).
- Reference text: `transcripts.canonical`, the written form ("212-555-0100"). The rate against `transcripts.acoustic`, the
  spoken form ("two one two ..."), stands beside it, because the choice of the reference changes the rate.
- An empty transcript counts all its words as deleted.

## 4. Intervals

- 95% intervals resample the speakers, not the recordings: 1,000 draws, seed 20261225, the 2.5% and 97.5% points.
- Groups (domain, difficulty, accent) show counts and rates without an interval. Groups with fewer than 5 speakers are
  marked, and no conclusion is drawn from them.

## 5. Our own runs

- Model 1: faster-whisper `tiny.en`, on the processor (CPU), `float32`.
- Model 2: `openai/whisper-large-v3-turbo` with `transformers`, on the Apple graphics chip (`mps`), `float16`. If that does
  not work: on the CPU, `float32`, and the reason is written down.
- The same settings for both: English, greedy decoding (beam 1), the usual retry temperatures 0.0, 0.2, 0.4, 0.6, 0.8 and
  1.0, no text carried over from the part before, no hints about the content, no voice activity filter, seed 20261225.
- Both get the same sound: the WAV file, resampled to 16 kHz mono by the same function.
- Every call is one line in a log file, also a failed call. A recording that fails is tried again on the next start. If it
  still has no transcript when the scoring runs, it counts as an empty transcript, and the report says so.
- Seconds of compute: only the transcription of one recording. Loading the model is logged apart.

## 6. Ranks and examples

- The table ranks all systems by word error rate (rule 3, written form) and by amount error rate (rule 2,
  `half_percent`). Equal amount error rates share the best rank.
- The five examples come from our two models: silent errors first, the largest factor first, then visible errors in the
  order of the recordings. Each recording is shown once. No example is picked by hand.

## 7. What this small test does not do

- It does not run the checks of the plan (a second system, the risk list, a random question), and it does not test the
  prediction file. Their files are hashed here too, so a later run can prove that they were written before these results.
