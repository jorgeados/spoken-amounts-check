# Small speech test: two open models on public recordings

Personal project, not peer-reviewed. Built with coding agents. Scored on 2026-12-25.

## What came out

- Whisper tiny.en (our run): word error rate 20.96% (95% interval 19.0% to 23.1%), rank 27 of 30. Wrong amounts: 13 of 130 (10.0%, interval 4.9% to 15.7%), shared rank 26 of 30. Silent errors among them: 11. If every digit counts: 18 wrong.
- Whisper large-v3-turbo (our run): word error rate 10.94% (95% interval 9.9% to 12.0%), rank 15 of 30. Wrong amounts: 1 of 130 (0.8%, interval 0.0% to 2.8%), shared rank 2 of 30. Silent errors among them: 0. If every digit counts: 1 wrong.
- 26 released systems together: 143 of 3,380 readings wrong (4.2%). 91 are labelled silent, on 51 different amounts. The benchmark's own decision also calls 53 of them wrong, on 36 different amounts. 2 systems are not in this count, because they got fewer than half of the amounts right.
- The rank by word errors depends on how a system writes numbers. With a kinder count, added after the run, large-v3-turbo falls to rank 20. See the note above the big table.
- Trust the count of wrong amounts more than the split into silent and visible. A second agent read all 11 silent labels of tiny.en: in 6 of them the model wrote a number in broken pieces, which a reader would notice.

## What was run

Two open speech models ran on a laptop on 262 public recordings by 85 speakers (4.95 hours of audio). The same program then scored them beside 28 speech systems whose transcripts the benchmark had already released.

| Model | Device | Precision | Recordings | Failed calls | Compute | Audio | Faster than the audio | Library | Model version |
|---|---|---|---|---|---|---|---|---|---|
| Whisper tiny.en (our run) | cpu | float32 | 262 of 262 | 0 | 2.2 min | 4.95 h | 134 times | faster-whisper 1.2.1, ctranslate2 4.9.5 | 0d3d19a32d33 |
| Whisper large-v3-turbo (our run) | mps | float16 | 262 of 262 | 0 | 13.6 min | 4.95 h | 22 times | transformers 5.27.1, torch 2.16.0 | 41f01f3fe87f |

