#!/bin/sh
# Settings of the streaming transcriber, chosen on dev speakers only: the first LIMIT of their 17 recordings (the order
# comes from a hash). Columns: step, silence that ends an utterance, seconds of context, characters of prompt.
cd "$(dirname "$0")" || exit 1
# The context run was stopped after 5 recordings, because it was no better.
PY=~/.venvs/speech-units-check/bin/python
for cfg in "1.0 0.8 0 0" "1.0 0.8 8 0" "1.0 0.5 0 0" "1.0 0.8 0 200"; do
  set -- $cfg
  $PY -m phonestream stream --split dev --limit "${LIMIT:-9}" --condition phone --step "$1" --end-silence "$2" \
    --context "$3" --prompt "$4" --name "dev_step$1_end$2_context$3_prompt$4"
done >> ~/.local/share/speech-units-check/runs/advanced/phone_stream/stream-dev.log 2>&1
