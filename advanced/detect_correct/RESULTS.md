# Catch and correct recognition errors: results

Personal project, not peer-reviewed. Built with coding agents. Recordings: VoiceCodeBench by BeSimple AI, 262 recordings by 85 speakers
(healthcare rows refused). Headline numbers are on the 84 recordings of the 27 test speakers. They hold 46 amounts and 430
entity values. The brackets are 95% intervals from 1,000 draws that resample the speakers (seed 20261225).

Decoded and scored on 2026-12-25. The two Whisper models are the model files of the small test, and its report gives their versions.
Each section below names the prompts, the word lists and the correction step that it used.

## What came out

1. **A second system is a useful alarm for wrong amounts, even a weak one.** Over 26 released systems and all 262 recordings, our tiny.en run
   as the checker flagged 128 of 143 wrong amounts (89.5%, 75.3% to 98.5%) and 307 of 3,237 correct ones (9.5%, 4.4% to 15.4%).
   It also raised 1,261 flags at places where the true text has no amount.
2. **Low confidence does point at wrong words**, with an area under the ROC curve of 0.849 (tiny.en) and 0.816
   (large-v3-turbo). The raw probability of an entity value is too low (it is the lowest of
   its words), and Platt scaling fitted on the train speakers cut the
   calibration error from 0.193 to 0.044 and from 0.204 to 0.035.
3. **Confidence and the second system together are better than confidence alone** for entity values: 0.920 against 0.794 for
   tiny.en, and 0.870 against 0.837 for large-v3-turbo. Both gains have intervals above zero.
4. **The vocabulary prompt helped large-v3-turbo with entity values** (77 wrong became 66 of 430), and did not measurably change
   its word error rate. For tiny.en the prompt chosen on the dev speakers gave no measurable gain.
5. **The local language model mostly repaired the spelling, not the hearing.** The word error rate fell by 2.94 and 2.16 points,
   but when either form of the true text counts, the fall is 0.88 and 0.40 points and both intervals include zero.
   It changed no correct amount into a wrong one (0 of 41 and 0 of 44), and it repaired one of the 7 wrong ones.
6. **The word vote gave no measurable gain** over the best single system, and it broke 21 entity values in the team of open models.

## 1. Confidence

The confidence of an amount or an entity value is the lowest word probability at its place. An area of 0.5 is chance and 1.0 is
perfect. The calibration error (ECE, 10 bins) is the average gap between the probability and the share that is right.

| Model | What | Recordings | Wrong | Area under the ROC curve | Calibration error (ECE) | ECE after Platt scaling |
| --- | --- | --- | --- | --- | --- | --- |
| tiny.en | words | test | 1080 of 10524 | 0.849 (0.818 to 0.872) | 0.045 (0.039 to 0.056) | 0.010 (0.007 to 0.026) |
| tiny.en | entity values | test | 146 of 430 | 0.794 (0.747 to 0.841) | 0.193 (0.146 to 0.233) | 0.044 (0.039 to 0.089) |
| tiny.en | amounts | test | 6 of 46 | 0.883 (0.734 to 0.986) | 0.182 (0.135 to 0.267) | not done |
| tiny.en | amounts | all | 15 of 130 | 0.791 (0.662 to 0.897) | 0.175 (0.127 to 0.225) | not done |
| large-v3-turbo | words | test | 417 of 9956 | 0.816 (0.780 to 0.850) | 0.037 (0.032 to 0.042) | 0.007 (0.005 to 0.012) |
| large-v3-turbo | entity values | test | 77 of 430 | 0.837 (0.771 to 0.895) | 0.204 (0.172 to 0.241) | 0.035 (0.030 to 0.078) |
| large-v3-turbo | amounts | test | 2 of 46 | 0.966 (no interval) | 0.212 (0.154 to 0.290) | not done |
| large-v3-turbo | amounts | all | 6 of 130 | 0.879 (0.714 to 0.977) | 0.229 (0.191 to 0.277) | not done |

"All" means the 262 recordings; nothing was tuned for these rows. The area for large-v3-turbo amounts on test rests on 2 wrong
amounts, so do not use it.

**Risk against coverage.** The table counts the errors that stay when the lowest-confidence share goes to a person. It assumes
that the person corrects every one.

