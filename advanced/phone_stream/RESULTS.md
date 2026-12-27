# Results: speech recognition under phone conditions

Personal project, not peer-reviewed. Built with coding agents. Scored on 2026-12-25. Some planned runs are missing: see "What is missing".

## What came out

- **Phone sound alone costs little.** On the test speakers, the word error rate of tiny.en goes from 19.9% to 21.4%
  (+1.5 points, 95% interval -0.2 to +3.1) and that of large-v3-turbo from 10.9% to 11.5% (+0.6 points, -0.0 to +1.1).
  Both intervals touch zero, so neither loss is proved. Wrong amounts did not rise (4 against 5, and 0 against 0, of 46).
- **Other voices in the background cost much more.** With babble at 10 dB, tiny.en goes to 44.2% and large-v3-turbo only
  to 14.3%. At 0 dB both fail (96.5% and 75.9%).
- **Phone and babble together are worse than each alone.** On the 33 recordings that were finished, tiny.en has 26.0% on
  phone sound, 50.7% with babble at 10 dB, and 66.2% with both (+15.5 points against babble alone, 12.1 to 19.3).
- **Streaming with tiny.en costs accuracy.** On 42 test recordings (phone sound): 29.8% against 23.3% for whole files, +6.6
  points (1.0 to 18.9). One endless loop ("dot dot dot ...") in one recording makes most of that: without this recording
  the difference is +2.2 points (0.4 to 4.5). That second number was computed after the loop was seen
  (`python -m phonestream.checks`).
- **Delays of the stream:** first word 1.11 s after speech begins (median), final text 0.83 s after speech ends (median;
  95th percentile 0.85 s). 0.8 s of that is the silence the server waits for; the decode was always ready by then.
  Real-time factor 0.154. These numbers use the server's own clock ("virtual" pace, see the limits).
- **Settled words never changed** (0 of 5,232; the method is built so, and the count confirms it). Without local agreement a caller would have seen many changes: 42% as many
  words were replaced or removed as were finally written. The price is time: the first settled word comes after 2.14 s.
- **The regression gate works on real runs**: it passed a repeat of the same model and failed the four runs
  with phone sound or babble.

## Whole files: test speakers

84 recordings of 27 speakers, 94 minutes. Nothing was tuned here. The clean rows are the transcripts of the small speech test.

| Sound | tiny.en: word error rate | points against clean | wrong amounts | large-v3-turbo: word error rate | points against clean | wrong amounts |
| --- | --- | --- | --- | --- | --- | --- |
| clean | 19.9% (16.0 to 24.8) |  | 5 of 46 | 10.9% (9.0 to 12.8) |  | 0 of 46 |
| phone (G.711, 8 kHz) | 21.4% (17.3 to 26.3) | +1.5 (-0.2 to +3.1) | 4 of 46 | 11.5% (9.5 to 13.5) | +0.6 (-0.0 to +1.1) | 0 of 46 |
| babble 20 dB | 24.2% (19.0 to 31.1) | +4.2 (+2.3 to +6.8) | 5 of 46 | not run | not run | not run |
| pink noise 20 dB | 23.0% (18.0 to 28.8) | +3.0 (+1.6 to +4.8) | 7 of 46 | not run | not run | not run |
| babble 10 dB | 44.2% (35.7 to 53.7) | +24.3 (+18.4 to +30.9) | 15 of 46 | 14.3% (11.3 to 17.6) | +3.4 (+1.7 to +5.5) | 1 of 46 |
| pink noise 10 dB | 33.8% (26.6 to 42.4) | +13.9 (+9.6 to +19.1) | 12 of 46 | not run | not run | not run |
| babble 5 dB | 72.5% (63.8 to 80.8) | +52.6 (+45.3 to +60.0) | 29 of 46 | not run | not run | not run |
| pink noise 5 dB | 50.8% (42.0 to 60.4) | +30.8 (+24.5 to +37.5) | 18 of 46 | not run | not run | not run |
| babble 0 dB | 96.5% (94.4 to 98.7) | +76.6 (+71.9 to +80.4) | 44 of 46 | 75.9% (60.4 to 92.6) | +65.0 (+50.6 to +80.7) | 19 of 46 |

