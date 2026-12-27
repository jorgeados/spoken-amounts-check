"""python -m detectcorrect STEP. Every decoding step goes on where it stopped."""

import sys

from . import common


def main(step: str) -> None:
    from . import decode
    test_dev, everything = common.recordings("test", "dev"), common.recordings()
    if step == "tiny-words":
        common.run_items("tiny_words", everything, decode.tiny_words)
    elif step == "tiny-beams":
        common.run_items("tiny_beams", test_dev, lambda r: decode.tiny_windows(r, decode.BEAMS))
    elif step == "turbo-words":
        common.run_items("turbo_words", everything, lambda r: decode.turbo_windows(r, 1))
    elif step == "turbo-beams":
        common.run_items("turbo_beams", common.recordings("test"), lambda r: decode.turbo_windows(r, decode.BEAMS))
    elif step == "prompts":
        from . import bias
        bias.build()
    elif step == "tiny-bias":
        for name, text in {"none": None, **decode.prompts(common.RUNS / "prompts.json")}.items():
            common.run_items(f"tiny_bias_{name}", test_dev, lambda r, t=text: decode.tiny_windows(r, 1, t))
    elif step == "turbo-bias-dev":
        for name, text in decode.prompts(common.RUNS / "prompts.json").items():
            common.run_items(f"turbo_bias_{name}", common.recordings("dev"), lambda r, t=text: decode.turbo_windows(r, 1, t))
    elif step == "turbo-bias-test":
        from . import bias
        name = bias.chosen("turbo")
        text = decode.prompts(common.RUNS / "prompts.json")[name]
        common.run_items(f"turbo_bias_{name}", test_dev, lambda r: decode.turbo_windows(r, 1, text))
    elif step.startswith("correct-"):
        from . import correct
        correct.run(step.removeprefix("correct-"))
    elif step == "report":
        from . import experiments
        experiments.main()
    else:
        raise SystemExit(f"unknown step {step}")


main(sys.argv[1])