| Model | What | Items | 0% to a person | 5% to a person | 10% to a person | 15% to a person | 20% to a person | 30% to a person | 40% to a person | 50% to a person |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| tiny.en | amounts, all | 130 | 15 | 12 | 11 | 9 | 8 | 5 | 3 | 2 |
| tiny.en | amounts, test | 46 | 6 | 4 | 3 | 3 | 2 | 1 | 0 | 0 |
| tiny.en | entity values, test | 430 | 146 | 127 | 109 | 94 | 85 | 66 | 46 | 33 |
| large-v3-turbo | amounts, all | 130 | 6 | 4 | 3 | 2 | 1 | 1 | 1 | 0 |
| large-v3-turbo | amounts, test | 46 | 2 | 1 | 0 | 0 | 0 | 0 | 0 | 0 |
| large-v3-turbo | entity values, test | 430 | 77 | 59 | 45 | 39 | 32 | 21 | 14 | 10 |

With 20% of the amounts (26 of 130) sent to a person, 8 of 15 wrong amounts stay for tiny.en, and 1 of 6 for large-v3-turbo.
These probabilities come from a separate decoding run, so the counts differ from the small test (13 and 1 wrong amounts).

## 2. A second system as a check

An amount is flagged when the second system does not give the same amount at the same place (0.5% difference is allowed), or when
only the second system has one. The flags come from the two transcripts alone. The true text is used only to count them. These
rows use the transcripts of the small test.

| Pair | Recordings | Wrong amounts | Caught | Silent errors caught | Correct amounts | Correct ones flagged | Flags where no amount is |
| --- | --- | --- | --- | --- | --- | --- | --- |
| tiny checked by turbo | test | 5 | 5 | 4 of 4 | 41 | 0 | 18 |
| turbo checked by tiny | test | 0 | 0 | 0 of 0 | 46 | 5 | 18 |
| tiny checked by turbo | all | 13 | 13 | 11 of 11 | 117 | 0 | 45 |
| turbo checked by tiny | all | 1 | 1 | 0 of 0 | 129 | 12 | 45 |

The same check on 26 released systems (the two systems with fewer than half of the amounts right are left out, as in the
small test):

| Checked by | Systems | Wrong amounts | Caught | Share caught | Correct amounts | Flagged | Share flagged | Flags where no amount is |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| test, checked by tiny | 26 | 37 | 34 | 91.9% (82.0% to 100.0%) | 1159 | 119 | 10.3% (1.7% to 21.9%) | 542 |
| test, checked by turbo | 26 | 37 | 37 | 100.0% (75.8% to 100.0%) | 1159 | 0 | 0.0% (0.0% to 16.8%) | 87 |
| all, checked by tiny | 26 | 143 | 128 | 89.5% (75.3% to 98.5%) | 3237 | 307 | 9.5% (4.4% to 15.4%) | 1261 |
| all, checked by turbo | 26 | 143 | 143 | 100.0% (91.6% to 100.0%) | 3237 | 15 | 0.5% (0.0% to 1.7%) | 453 |

Read the rows "checked by turbo" with care. large-v3-turbo has only 1 wrong amount in 130, so as a checker it is nearly the true
text, and 100% follows from that. The tiny.en rows are the real test of the idea. All 15 wrong amounts that tiny.en did not flag sit
where tiny.en is wrong too: 12 silent errors (10 of them on one recording, legal_insurance_government_027, where the speaker repeats
parts of the amount) and 3 visible ones.

**Entity values, confidence and disagreement in one logistic model** (fitted on 783 values of the train speakers):

| Model | Values | Wrong | Confidence alone | Disagreement alone | Both | Gain of both over confidence |
| --- | --- | --- | --- | --- | --- | --- |
| tiny.en | 430 | 146 | 0.794 (0.747 to 0.841) | 0.872 (0.834 to 0.903) | 0.920 (0.890 to 0.946) | 0.126 (0.089 to 0.166) |
| large-v3-turbo | 430 | 77 | 0.837 (0.771 to 0.895) | 0.746 (0.683 to 0.794) | 0.870 (0.804 to 0.920) | 0.032 (0.003 to 0.063) |

Wrong values that stay on test when the least certain share goes to a person:

| Model | Order by | 0% to a person | 5% to a person | 10% to a person | 15% to a person | 20% to a person | 30% to a person | 40% to a person | 50% to a person |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| tiny.en | confidence | 146 | 127 | 109 | 94 | 85 | 66 | 46 | 33 |
| tiny.en | both | 146 | 126 | 106 | 89 | 75 | 46 | 21 | 6 |
| large-v3-turbo | confidence | 77 | 59 | 45 | 39 | 32 | 21 | 14 | 10 |
| large-v3-turbo | both | 77 | 59 | 43 | 34 | 25 | 18 | 13 | 9 |

### Word vote (the ROVER idea)

The systems of each team were ranked by their word error rate on the train speakers.

| Team (chosen on train) | Systems | Best member: word error rate | Vote: word error rate | Change in points | Entity values wrong: member, vote | Amounts wrong: member, vote |
| --- | --- | --- | --- | --- | --- | --- |
| best 3 on train | 3 | 4.37% (3.60% to 5.30%) | 4.22% (3.48% to 5.14%) | -0.15 (-0.35 to +0.01) | 55, 55 of 430 | 1, 1 of 46 |
| best 5 on train | 5 | 4.37% (3.60% to 5.30%) | 4.41% (3.70% to 5.22%) | +0.04 (-0.37 to +0.41) | 55, 58 of 430 | 1, 1 of 46 |
| best 7 on train | 7 | 4.37% (3.60% to 5.30%) | 4.17% (3.46% to 5.07%) | -0.20 (-0.64 to +0.16) | 55, 50 of 430 | 1, 0 of 46 |
| open models | 4 | 9.70% (8.22% to 11.44%) | 10.07% (8.49% to 11.90%) | +0.37 (-0.21 to +1.00) | 47, 68 of 430 | 1, 1 of 46 |

This is a plain majority vote over words as written. It uses no confidence scores and it is not the NIST program. Systems write
numbers and codes in different ways, so the vote can mix two spellings of one value. The team of open models is large-v3,
large-v3-turbo, Parakeet TDT 0.6B v3 and tiny.en.

## 3. Contextual biasing

The prompt (at most 200 tokens) stood in front of every window. "terms" is a list of words that our models missed most on the train
speakers, "examples" is a few whole train sentences that show how values are written, "both" is half of each. No
sentence of a test recording also stands in a train recording. Greedy decoding, on windows of 18 to 29 seconds.

| Model | Prompt | Dev word error rate | Test word error rate | Change in points | Entity values wrong | Change in points, repaired and broken | Amounts wrong |
| --- | --- | --- | --- | --- | --- | --- | --- |
| tiny.en | none | 22.90% | 22.24% (17.85% to 27.35%) |  | 146 of 430 |  | 5 of 46 |
| tiny.en | terms | 23.40% | 22.06% (18.33% to 27.18%) | -0.18 (-3.07 to +2.65) | 128 of 430 | -4.2 (-8.0 to -0.7); 29 repaired, 11 broken | 6 of 46 |
| tiny.en | examples (chosen on dev) | 19.56% | 20.04% (15.55% to 25.19%) | -2.20 (-5.34 to +0.97) | 150 of 430 | +0.9 (-2.6 to +4.9); 29 repaired, 33 broken | 7 of 46 |
| tiny.en | both | 23.50% | 20.35% (16.82% to 24.87%) | -1.90 (-4.84 to +0.68) | 149 of 430 | +0.7 (-3.3 to +4.9); 23 repaired, 26 broken | 5 of 46 |
| large-v3-turbo | none | 14.42% | 15.89% (11.32% to 21.76%) |  | 77 of 430 |  | 2 of 46 |
| large-v3-turbo | terms (chosen on dev) | 14.37% | 15.53% (12.14% to 19.15%) | -0.35 (-3.66 to +3.12) | 66 of 430 | -2.6 (-4.7 to -0.4); 16 repaired, 5 broken | 2 of 46 |
| large-v3-turbo | examples | 21.71% | not run | not run | not run | not run | not run |
| large-v3-turbo | both | 16.92% | not run | not run | not run | not run | not run |

- The dev set is small (17 recordings, 6 speakers). For large-v3-turbo "terms" won there by 0.05 points only.
- "terms" also helped tiny.en with entity values (146 to 128 wrong). It was not the prompt chosen on dev, so that is an observation and
  not a result.
- No prompt lowered the number of wrong amounts. For tiny.en the chosen prompt went from 5 to 7 wrong.

