# Speech test, advanced techniques: merged and reviewed results

Personal project, not peer-reviewed. Built with coding agents. Reviewed on 2026-12-25 by an agent that did not write the tested parts.

**In short.** Two things helped: a second system as an alarm for wrong amounts, and calibrated confidence. Three
things gave no proved gain over the simpler choice: the word vote, the vocabulary prompt (it beat only its own weaker baseline), and the
language model (most of its gain is the way of writing). Streaming works, but it costs accuracy. The review computed the main numbers again
from the stored transcripts with its own code. They hold.

## The test

- Recordings: VoiceCodeBench by BeSimple AI (https://arxiv.org/abs/2608.28916). 262 recordings, 85 speakers, 4.95 hours. Healthcare rows are refused.
- The speech is read aloud from scripts. Phone sound and noise were made on a laptop. No real call was used.
- Speakers are split once for all parts: 52 train (161 recordings), 6 dev (17), 27 test (84 recordings, 1.57 hours, 46 amounts, 430 entity values).
  The train speakers served to fit the confidence curves, to build the prompts and to pick the voting teams.
- Models: Whisper tiny.en and Whisper large-v3-turbo. Both ran on that laptop, a Mac, on 2026-12-25. The report of the small test gives their versions.
- Word error rate: the Whisper text normalizer, then jiwer, against the written form of the true text. Lower is better.
- An entity value is a name, code, date, address, number or amount that the benchmark marks.
- Brackets are 95% intervals that resample the speakers. Differences are paired: both sides use the same drawn speakers.

## All techniques at a glance

| Technique | Main number on the test speakers | Did it help? |
| --- | --- | --- |
| Phone sound (measured, not a remedy) | large-v3-turbo 10.9% to 11.5% word error rate, +0.6 points (-0.0 to +1.1) | Loss is small and not proved |
| Noise (measured, not a remedy) | Babble at 10 dB: tiny.en 44.2%, large-v3-turbo 14.3% | The larger model holds up much better |
| Streaming with local agreement | Final text 0.83 s after the end of speech; +6.6 points word error rate (+1.0 to +18.9) | Gives early text, costs accuracy |
| Regression gate | Passed a repeat run, stopped 4 runs with phone sound or babble | Yes, it works as a check |
| Word confidence | Area under the ROC curve 0.849 (tiny.en), 0.816 (large-v3-turbo) | Yes |
| Platt scaling | Calibration error 0.193 to 0.044, and 0.204 to 0.035 | Yes |
| Second system as a check | Caught 128 of 143 wrong amounts of 26 systems, flagged 9.5% of the correct ones | Yes |
| Confidence and second system together | 0.794 to 0.920 (tiny.en), 0.837 to 0.870 (large-v3-turbo) | Yes |
| Word vote (ROVER idea) | 4.37% to 4.17%, -0.20 points (-0.64 to +0.16) | No measurable gain |
| Vocabulary prompt | Wrong entity values 77 to 66 of 430; word error rate no change | Only against its own weaker baseline |
| Local language model as corrector | 12.89% to 10.73%; with either form of the text allowed -0.40 points (-0.86 to +0.06) | Mostly repairs writing |

## 1. Phone sound

**What was done.** ffmpeg made a phone copy of each test recording: band filter from 300 to 3,400 Hz, 8 kHz, G.711 mu-law. Both models read it.

| Model | Clean | Phone | Difference in points | Wrong amounts, of 46 |
| --- | --- | --- | --- | --- |
| tiny.en | 19.9% | 21.4% | +1.5 (-0.2 to +3.1) | 5 and 4 |
| large-v3-turbo | 10.9% | 11.5% | +0.6 (-0.0 to +1.1) | 0 and 0 |

**Did it matter?** The loss is small. Both intervals touch zero, so it is not proved. For large-v3-turbo the lower end moves between -0.02 and
+0.02 with the random seed, so do not say "no loss" either.

**Check by the review.** All 134 stored phone files are 8 kHz mu-law with one channel. The band filter is gentle: it takes away 5 dB at 200 to
300 Hz and 12 dB at 100 to 200 Hz. A real line can cut more.

## 2. Noise

**What was done.** Two noises were made with fixed seeds: 6 other voices (babble), and pink noise. They were added at several levels. A
lower dB number means more noise.

| Sound | tiny.en | Points against clean | large-v3-turbo | Points against clean |
| --- | --- | --- | --- | --- |
| Clean | 19.9% |  | 10.9% |  |
| Babble 20 dB | 24.2% | +4.2 (+2.3 to +6.8) | not run |  |
| Babble 10 dB | 44.2% | +24.3 (+18.4 to +30.9) | 14.3% | +3.4 (+1.7 to +5.5) |
| Babble 5 dB | 72.5% | +52.6 (+45.3 to +60.0) | not run |  |
| Babble 0 dB | 96.5% | +76.6 (+71.9 to +80.4) | 75.9% | +65.0 (+50.6 to +80.7) |
| Pink noise 20 dB | 23.0% | +3.0 (+1.6 to +4.8) | not run |  |
| Pink noise 10 dB | 33.8% | +13.9 (+9.6 to +19.1) | not run |  |
| Pink noise 5 dB | 50.8% | +30.8 (+24.5 to +37.5) | not run |  |

**What it shows.** Other voices hurt much more than the phone line. Phone sound and babble together were run on 33 recordings only (tiny.en):
66.2%, against 50.7% with babble alone (+15.5 points, +12.1 to +19.3). These are the first 33 of the file, not a random choice.

**Check by the review.** The noisy sound is not stored, so it was made again for 3 recordings and 4 settings. Compared with the parts that hold
speech, the measured level was within 0.5 dB of the claimed one. Over the whole file with its pauses it is about 1.5 dB lower.

## 3. Streaming over a WebSocket

**What was done.** A local WebSocket server takes 20 ms frames of mu-law sound. Silero voice activity detection finds speech. tiny.en decodes
the open sentence again after each second. A word is settled when two decodes in a row agree (local agreement). It ran on 42 test
recordings of 22 speakers with phone sound.

| Measure | Median | 95th percentile |
| --- | --- | --- |
| First word after speech begins | 1.11 s (1.11 to 1.11) | 1.16 s (1.15 to 1.24) |
| First settled word | 2.14 s (2.13 to 2.15) | 3.17 s (2.56 to 3.52) |
| Final text after the end of speech | 0.83 s (0.82 to 0.83) | 0.85 s (0.85 to 0.85) |

- 0.8 s of the final delay is the silence that the server waits for on purpose.
- Real-time factor: 0.154 (0.142 to 0.167). One second of sound needs 0.154 s of work.
- Settled words that changed later: 0 of 5,232. The method guarantees this.
- Word error rate: 29.8%, against 23.3% for whole files, +6.6 points (+1.0 to +18.9). One recording with an endless loop makes most of it.
  Without that recording: +2.2 points (+0.4 to +4.5). This second number was computed after the loop was seen.

**Did it help?** It gives text early, and it costs accuracy. The delays are in simulated time: the server counts the arrival of each frame and
its own work. In a true real-time run of 6 recordings the median final text came after 0.84 s, but the 95th percentile was 3.89 s, because
other programs used the Mac.

**Check by the review.** In all 3,008 events, no text left before its sound had arrived. For 3 recordings the sound after 25 s was replaced by
noise: everything given out before 25 s stayed the same. So no future sound is used.

## 4. Regression gate

**What was done.** A command compares a new run with a stored baseline. It ends with exit code 1 when the word error rate is more than 0.5
points worse, or when more than 1 additional amount is wrong.

**Result.** It passed a repeat of the same model (+0.33 points). It stopped 4 runs: phone sound and babble at 10 dB, for both models. The review
ran three of the five decisions again and got the same exit codes.

**Did it help?** It works. It decides by the measured difference and not by the interval, so it also stops losses that are not proved.

## 5. Confidence and calibration

**What was done.** Each word got a probability from the model. The confidence of a value is its least certain word. Platt scaling, fitted on
the train speakers, turned the raw probability into an honest one.

| Model | Finds wrong words (area under the ROC curve) | Calibration error of entity values, before | After Platt scaling |
| --- | --- | --- | --- |
| tiny.en | 0.849 (0.818 to 0.872) | 0.193 (0.146 to 0.233) | 0.044 (0.039 to 0.089) |
| large-v3-turbo | 0.816 (0.780 to 0.850) | 0.204 (0.172 to 0.241) | 0.035 (0.030 to 0.078) |

For amounts, on all 262 recordings: when the least certain 20% (26 of 130) go to a person, 8 of 15 wrong amounts stay for tiny.en, and 1 of 6
for large-v3-turbo. These probabilities come from a separate decoding run, so the counts differ from the small test
(13 and 1 wrong amounts).

**Check by the review.** The areas for words came out equal. With the reviewer's own rule for entity values, the calibration error goes from 0.155
to 0.052 (tiny.en) and from 0.190 to 0.030 (large-v3-turbo). So the size depends on the rule, and the direction does not.

**Did it help?** Yes. The true text shows where a value stands, so a live system would still have to find the place itself.

## 6. A second system as a check on amounts

**What was done.** An amount is flagged when a second system does not give the same amount at the same place. tiny.en checked the 26 released
systems that get at least half of the amounts right, on all 262 recordings.

**Result.** It caught 128 of 143 wrong amounts (89.5%, 75.3% to 98.5%). It flagged 307 of 3,237 correct ones (9.5%, 4.4% to 15.4%). It also
raised 1,261 flags where the true text has no amount.

**Did it help?** Yes, even with a weak checker. With large-v3-turbo as the checker the count is 143 of 143, but that model has only 1 wrong
amount itself, so this says little about the method.

## 7. Confidence and the second system together

**What was done.** One logistic model, fitted on 783 entity values of the train speakers, uses both signals.

| Model | Confidence alone | Both | Gain |
| --- | --- | --- | --- |
| tiny.en | 0.794 (0.747 to 0.841) | 0.920 (0.890 to 0.946) | +0.126 (0.089 to 0.166) |
| large-v3-turbo | 0.837 (0.771 to 0.895) | 0.870 (0.804 to 0.920) | +0.032 (0.003 to 0.063) |

**Did it help?** Yes. The gain for large-v3-turbo is small. With the reviewer's own rule for entity values the areas are 0.917 and 0.872, and both
gains stay above zero.

## 8. Word vote (the ROVER idea)

**What was done.** Several systems vote on each word. The teams were chosen on the train speakers.

**Result.** The best 7 systems together: 4.17% against 4.37% for the best single one, -0.20 points (-0.64 to +0.16).

**Did it help?** No measurable gain. It is own code with a plain majority vote, not the NIST program.

## 9. Contextual biasing with a prompt

**What was done.** A prompt of at most 200 tokens stood in front of each window. It was built from the texts of the train speakers and chosen on
the dev speakers.

**Result.** large-v3-turbo with a word list: wrong entity values 77 to 66 of 430, -2.6 points (-4.7 to -0.4). Word error rate -0.35 points
(-3.66 to +3.12), no measurable change. Wrong amounts stayed at 2 of 46. For tiny.en there was no measurable gain.

**Did it help?** Only against its own baseline, which decodes in windows and is weaker. The plain run of the small test has fewer wrong entity
values (54 against 66) and fewer word errors (10.90% against 15.53%). By the reviewer's own rule 18 values were repaired, and only 6 of them hold a
word of the prompt. So it is not shown that the listed words caused the gain.

## 10. Correction by a local language model

**What was done.** The local model qwen2.5:7b read the 5 best hypotheses of each window and wrote one repaired text.

| Speech model | Top hypothesis | After correction | Difference in points | Difference when either form of the text may count |
| --- | --- | --- | --- | --- |
| tiny.en | 21.70% | 18.76% | -2.94 (-4.03 to -1.95) | -0.88 (-2.10 to +0.18) |
| large-v3-turbo | 12.89% | 10.73% | -2.16 (-3.12 to -1.24) | -0.40 (-0.86 to +0.06) |

- Correct amounts turned into wrong ones: 0 of 41 and 0 of 44. The review counted this again, also with every digit required.
- Wrong amounts repaired: 1 of 7.
- Entity values: 14 repaired and 5 broken for tiny.en, 4 repaired and 4 broken for large-v3-turbo.

**Did it help?** Mostly with the way of writing: "dot" becomes ".". It also does damage. The review read more than 10 changes. Most were commas, capitals and
web addresses. But a spelled name lost a letter ("p r i y a n o l l" became "p r i y a n o l"), "harbor stock" became "harvestock", and half of a web
address was dropped.

## 11. Experiment tracking

**What was done.** MLflow holds the finished runs of both parts: 25 of `phone_stream` and 6 of `detect_correct`. Each run keeps its settings, its
numbers and its result files together.

**Did it help?** It works on one computer.

## What the review checked

| Check | Result |
| --- | --- |
| Main numbers of each part, computed again with separate code | All hold. Intervals with another seed and 2,000 draws agree within 0.3 points for differences; a few wide ones move more |
| Test speakers unseen in fitting and tuning | Yes, in both parts. Two extra counts were added after a look at the test results; the parts say so (the stream without the looping recording, and the guard with the number rule only) |
| Prompt built without the reference of the decoded recording | Yes, from train speakers only |
| Tests | 19, 442, 26 and 18 passed (small test, older program, phone_stream, detect_correct) |
| Healthcare rows, personal names, audio or model files in the project folder | None found |
| Downloads | Python packages only: mlflow, scikit-learn, matplotlib, websockets, and what they need |

**Notes.** The review added notes to the reports of both parts. No rate and no interval changed.

**Not in this repository.** The transcripts, the logs, the result files of the runs and the MLflow store are not published.

## Limits

- One public test in English, read aloud. Simulated phone sound and noise.
- 46 amounts in test. No technique can be shown to lower wrong amounts.
- With few exceptions, each setting ran once, with one seed. The intervals show the spread over speakers, not over runs.
- Only tiny.en was streamed. Some noise levels are missing (see `phone_stream/RESULTS.md`).
- No person listened to the recordings.

## What the results support

- Built a WebSocket streaming speech recognizer (20 ms G.711 frames, Silero voice activity detection, local agreement): final text 0.83 s after the end of speech (median, simulated time on a laptop), real-time factor 0.154, tested on 42 recordings.
- Built a cross-system check that caught 128 of 143 wrong spoken amounts of 26 speech systems (89.5%), while flagging 9.5% of the correct ones.
- Built and calibrated confidence scores (Platt scaling): calibration error of entity values from 0.20 to 0.04 for Whisper large-v3-turbo on held-out speakers.
- Measured two Whisper models under phone sound, babble and pink noise: babble at 10 dB raised the word error rate from 19.9% to 44.2% (tiny.en) and from 10.9% to 14.3% (large-v3-turbo).
- Tracked the scoring runs and the gate decisions in MLflow, and built a regression gate (word error rate and wrong amounts, exit codes) that compares a new run with a stored baseline.
- Tested contextual biasing, 5-best correction with a local language model (qwen2.5:7b) and a ROVER-style vote, with speaker-level 95% intervals, and reported which ones gave no real gain.
- Scored with jiwer on 262 public recordings by 85 speakers.

## Claims that would be too strong

- "Real phone calls", "PSTN" or "telephony in production". The phone sound was simulated.
- "Production", "deployed", "monitoring", "drift detection" or "automatic retraining". Nothing of this was built.
- "Real-time in all conditions" or "holds its latency under load". On a busy Mac the 95th percentile of the final text was 3.89 s.
- "Sub-second latency" without the words "final text after the end of speech". The first word takes 1.1 s.
- "The vocabulary prompt" or "the language model improves the recognizer". The first beat only a weaker baseline, the second mostly changes the writing.
- "The language model is safe." It changed no correct amount, but it broke 5 and 4 entity values.
- "The second system catches 100% of the errors." That row used a checker that is itself almost free of errors.
- "Implemented ROVER" as if it were the NIST program, "scored with SCLITE", or "state of the art".
- "Reduced wrong amounts." No technique did that measurably.