Word error rates are against the written reference, with the normalization of the small speech test. Intervals draw the
speakers 1,000 times with seed 20261225. Differences are paired. With only 46 amounts, one amount more or less is 2.2
points, so small differences in wrong amounts mean nothing. The command `score` also draws a picture of these rates.

All 262 recordings were scored on clean sound only (tiny.en 20.96%, large-v3-turbo 10.94%, from the small speech test).

A repeat of tiny.en on the same clean sound gave another text in 5 of 84 recordings and +0.33 points. The likely
reason is the random retry at higher temperatures. So differences of a few tenths of a point are noise.

**How the sound was made.** Phone: 300 to 3,400 Hz, 8 kHz, G.711 mu-law, by ffmpeg. Babble: 6 other speakers of the same
set at equal level. Pink noise: power falls with 1/frequency, 20 Hz to 8 kHz. The ratio compares the noise with the parts
that hold speech, not with the pauses. Each recording gets the same noise at every level. Noise is added before the phone line.

## Streaming

A local WebSocket server gets 20 ms frames (160 bytes of mu-law). Silero voice activity detection finds the utterances,
tiny.en decodes the open utterance again after each second of new sound, and a word is settled when two decodes in a row
agree (local agreement, known from whisper-streaming; the code here is new).

| Run | Recordings | Word error rate, streaming | Whole file | Points of difference | Wrong amounts, streaming / whole file |
| --- | --- | --- | --- | --- | --- |
| end0.8 | 42 | 29.8% (21.4 to 43.3) | 23.3% (18.4 to 29.4) | +6.6 (+1.0 to +18.9) | 1 / 2 of 23 |
| end0.8_real_time | 6 | 14.6% (5.9 to 19.9) | 17.6% (11.2 to 22.4) | -3.0 (-7.0 to +6.2) | 0 / 0 of 7 |

| Run | Utterances | First word, s | First settled word, s | Final text after end of speech, s | Word settled after it was spoken, s | Real-time factor | Shown words that changed (strict) | Shown words that changed (mild) | Settled words that changed | Load average of the Mac |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| end0.8 | 145 | 1.11 / 1.16 | 2.14 / 3.17 | 0.83 / 0.85 | 1.39 / 3.06 | 0.154 | 54.9% (39.7 to 78.0) | 42.0% (29.9 to 62.3) | 0 of 5232 | 9 to 21 |
| end0.8_real_time | 16 | 1.28 / 3.01 | 2.18 / 4.74 | 0.84 / 3.89 | 1.97 / 5.64 | 0.524 | 37.8% (31.0 to 43.3) | 28.3% (21.1 to 32.9) | 0 of 682 | 9 to 40 |

Pairs of numbers are the median and the 95th percentile over utterances. "Final text" is the moment when the utterance is
closed. "Strict" counts all shown words from the first changed word on; "mild" counts only the words that were replaced or
removed. Both are divided by the final words, and one word can change several times. The table does not show the display
with settled words only, because nothing changed there.

**Settings.** Chosen on 9 recordings of the 6 dev speakers: 0.8 s of silence had a lower word error rate than 0.5 s, by 1.4
points on few recordings, so this choice is weak. Hearing 8 s of earlier sound again did not help on the 5 recordings
that were run.

| Run | Recordings | Word error rate, streaming | Whole file | Points of difference | Wrong amounts, streaming / whole file |
| --- | --- | --- | --- | --- | --- |
| step1.0_end0.5_context0_prompt0 | 9 | 31.7% (23.7 to 37.5) | 24.8% (20.5 to 27.2) | +6.9 (+1.1 to +11.8) | 0 / 0 of 5 |
| step1.0_end0.8_context0_prompt0 | 9 | 30.3% (21.6 to 35.4) | 24.8% (20.5 to 27.2) | +5.5 (+0.0 to +8.4) | 0 / 0 of 5 |
| step1.0_end0.8_context8_prompt0 | 5 | 31.9% (21.8 to 38.4) | 25.4% (18.3 to 31.1) | +6.5 (+2.5 to +9.4) | 0 / 0 of 2 |

**What was changed on the way.** (1) The first version matched settled words by time, and lost words after pauses. Now it
matches by text. On the 9 dev recordings this did not lower the word error rate (30.3% now, 29.9% before), so it is no
proven gain. (2) The server's start time was taken from one frame; now from the earliest estimate over all frames.
(3) After the endless loop on the test speakers, a retry at higher temperature was added (`--fallback`). It is not proved
to help: the loop recording gave no loop with it, but also none in a repeat without it. All numbers above are without it.