## 4. Correction by a language model (generative error correction)

All numbers of the language model: **local model qwen2.5:7b**, in Ollama on the same laptop, temperature 0. It read the 5 best beam-search
hypotheses of each window (266 windows in 84 recordings) under a prompt that forbids inventing numbers. The full guard then refuses an
answer with a number that no hypothesis has, or with a length that differs by more than 15%.

| Speech model | Text | Word error rate | Change in points | Entity values wrong | Values repaired, broken | Amounts wrong | Amounts repaired, broken |
| --- | --- | --- | --- | --- | --- | --- | --- |
| tiny.en | top hypothesis | 21.70% (17.35% to 26.27%) |  | 129 of 430 |  | 5 of 46 |  |
| tiny.en | best possible of the 5 (needs the true text) | 18.32% (14.46% to 22.70%) | -3.38 (-4.41 to -2.40) | 118 of 430 | 18, 7 | 4 of 46 | 1, 0 |
| tiny.en | language model | 18.76% (14.77% to 23.31%) | -2.94 (-4.03 to -1.95) | 120 of 430 | 14, 5 | 4 of 46 | 1, 0 |
| tiny.en | language model with the full guard | 21.27% (16.91% to 25.91%) | -0.43 (-0.82 to -0.06) | 124 of 430 | 9, 4 | 5 of 46 | 0, 0 |
| tiny.en | language model with the number rule only | 19.14% (15.25% to 23.72%) | -2.56 (-3.61 to -1.58) | 120 of 430 | 14, 5 | 4 of 46 | 1, 0 |
| large-v3-turbo | top hypothesis | 12.89% (10.64% to 15.31%) |  | 73 of 430 |  | 2 of 46 |  |
| large-v3-turbo | best possible of the 5 (needs the true text) | 10.48% (8.60% to 12.62%) | -2.41 (-3.15 to -1.61) | 70 of 430 | 7, 4 | 2 of 46 | 0, 0 |
| large-v3-turbo | language model | 10.73% (8.79% to 12.87%) | -2.16 (-3.12 to -1.24) | 73 of 430 | 4, 4 | 2 of 46 | 0, 0 |
| large-v3-turbo | language model with the full guard | 12.82% (10.68% to 15.02%) | -0.07 (-0.51 to +0.39) | 72 of 430 | 3, 2 | 2 of 46 | 0, 0 |
| large-v3-turbo | language model with the number rule only | 10.87% (8.81% to 13.02%) | -2.02 (-2.99 to -1.12) | 73 of 430 | 4, 4 | 2 of 46 | 0, 0 |

- **Correct amounts changed into wrong ones: 0** in every setup, for both speech models (41 amounts were right before for tiny.en, 44 for
  large-v3-turbo).
- **The gain is mostly a matter of writing.** Against the lower of the written and the spoken form, the local model qwen2.5:7b moves
  tiny.en from 15.7% to 14.9% (change -0.88 points, -2.10 to +0.18) and large-v3-turbo from 9.1% to 8.7% (-0.40, -0.86 to +0.06). It turns
  "10 dot 4 2 dot 0 dot 0" into "10.42.0.0". The command is `python -m detectcorrect.format_check`.
- The guard refused 4 answers of tiny.en and 2 of large-v3-turbo for a new number, 25 and 25 for the length, and 1 because Ollama
  failed three times on it. The rule about the length threw away most of the gain, because a web address in letters is many words and in
  signs is one word.
- The row "number rule only" was added after the first look at the test result of tiny.en, so it is not a clean test.
- The five hypotheses differ little. For tiny.en an amount is right in at least one of them in 42 of 46 cases, against 41 in the first. For
  large-v3-turbo both numbers are 44.
- Some repaired phone numbers follow the pattern 555-01xx of invented numbers, which a language model knows. Real numbers will not
  help it in this way.
- It is slow here: 966 seconds for the 266 windows of tiny.en and 568 for large-v3-turbo, on a Mac that other programs used at
  the same time.

- Added by the review: the language model did damage values that are not amounts. A reading of the changed texts found a spelled name that
  lost a letter ("p r i y a n o l l" became "p r i y a n o l"), a web address with another host name ("harbor stock" became "harvestock"),
  an email address that lost letters, a house number with an invented "0121", and half of a web address that was dropped.
