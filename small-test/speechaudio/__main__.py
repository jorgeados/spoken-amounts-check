"""python -m speechaudio freeze | run | score | report"""

import argparse
import sys

from . import data, freeze, settings, transcribe

MANIFEST = settings.RUNS / "freeze.json"


def main() -> int:
    parser = argparse.ArgumentParser(prog="speechaudio", description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("freeze", help="freeze the rules (before the runs)")
    run = commands.add_parser("run", help="transcribe what is missing, with both models or with one")
    run.add_argument("--only", choices=list(transcribe.MODELS))
    score = commands.add_parser("score", help="freeze the scoring code, then score every system")
    score.add_argument("--repair", default="", help="accept a changed frozen file, with this written reason")
    commands.add_parser("report", help="write RESULTS.md and results.html from the saved numbers")
    args = parser.parse_args()

    if args.command == "report":
        from . import report
        report.build()
        return 0
    stage = freeze.freeze("rules", freeze.RULES, MANIFEST)
    print("rules frozen at", stage["frozen_at"], flush=True)
    if args.command == "run":
        names = [args.only] if args.only else list(transcribe.MODELS)
        return 1 if sum(transcribe.run_model(name, data.recordings()) for name in names) else 0
    if args.command == "score":
        from . import score as scoring
        freeze.freeze("scoring", freeze.scoring_files(), MANIFEST, args.repair)
        scoring.build()
    return 0


if __name__ == "__main__":
    sys.exit(main())
