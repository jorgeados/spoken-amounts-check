#!/bin/sh
# All whole-file runs. Test speakers first, then the other recordings. Safe to start again: finished recordings are skipped.
cd "$(dirname "$0")" || exit 1
PY=~/.venvs/speech-units-check/bin/python
LOGS=~/.local/share/speech-units-check/runs/advanced/phone_stream
case "$1" in
tiny)
  $PY -m phonestream batch --model tiny --split test
  $PY -m phonestream batch --model tiny --split all --conditions phone clean phone_babble10 ;;
turbo)
  $PY -m phonestream batch --model turbo --split test --conditions phone babble10 babble0 phone_babble10 pink0 babble5
  $PY -m phonestream batch --model turbo --split all --conditions phone ;;
esac >> "$LOGS/batch-$1.log" 2>&1
