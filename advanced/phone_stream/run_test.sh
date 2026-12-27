#!/bin/sh
# Streaming on 42 recordings of the test speakers, phone sound. 0.8 s had the lowest word error rate on the dev speakers.
# The first run showed an endless loop in one recording, so --fallback was added after it. Both runs are kept.
cd "$(dirname "$0")" || exit 1
S="$HOME/.venvs/speech-units-check/bin/python -m phonestream stream --split test --condition phone --step 1.0"
{
  $S --limit 42 --end-silence 0.8 --name test_phone_end0.8
  $S --limit 6 --end-silence 0.8 --pace real --name test_phone_end0.8_real_time
  $S --limit 42 --end-silence 0.8 --fallback --name test_phone_end0.8_fallback
  $S --limit 42 --end-silence 0.5 --fallback --name test_phone_end0.5_fallback
} >> ~/.local/share/speech-units-check/runs/advanced/phone_stream/stream-test.log 2>&1
