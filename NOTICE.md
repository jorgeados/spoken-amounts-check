# Notice for third-party data

This repository stores no audio, no model and no complete transcript file of others. The result files in `small-test/` and `advanced/` quote short parts of the VoiceCodeBench texts, and they name its recordings and its released systems. The two files in `advanced/phone_stream/baselines/` hold error counts for each recording, with the benchmark's anonymous speaker codes and no text. The commands `files` and `step1` download text files of VoiceCodeBench after a typed yes, and their result page quotes short parts of them. These two commands download no audio.

The tests in `small-test/` and `advanced/` used the VoiceCodeBench recordings on one computer. The audio has its own licence: it must not be used for voice cloning, and its licence text must go with every copy. Read the [licence](https://huggingface.co/datasets/besimple-ai/voice-code-bench/blob/main/LICENSE) before you download it.

The dataset card of VoiceCodeBench (`DATASET_CARD.md` in the same dataset repository) also has a section "Prohibited Or Out-Of-Scope Use", and it says that users remain responsible for using the audio consistently with that guidance. Three points touch this repository:

- **Training or fine-tuning speech models.** This repository holds no code, no result and no model of such a test. One was done on a part of the recordings, on one computer, and it is left out for this reason. What stays in `advanced/` changes no weight of a speech model: small logistic curves over confidence values, prompts, voting teams and the settings of the stream were fitted or chosen on a part of the benchmark, and tested on other speakers.
- **Measuring all-purpose speech recognition quality, for example across acoustic environments.** `advanced/phone_stream/` adds simulated phone sound and noise to these recordings. The babble noise is a mix of six other speakers of the same benchmark, and the mixed sound was not kept. Its numbers hold for these recordings only, and they are no general measure of speech recognition on phone lines or in noise.
- **Conclusions about groups of speakers.** No result is shown by accent, and no conclusion about groups of people is drawn. The scoring code of the small test was frozen before the first score, so it still counts by the accent label of the metadata in a results file that is not part of this repository.

VoiceCodeBench, https://huggingface.co/datasets/besimple-ai/voice-code-bench and https://github.com/openbenchmarks-labs/voice-code-bench

Paper: Baumgartner, Tai, Kaelin-Martin, Fan, Debaupte, Wang and Zhong, "VoiceCodeBench: Evaluating Exact Structured-Token Recovery in Automatic Speech Recognition", 2026, https://arxiv.org/abs/2608.28916

The licence of VoiceCodeBench, complete, as read at https://huggingface.co/datasets/besimple-ai/voice-code-bench/blob/main/LICENSE on 2026-12-26. Part 1 covers the texts and transcripts, part 2 the audio:

```text
VoiceCodeBench License

Copyright (c) 2026 BeSimple AI

1. Non-Audio Materials

All files in this repository other than the audio recordings located under
`data/audio/` (the "Non-Audio Materials") are licensed under the MIT License:

Permission is hereby granted, free of charge, to any person obtaining a copy
of the Non-Audio Materials and associated documentation files, to deal in the
Non-Audio Materials without restriction, including without limitation the
rights to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Non-Audio Materials, and to permit persons to whom the Non-Audio
Materials are furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Non-Audio Materials.

2. Audio Data

The audio recordings located under `data/audio/`, including any copies,
excerpts, or representations derived from those recordings (the "Audio Data"),
may be used, copied, modified, and distributed, subject to the following
conditions:

- The Audio Data must not be used, directly or indirectly, for Voice Cloning.
- This copyright notice and license must be included with any copy or
  substantial portion of the Audio Data.

"Voice Cloning" means using the Audio Data to create, train, fine-tune, adapt,
condition, prompt, or operate any system intended to synthesize, convert,
imitate, replicate, or otherwise generate speech in the voice or vocal identity
of any person whose voice appears in the Audio Data.

Any permission granted for the Audio Data terminates automatically upon breach
of these conditions. All rights in the Audio Data not expressly granted above
are reserved.

3. Disclaimer

THE NON-AUDIO MATERIALS AND AUDIO DATA ARE PROVIDED "AS IS", WITHOUT WARRANTY
OF ANY KIND, EXPRESS OR IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF
MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO
EVENT SHALL THE AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES
OR OTHER LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE,
ARISING FROM, OUT OF OR IN CONNECTION WITH THE NON-AUDIO MATERIALS, AUDIO DATA,
OR THE USE OR OTHER DEALINGS IN THEM.
```
