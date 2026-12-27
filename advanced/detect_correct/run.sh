#!/bin/zsh
# run.sh STEP... : runs the steps one after the other, with a log in the run folder
cd "${0:A:h}"
for step in "$@"; do
  ~/.venvs/speech-units-check/bin/python -W ignore -m detectcorrect "$step" 2>&1 | grep -vE "transformers\]|Loading weights|ctranslate2" >> ~/.local/share/speech-units-check/runs/advanced/detect_correct/$1.log
done