## The regression gate

| Run against the clean baseline | Recordings | Points of word error rate | Wrong amounts | Decision |
| --- | --- | --- | --- | --- |
| tiny_babble10_test | 84 | +24.3 (+18.4 to +30.9) | +10 | failed |
| tiny_phone_test | 84 | +1.5 (-0.2 to +3.1) | -1 | failed |
| tiny_repeat_clean_test | 84 | +0.3 (-0.3 to +1.1) | +0 | passed |
| turbo_babble10_test | 84 | +3.4 (+1.7 to +5.5) | +1 | failed |
| turbo_phone_test | 84 | +0.6 (-0.0 to +1.1) | +0 | failed |

Margins: 0.5 points of word error rate, 1 more wrong amount. The gate decides by the measured difference, not by the interval.
So it also stops large-v3-turbo on phone sound, where the loss of 0.62 points is not proved. A test feeds a damaged run
through the real command and checks exit code 1.

## Limits

- **The Mac ran out of battery during the work** and hibernated once. The streaming run in the first row had ended
  before that. Other programs used the processor during all runs (last column).
- **The real-time check agrees only in part.** Six recordings were also sent at true speed. In the calls where the computer
  was about equally fast, the delays agree within 0.05 s (median time to the final text). In the last three calls the computer was
  much slower (real-time factor 0.47 to 0.91), and the final text came after up to 3.9 s. On a loaded computer the delays of
  the first row do not hold.
- Added by the review: the band filter is gentle. Measured on white noise, the phone copy loses only 5 dB at 200 to 300 Hz, 12 dB at 100
  to 200 Hz and 23 dB at 50 to 100 Hz. A real phone line can cut more. The files are 8 kHz, one channel, G.711 mu-law (all 134 checked).
- The delay of a real phone network, and of any network, is not included. The server ran on the same computer.
- The recordings are read aloud and clean, and the phone sound and the noise are simulated. No real calls were used.
- Only tiny.en was streamed, with one step length (1 s).
- The end of speech is the one that the server's own voice detection found, not a mark set by a person.
- The 33 recordings with phone and babble are the first of the file (contact and technical texts, no amounts), not a random choice.

## What is missing

Stopped because the battery was at 3%: phone + babble for 51 recordings, phone + pink noise, pink noise at 0 dB (tiny.en,
10 of 84 done), all pink noise and babble at 20 and 5 dB for large-v3-turbo, phone sound for the recordings of the other
speakers, streaming with the retry, with 0.5 s of silence, and of clean sound on the test speakers. `run_batches.sh` and `run_test.sh` go on where they stopped.

## What the results support

- Built a local WebSocket speech recognition server for 20 ms G.711 mu-law frames, with Silero voice activity detection and
  local agreement; tested on 42 recordings (46 minutes, 22 speakers) with simulated phone sound.
- Measured there with Whisper tiny.en: median 1.11 s to the first word, final text 0.83 s after the end of speech, real-time
  factor 0.154, 0 of 5,232 settled words changed. (In simulated time on a laptop.)
- Measured two Whisper models on phone sound and noise with paired 95% intervals by speaker: babble at 10 dB raised the word
  error rate from 19.9% to 44.2% (tiny.en) and from 10.9% to 14.3% (large-v3-turbo), 84 recordings, 27 speakers.
- Built a regression gate with exit codes on word error rate and wrong amounts; it
  passed a repeat run and stopped four runs with phone sound or babble.
- Tracked all experiments in MLflow.

## Claims that would be too strong

- "Real phone calls", "telephony in production", "PSTN integration": the phone sound was simulated on one computer.
- "Sub-second latency" without the words "final text after the end of speech": the first word takes 1.1 s.
- "Holds its latency under load": it did not.
- "Streaming without loss of accuracy": it lost 6.6 points.
- "Phone sound does not hurt recognition": the loss is small and not proved, which is not the same as no loss.
- "The retry fixes endless loops", "text matching improved accuracy": not proved.
- "Fewer or more wrong amounts on phone sound": 46 amounts are too few.
