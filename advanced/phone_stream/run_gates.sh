#!/bin/sh
# The gate on real runs. The repeat of the same model should pass; phone sound and noise should fail for tiny.en.
cd "$(dirname "$0")" || exit 1
PY=~/.venvs/speech-units-check/bin/python
R=~/.local/share/speech-units-check/runs/advanced/phone_stream
mkdir -p "$R/gate"
gate() {
  echo "== $4"
  $PY -W ignore -m phonestream gate --baseline "$1" --split "$2" --run "$R/batch/$3.jsonl" --out "$R/gate/$4.json"
  echo "exit code $?"
}
gate tiny_clean test tiny__clean tiny_repeat_clean_test
gate tiny_clean test tiny__phone tiny_phone_test
gate tiny_clean test tiny__babble10 tiny_babble10_test
gate turbo_clean test turbo__phone turbo_phone_test
gate turbo_clean test turbo__babble10 turbo_babble10_test
