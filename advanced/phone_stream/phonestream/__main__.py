"""python -m phonestream batch | stream | score | gate | baseline | log"""

import argparse
import sys


def main() -> int:
    from .config import CONDITIONS
    parser = argparse.ArgumentParser(prog="phonestream")
    commands = parser.add_subparsers(dest="command", required=True)
    one = commands.add_parser("batch", help="transcribe whole files in the sound conditions")
    one.add_argument("--model", choices=("tiny", "turbo"), required=True)
    one.add_argument("--conditions", nargs="+", default=list(CONDITIONS), choices=list(CONDITIONS))
    one.add_argument("--split", choices=("train", "dev", "test", "all"), default="test")
    one = commands.add_parser("stream", help="start the WebSocket server and send recordings to it")
    one.add_argument("--name", required=True)
    one.add_argument("--condition", choices=("clean", "phone", "phone_babble10"), default="phone")
    one.add_argument("--split", choices=("dev", "test"), default="dev")
    one.add_argument("--limit", type=int)
    one.add_argument("--only", nargs="+", help="the ids of single recordings")
    one.add_argument("--pace", choices=("virtual", "real"), default="virtual")
    one.add_argument("--step", type=float, default=1.0)
    one.add_argument("--end-silence", type=float, default=0.5)
    one.add_argument("--prompt", type=int, default=0, help="characters of settled text given to the model")
    one.add_argument("--context", type=float, default=0.0, help="seconds of earlier sound that the model hears again")
    one.add_argument("--fallback", action="store_true", help="decode again when the text repeats itself")
    one.add_argument("--no-early", action="store_true", help="do not decode before the end of speech is certain")
    commands.add_parser("score", help="score everything, write results.json, the picture and RESULTS.md")
    one = commands.add_parser("baseline", help="store the counts of a run as the baseline")
    one.add_argument("--run", required=True)
    one.add_argument("--name", required=True)
    one = commands.add_parser("gate", help="compare a run with a baseline; exit code 1 when it is worse")
    one.add_argument("--baseline", required=True)
    one.add_argument("--run", required=True)
    one.add_argument("--wer-margin", type=float, default=0.5, help="points of word error rate")
    one.add_argument("--amounts-margin", type=int, default=1, help="more wrong amounts than the baseline")
    one.add_argument("--split", choices=("all", "train", "dev", "test"), default="all", help="compare these speakers only")
    one.add_argument("--out", help="write the decision to this JSON file")
    commands.add_parser("log", help="log all experiments to MLflow")
    options = parser.parse_args()
    if options.command == "batch":
        from . import batch
        batch.run(options.model, options.conditions, options.split)
    elif options.command == "stream":
        from . import client
        client.run(options)
    elif options.command == "score":
        from . import score
        score.build()
        from . import chart
        chart.draw()
        from . import report
        report.build()
    elif options.command == "log":
        from . import track
        track.log_all()
    else:
        from . import gate
        return gate.command(options)
    return 0


if __name__ == "__main__":
    sys.exit(main())
