#!/bin/sh
# The last whole-file runs on the efficiency cores only, after the Mac ran out of battery under the full load.
# Stops by itself when the battery is at 2% or less. The transcripts do not depend on the speed.
cd "$(dirname "$0")" || exit 1
PY=~/.venvs/speech-units-check/bin/python
LOG=~/.local/share/speech-units-check/runs/advanced/phone_stream/batch-low-power.log
{
  taskpolicy -b $PY -m phonestream batch --model tiny --split test --conditions phone_babble10 pink0
} >> "$LOG" 2>&1 &
JOB=$!
while kill -0 $JOB 2>/dev/null; do
  CHARGE=$(pmset -g batt | grep -Eo '[0-9]+%' | tr -d %)
  if [ "${CHARGE:-100}" -le 2 ]; then echo "battery at $CHARGE%, stopped" >> "$LOG"; pkill -P $JOB; kill $JOB; fi
  sleep 10
done