Recordings, texts and released transcripts: VoiceCodeBench by BeSimple AI, commit 8edfa39 (https://arxiv.org/abs/2608.28916). It holds 300 recordings. 38 are refused: 35 of the healthcare domain and 3 clinic billing calls. The 130 amounts are money, percentages and numbers with a unit. 0 amounts were left out because the reader cannot read them.

The makers of the benchmark made the released transcripts, between May and October 2026, with the settings that each of their files records. These services change, so a row describes a system as it was on that day, not as it is now. ‡ marks 5 of the 28 systems that the benchmark's current list of 23 no longer holds: their transcripts come from its folder of the paper, or from an older copy of the benchmark (its GitHub repository, commit ee178c2).

Word error rate: EnglishTextNormalizer (transformers.models.whisper.english_normalizer) with normalizer.json of openai/whisper-large-v3-turbo, then jiwer. Intervals resample the speakers, 1,000 times. When all speakers give the same answer, the table shows the Wilson interval.

The rules were frozen on 2026-12-25, before our runs (SHA-256 `6c832541e3cf33eff0a2e5047b7195d374a8d64042dd701db3be6b598ddab4b0`). The scoring code and the data were frozen on 2026-12-25, before the first score. Changes after that: (1) 2026-12-25, small-test/speechaudio/score.py: After the first score was seen: the pooled count of the released systems now follows rule E3 (it had wrongly included two systems with fewer than half of the amounts right); three things were added beside the frozen numbers: the word error rate against the lower of both reference forms, the benchmark's own decisions, and its published word error rates. No label, no word error rate and no rank of the first score changed.

## All systems on the same recordings

A silent error is a wrong amount that still looks right (another size, the same kind of unit). A visible error is missing, broken, or has another unit. A difference of at most 0.5% is no error. One column shows the count when each digit must be right. Equal rates share a rank. The names of the released systems are the names of their files. † fewer than half of the amounts right. ‡ no longer in the benchmark's current list of systems.

Read the rank by word errors with care: it also measures how a system writes numbers. `openai_gpt_live_transcribe_streaming` has 19.1% against the written form and 5.3% against the spoken form. `deepgram_nova3` has 22.2% and 6.5%; the benchmark itself publishes 8.2% for it, with its own method and on all 300 recordings. So we added one column after the run: for each recording, the reference form that gives the lower rate. There, large-v3-turbo has 8.6% and rank 20 of 30.

| Rank by word errors | System | Word error rate (written form) | 95% interval | Against the spoken form | Lower of both forms (added later) | Rank by amounts | Wrong amounts | Amount error rate | 95% interval | Silent | Visible | Wrong if every digit counts | Wrong by the benchmark's decision |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | assemblyai_universal_3_5_pro | 4.53% | 4.0% to 5.2% | 17.5% | 4.4% (rank 1) | 5 | 2 of 130 | 1.5% | 0.0% to 4.0% | 1 | 1 | 7 | 7 |
| 2 | assemblyai_universal_3_pro ‡ | 5.24% | 4.7% to 5.8% | 17.9% | 5.1% (rank 2) | 5 | 2 of 130 | 1.5% | 0.0% to 4.0% | 1 | 1 | 7 | 7 |
| 3 | openai_gpt_4o_transcribe ‡ | 5.70% | 5.1% to 6.4% | 17.4% | 5.2% (rank 4) | 1 | 0 of 130 | 0.0% | 0.0% to 6.4% | 0 | 0 | 0 | 0 |
| 4 | assemblyai_universal_3_6_pro_streaming | 6.16% | 5.6% to 6.8% | 18.3% | 6.1% (rank 7) | 14 | 4 of 130 | 3.1% | 0.7% to 6.4% | 3 | 1 | 12 | 11 |
| 5 | modal_inkling | 6.83% | 5.8% to 8.2% | 17.2% | 6.1% (rank 6) | 14 | 4 of 130 | 3.1% | 0.0% to 7.1% | 2 | 2 | 5 | 4 |
| 6 | assemblyai_universal_3_pro_streaming ‡ | 7.79% | 7.2% to 8.5% | 18.2% | 7.5% (rank 11) | 23 | 10 of 130 | 7.7% | 4.1% to 11.1% | 10 | 0 | 18 | 16 |
| 7 | google_cloud_chirp_3 | 7.98% | 7.1% to 9.1% | 18.4% | 7.5% (rank 10) | 14 | 4 of 130 | 3.1% | 0.7% to 6.4% | 3 | 1 | 4 | 2 |
| 8 | elevenlabs_scribe_v2_realtime_streaming | 9.16% | 7.6% to 11.2% | 17.7% | 8.2% (rank 17) | 17 | 6 of 130 | 4.6% | 1.5% to 8.9% | 3 | 3 | 10 | 7 |
| 9 | elevenlabs_scribe_v2 | 9.19% | 8.4% to 10.0% | 13.3% | 5.7% (rank 5) | 2 | 1 of 130 | 0.8% | 0.0% to 2.6% | 1 | 0 | 1 | 0 |
| 10 | google_cloud_chirp_3_streaming | 9.55% | 8.5% to 10.8% | 18.5% | 8.9% (rank 22) | 22 | 9 of 130 | 6.9% | 3.3% to 10.8% | 7 | 2 | 10 | 9 |
| 11 | mistral_voxtral_mini_transcribe_2 | 9.59% | 8.8% to 10.4% | 14.7% | 7.7% (rank 13) | 11 | 3 of 130 | 2.3% | 0.0% to 5.0% | 3 | 0 | 4 | 4 |
| 12 | whisper_large_v3 | 9.70% | 8.8% to 10.7% | 15.5% | 7.8% (rank 14) | 5 | 2 of 130 | 1.5% | 0.0% to 4.3% | 2 | 0 | 2 | 2 |
| 13 | xai_grok_voice_transcribe_2_0 | 9.80% | 8.9% to 10.9% | 14.7% | 8.6% (rank 19) | 5 | 2 of 130 | 1.5% | 0.0% to 3.8% | 1 | 1 | 2 | 1 |
| 14 | openai_gpt_transcribe | 10.79% | 9.9% to 11.8% | 12.4% | 7.3% (rank 9) | 5 | 2 of 130 | 1.5% | 0.0% to 4.1% | 1 | 1 | 2 | 2 |
| 15 | Whisper large-v3-turbo (our run) | 10.94% | 9.9% to 12.0% | 14.9% | 8.6% (rank 20) | 2 | 1 of 130 | 0.8% | 0.0% to 2.8% | 0 | 1 | 1 | not judged |
| 16 | mistral_voxtral_mini_transcribe_realtime_streaming | 10.98% | 9.7% to 12.3% | 15.9% | 8.9% (rank 21) | 11 | 3 of 130 | 2.3% | 0.0% to 5.3% | 2 | 1 | 4 | 3 |
| 17 | xai_grok_voice_transcribe_2_0_streaming | 12.02% | 10.8% to 13.4% | 14.0% | 9.4% (rank 24) | 20 | 8 of 130 | 6.2% | 1.7% to 11.8% | 6 | 2 | 14 | 5 |
| 18 | cartesia_ink_2_streaming | 12.56% | 11.6% to 13.7% | 16.6% | 11.1% (rank 25) | 17 | 6 of 130 | 4.6% | 1.4% to 8.3% | 5 | 1 | 31 | 1 |
| 19 | meta_muse_voice_transcribe_1_0_streaming | 12.69% | 11.6% to 13.9% | 12.3% | 7.9% (rank 15) | 25 | 11 of 130 | 8.5% | 3.6% to 14.3% | 2 | 9 | 11 | 6 |
| 20 | meta_muse_voice_transcribe_1_0 | 12.89% | 11.8% to 14.2% | 12.3% | 7.9% (rank 16) | 26 | 13 of 130 | 10.0% | 5.4% to 15.5% | 2 | 11 | 13 | 9 |
| 21 | openai_gpt_realtime_whisper_streaming ‡ | 13.52% | 12.5% to 14.7% | 11.9% | 9.0% (rank 23) | 17 | 6 of 130 | 4.6% | 0.9% to 9.6% | 6 | 0 | 9 | 4 |
| 22 | amazon_transcribe_streaming | 13.55% | 12.4% to 14.9% | 18.5% | 12.8% (rank 28) | 28 | 21 of 130 | 16.2% | 9.7% to 23.1% | 9 | 12 | 21 | 18 |
| 23 | modal_nvidia_parakeet_tdt_0_6b_v3 | 13.61% | 12.3% to 15.0% | 16.0% | 11.1% (rank 26) | 23 | 10 of 130 | 7.7% | 2.9% to 13.3% | 7 | 3 | 11 | 9 |
| 24 | modal_meta_omniasr_llm_unlimited_7b_v2 ‡ † | 13.98% | 13.0% to 14.9% | 19.7% | 12.8% (rank 27) | 29 | 68 of 130 | 52.3% | 43.1% to 61.5% | 39 | 29 | 71 | 38 |
| 25 | inworld_stt_1 | 18.53% | 17.3% to 19.8% | 9.2% | 8.2% (rank 18) | 20 | 8 of 130 | 6.2% | 2.7% to 10.0% | 8 | 0 | 10 | 5 |
| 26 | openai_gpt_live_transcribe_streaming | 19.09% | 18.2% to 19.9% | 5.3% | 5.2% (rank 3) | 2 | 1 of 130 | 0.8% | 0.0% to 2.8% | 1 | 0 | 1 | 0 |
| 27 | Whisper tiny.en (our run) | 20.96% | 19.0% to 23.1% | 20.1% | 17.1% (rank 29) | 26 | 13 of 130 | 10.0% | 4.9% to 15.7% | 11 | 2 | 18 | not judged |
| 28 | deepgram_nova3 | 22.18% | 20.8% to 23.7% | 6.5% | 6.3% (rank 8) | 5 | 2 of 130 | 1.5% | 0.0% to 5.5% | 2 | 0 | 2 | 0 |
| 29 | deepgram_nova3_streaming | 22.30% | 21.0% to 23.7% | 7.7% | 7.6% (rank 12) | 11 | 3 of 130 | 2.3% | 0.0% to 5.3% | 3 | 0 | 4 | 2 |
| 30 | inworld_stt_1_streaming † | 73.56% | 70.7% to 76.0% | 69.1% | 67.5% (rank 30) | 30 | 117 of 130 | 90.0% | 82.9% to 96.3% | 0 | 117 | 117 | 117 |

The benchmark released its own decision, right or wrong, for each amount. Our program decides the same in 3,515 of 3,640 cases (96.6%). In 42 of the 125 other cases only cents are wrong, and the rule of 0.5% forgives them. In 82 cases our program is stricter than the benchmark, mostly because the word dollars is missing or the number is broken in two. The command `score` writes all cases to `disagreements.json`, which is not part of this repository.

## Five examples of a wrong amount

Chosen by a rule that was fixed before the run: our two models only, silent errors first, the largest first, each recording once. The size of the error in examples 1, 3 and 5 is not real: the model wrote the number in pieces, and the program compared only one piece (for example 1, only the 20 cents).

| # | Recording | Model | True amount | Spoken text | What the model wrote | Result |
|---|---|---|---|---|---|---|
| 1 | dense_mixed_stress_006 | Whisper tiny.en (our run) | $21640.20 | ... after the second scan. Finance has the provisional claim at twenty one thousand six hundred forty dollars and twenty cents, but do not submit that amount until scan station port five ... | ... was the provisional claim at 21,600 foot dollars and 20 cents, but do not submit that amount until the concentration port ... | Silent error: 108,201 times too small |
| 2 | legal_insurance_government_008 | Whisper tiny.en (our run) | $947.20 | ... date as December 27 2025. The estimate line should show nine hundred forty seven dollars and twenty cents because that is the amount on the uploaded repair invoice. ... | ... header so I can't any can read it. Put claim AUTO-CA-7 for $7.20 because that is the amount on the uploaded repair invoice. ... | Silent error: 132 times too small |
| 3 | retail_logistics_order_041 | Whisper tiny.en (our run) | 80.4 lb | ... note. Also flag the case handling, because each case weighs eighty point four pounds and the team shouldn't stack it above shoulder height. ... | ... note. flag the case handling because each case weighs 80, 4 pounds and the team shouldn't stack it above shoulder height. ... | Silent error: 20.1 times too small |
| 4 | finance_billing_033 | Whisper tiny.en (our run) | $777.07 | ... and eighty eight cents, and show the remaining variance as seven hundred seventy seven dollars and seven cents, or one point nine percent. The temporary allocation should ... | ... budget at $27,396.88 and show the remaining variance at $77.07 or 1.9%. The temporary allocation should be 27.5% while the ... | Silent error: 10.1 times too small |
| 5 | finance_billing_040 | Whisper tiny.en (our run) | $296.79 | ... five cents, while the deduction line that looks wrong is two hundred ninety six dollars and seventy nine cents. Please compare those against the signed wage correction ... | ... is $2,695.45 while the deduction line that looks wrong is $200, $96.79. Please compare those against the sign wage ... | Silent error: 32.6% too small |

## Our two models by group

| Model | Money | Percentages | Measurements with a unit |
|---|---|---|---|
| Whisper tiny.en (our run) | 12 of 69 | 0 of 50 | 1 of 11 |
| Whisper large-v3-turbo (our run) | 1 of 69 | 0 of 50 | 0 of 11 |

| Domain | Recordings | Speakers | tiny.en: word error rate | tiny.en: wrong amounts | large-v3-turbo: word error rate | large-v3-turbo: wrong amounts |
|---|---|---|---|---|---|---|
| contact_routing | 45 | 38 | 20.7% | no amounts | 9.0% | no amounts |
| dense_mixed_stress | 17 | 16 | 21.9% | 2 of 19 | 7.6% | 0 of 19 |
| education_workplace | 25 | 21 | 22.2% | no amounts | 10.3% | no amounts |
| finance_billing | 40 | 33 | 15.3% | 6 of 67 | 7.9% | 0 of 67 |
| legal_insurance_government | 35 | 30 | 15.8% | 3 of 29 | 5.3% | 1 of 29 |
| retail_logistics_order | 45 | 37 | 18.9% | 2 of 15 | 11.7% | 0 of 15 |
| technical_it_dev | 55 | 42 | 29.1% | no amounts | 19.0% | no amounts |

| Difficulty | Recordings | Speakers | tiny.en: word error rate | tiny.en: wrong amounts | large-v3-turbo: word error rate | large-v3-turbo: wrong amounts |
|---|---|---|---|---|---|---|
| dense | 81 | 55 | 21.3% | 5 of 54 | 11.6% | 1 of 54 |
| light | 27 | 26 | 18.7% | 0 of 1 | 8.2% | 0 of 1 |
| standard | 99 | 59 | 20.1% | 5 of 33 | 11.0% | 0 of 33 |
| stress | 55 | 43 | 22.5% | 3 of 42 | 10.9% | 0 of 42 |

No group here has fewer than 5 speakers. Still, read the groups as a description only.

## Limits

- One public test (VoiceCodeBench), in English. Another test can give another order.
- Clean speech, read aloud from a script. Real calls are noisier, and people speak differently when they do not read.
- No live calls, no streaming and no phone sound were tested.
- We ran only two models, both open. The other transcripts were made and released by the benchmark.
- There are only 130 true amounts. One amount more or less moves the amount error rate by 0.8 points, so neighbours in the ranking are not really different.
- All systems heard the same recordings, and many speakers read several of them. The intervals respect the speakers. They do not show how much a model changes from run to run: each model ran once.
- The word error rate depends on the normalization and on the form of the reference. A system that writes numbers as words loses many places against the written form, although it heard them right.
- Some silent labels are too strict or do not look right to a reader. When the word dollars is missing, or when a number is broken in two, the program reads only the part that has a unit: for "947 and 20 cents" it reads 20 cents. Examples 1, 3 and 5 show such broken numbers. The program also does not accept "13.3 in" for 13.3 inches. Whether a whole sentence sounds plausible was not judged.
- In one recording (legal_insurance_government_027) the transcripts of many systems show that the speaker repeats parts of the amount. The only wrong amount of large-v3-turbo is there.
- The speech models may have seen similar texts in training. We cannot check that.
- The rules also planned a table by accent. The public version leaves it out, because most of those groups hold very few speakers and the benchmark's data card warns against conclusions about groups of speakers.
- Healthcare is left out: the 35 recordings of that domain and 3 recordings of clinic billing calls. So 262 recordings are scored, and not the 265 that were downloaded.
- No person listened to the recordings or checked the labels. The program alone decided what is a silent error.
- The checks of the older program one folder up (a second system, a risk list) were not run here.

## Repeat it

```bash
cd small-test
PY=~/.venvs/speech-units-check/bin/python
$PY -m speechaudio freeze      # stops if the rules changed
$PY -m speechaudio run         # transcribes only what is missing (both models)
$PY -m speechaudio score       # scores all systems, writes results.json
$PY -m speechaudio report      # writes RESULTS.md and results.html
$PY -m pytest -q -p no:cacheprovider tests
```

The rules stand in `rules/RULES-v1.md`. The program writes logs, labels and numbers to `~/.local/share/speech-units-check/runs/small-test/`. They are not part of this repository.