- Added by the review: only 6 of the 18 values that the vocabulary prompt repaired for large-v3-turbo (counted with the reviewer's own rule)
  hold a word of the prompt. So the gain is not shown to come from the listed words.

## Limits

- **Few wrong amounts.** Test holds 46 amounts; 5 or 6 are wrong for tiny.en and 0 to 2 for large-v3-turbo. No row can show that a technique
  lowers the number of wrong amounts. The check over 26 released systems has more errors, but they fall on the same 130 amounts.
- **Decoding in windows costs accuracy.** For the beam search, the prompts and the token scores, recordings were cut into
  windows and decoded without the usual retry at higher temperatures. On test, large-v3-turbo then has 15.89% word errors in greedy
  decoding, against 10.90% in the small test. Two recordings where the model repeats itself in a loop make up 393 of the 494 extra word
  errors. So techniques 3 and 4 are measured against their own baseline, and none of them clearly beats the settings of the small test
  (large-v3-turbo with the language model: 10.73% word errors, but 73 wrong entity values against 54).
- The rule for entity values is our own. It treats "dot" and "." as the same.
- The true text shows where an amount or a value stands when its confidence is read. A live system must find the place itself. The
  flags of the second system do not have this limit.
- Clean speech, read from a script, in English. No person listened to the recordings or checked the labels.
- Each run was done once. The Mac hibernated once during the runs, and the runs continued from their logs.

## Files

The program writes these files, and they are not part of this repository. `~/.local/share/speech-units-check/runs/advanced/detect_correct/`: `results.json` (every number of the tables), `result_*.json`,
`calibration.png`, `risk_coverage.png`, `prompts.json`, and one JSONL log for each decoding step. MLflow: experiment `speech-detect-correct`,
6 runs (confidence, agreement, vote, bias, correction, correction-format-check). The tables here are written by
`python -m detectcorrect.tables --write` from `results.json`.

## What the results support

- Built word-level confidence scoring for two Whisper models on 262 public recordings (85 speakers): area under the ROC curve for wrong words 0.849
  (tiny.en) and 0.816 (large-v3-turbo) on 27 held-out speakers.
- Calibrated the confidence of entity values with Platt scaling: expected calibration error 0.193 to 0.044 and 0.204 to 0.035 on held-out speakers.
- Built a cross-system check that flagged 128 of 143 wrong spoken amounts of 26 released speech systems (89.5%, interval 75.3% to 98.5%) while
  flagging 9.5% of the correct ones.
- Combined confidence and cross-system disagreement: area under the ROC curve 0.794 to 0.920 (tiny.en) and 0.837 to 0.870 (large-v3-turbo) for wrong
  entity values on held-out speakers.
- Tested contextual biasing with a vocabulary prompt: wrong entity values of large-v3-turbo fell from 77 to 66 of 430 on held-out speakers
  (-2.6 points, -4.7 to -0.4).
- Tested generative error correction over 5-best hypotheses with a local language model (qwen2.5:7b), and measured that it changed 0 of 85 correct
  amounts into wrong ones (41 for tiny.en, 44 for large-v3-turbo).
- Tested a ROVER-style word vote and measured no gain over the best single system.
- Logged every experiment in MLflow; 95% intervals resample speakers.

## Claims that would be too strong

- "The vocabulary prompt improves the recognizer." It was measured against decoding in windows. The plain run of the small test has fewer wrong
  entity values (54 against 66) and fewer word errors (10.90% against 15.53%).
- "The language model never damages a transcript." It broke 5 and 4 entity values, although no amount.
- "Reduced wrong amounts." No technique lowered them measurably; there are too few.
- "The language model lowered the word error rate by 2 to 3 points" without the note that most of it is the way of writing, or without the
  words "local model qwen2.5:7b".
- "The second system catches 100% of the errors." That row used a checker that is itself almost free of errors.
- "Language model correction is safe for amounts." 0 of 85 is a small number: the 85 are the same 46 amounts, read by two models.
- "In production", "real calls", "real time" or "customers". This is an offline test on clean speech, read aloud.
- "Implemented ROVER" as if it were the NIST program, or "state of the art".
- "Contextual biasing improves the word error rate." The change for large-v3-turbo was -0.35 points, -3.66 to +3.12.
