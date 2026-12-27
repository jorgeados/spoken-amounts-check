"""The command line of the project. `python -m speechunits` lists the commands.

demo      run all of step 1 on invented data and build a page that says so
files     fetch the released files after a typed yes, and check that the program can read them. It scores nothing
step1     the same, and then run step 1 on them. It starts with "--freeze" and the name of the size rule
show      build the page of the last step 1 run and open it
planted   check the scorer against the 150 planted pairs
compare   read two texts and label the second one against the other
repair    log a change to a frozen file, with a reason
"""

import argparse
import sys
import tempfile
import webbrowser
from datetime import date
from pathlib import Path

from . import config, datagate, freeze, invented, page, planted, render, run
from .quantity import Quantity, read
from .released import BadData
from .score import KEPT, SIZE_RULES, combine, label
from .source import load_systems

MAIN, OLDER = "voice-code-bench", "voice-code-bench-older-copy"
# What the paper says that the file with the true texts holds (arXiv 2608.28916, version 2).
PUBLISHED = {"recordings": 300, "values": 1482, "money": 75, "percentage": 50, "measurement": 61}


def _step1_folder() -> Path:
    return config.runs_home() / "step1"


def _released_inputs(with_older_copy: bool) -> run.Inputs:
    """The released files. They must be complete and unchanged, or this run is not about released transcripts."""
    home = config.data_home()
    wanted = [s for s in datagate.sources() if with_older_copy or s.name != OLDER]
    datagate.fetch(wanted, home)
    folders = {s.name: s.folder(home) for s in wanted}
    listed = {Path(file.path).stem for source in wanted for file in source.files}
    systems = tuple(system for system in load_systems() if system.id in listed)
    baselines = [folders[MAIN] / "baselines/predictions", folders[MAIN] / "baselines/paper_predictions"]
    baselines += [folders[OLDER] / "baselines/predictions"] if with_older_copy else []
    return run.Inputs("VoiceCodeBench", folders[MAIN] / "data/metadata.jsonl", tuple(baselines), systems,
                      invented=False, published=PUBLISHED)


def _open(path: Path, wanted: bool) -> None:
    print(f"page              {path}")
    if wanted:
        webbrowser.open(path.resolve().as_uri())


def demo(args: argparse.Namespace) -> None:
    print("INVENTED DATA: nobody said these sentences, and the numbers below are no result.")
    out = args.out or config.runs_home() / "demo" / "page.html"
    out.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as folder:
        data = invented.write(Path(folder) / "data")
        settings = config.load()
        results = run.step1(data.inputs, Path(folder) / "run", settings.size_rule, invented.DEMO_DAY,
                            known_reasons=data.reasons[settings.size_rule])
        page.build(results, out, settings)
    _open(out, args.open)


def files(args: argparse.Namespace) -> None:
    run.check_files(_released_inputs(not args.without_older_copy), _step1_folder())
    print("The program can read the files. No transcript was scored, and none was shown.")


def _confirm_freeze(wanted: str | None, size_rule: str) -> None:
    """The freeze cannot be taken back in silence. So nobody starts it by accident, or with the wrong size rule."""
    if not (_step1_folder() / run.FROZEN).exists() and wanted != size_rule:
        raise run.Stop(f"Nothing is frozen yet. This run would freeze the rules with the size rule {size_rule} (set in "
                       "experiment.toml), and then score the released transcripts. A later change leaves a trace on "
                       f"the page. If this is what you want: python -m speechunits step1 --freeze {size_rule}")


def step1(args: argparse.Namespace) -> None:
    settings = config.load()
    _confirm_freeze(args.freeze, settings.size_rule)
    inputs = _released_inputs(not args.without_older_copy)
    results = run.step1(inputs, _step1_folder(), settings.size_rule, date.today())
    _open(page.build(results, _step1_folder() / "page.html", settings), args.open)


def show(args: argparse.Namespace) -> None:
    results = _step1_folder() / run.RESULTS
    if not results.exists():
        raise run.Stop("Step 1 has not run, so there is no result to show. For a page with invented data: "
                       "python -m speechunits demo --open")
    chosen = {"company_names": args.company_names} if args.company_names else None
    _open(page.build(results, _step1_folder() / "page.html", config.load(overrides=chosen)), not args.no_open)


def planted_pairs(args: argparse.Namespace) -> None:
    results = {rule: planted.run(rule) for rule in SIZE_RULES}
    for rule, outcomes in results.items():
        for outcome in outcomes:
            if not outcome.right:
                print(f"{outcome.row['id']}: expected {outcome.row['label']}, got {outcome.got}")
        print(f"{rule:13} {sum(o.right for o in outcomes)} of {len(outcomes)} invented pairs right (at least "
              f"{planted.MIN_RIGHT}), {planted.hidden_errors(outcomes)} silent errors hidden (0 allowed)")
    if not all(planted.accepted(outcomes) for outcomes in results.values()):
        raise run.Stop("The scorer does not pass.")


def _describe(quantity: Quantity) -> str:
    return f"{quantity.value:g} {quantity.unit.name} ({quantity.kind})"


def compare(args: argparse.Namespace) -> None:
    true, written = read(args.said), read(args.written)
    print(f"said     {', '.join(map(_describe, true)) or 'no quantity'}")
    print(f"written  {', '.join(map(_describe, written)) or 'no quantity'}")
    if not true:
        raise run.Stop("There is no quantity in the text that was said, so there is nothing to compare.")
    found = [*written, *[None] * len(true)]
    for rule in SIZE_RULES:
        result = combine([label(t, f, rule) for t, f in zip(true, found, strict=False)])
        detail = result.reason or ("" if result.name == KEPT else render.factor(result.factor))
        print(f"label    {result.name}{f', {detail}' if detail else ''} (size rule {rule})")


def repair(args: argparse.Namespace) -> None:
    folder = _step1_folder()
    if not (folder / run.FROZEN).exists():
        raise run.Stop("Nothing is frozen yet, so there is no repair to log.")
    late = (folder / run.RESULTS).exists()
    changed = freeze.log_repair(folder / run.FROZEN, freeze.rule_files(), config.load().size_rule, args.why,
                                date.today(), after_results=late)
    print(f"logged: {', '.join(changed)}" + (". The page will say that this came after the results" if late else ""))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="speechunits", description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(required=True, metavar="command")
    p = commands.add_parser("demo", help="run step 1 on invented data")
    p.add_argument("--out", type=Path, help="where the page goes")
    p.add_argument("--open", action="store_true", help="open the page in the browser")
    p.set_defaults(run=demo)
    for name, action, text in (("files", files, "fetch the released files and check them, without scoring"),
                               ("step1", step1, "fetch the released files and run step 1")):
        p = commands.add_parser(name, help=text)
        p.add_argument("--without-older-copy", action="store_true", help="25 systems, if the older copy is gone")
        p.set_defaults(run=action)
    p.add_argument("--freeze", choices=SIZE_RULES, help="needed once: freeze the rules with this size rule")
    p.add_argument("--open", action="store_true", help="open the page in the browser")
    p = commands.add_parser("show", help="build the page of the last step 1 run and open it")
    p.add_argument("--company-names", choices=config.OPTIONS["company_names"], help="another option for this page only")
    p.add_argument("--no-open", action="store_true", help="only build the page")
    p.set_defaults(run=show)
    p = commands.add_parser("planted", help="check the scorer against the planted pairs")
    p.set_defaults(run=planted_pairs)
    p = commands.add_parser("compare", help='for example: compare "fifteen bar" "50 bar"')
    p.add_argument("said")
    p.add_argument("written")
    p.set_defaults(run=compare)
    p = commands.add_parser("repair", help="log a change to a frozen file")
    p.add_argument("why")
    p.set_defaults(run=repair)
    args = parser.parse_args(argv)
    try:
        args.run(args)
    except (run.Stop, BadData, datagate.Refused, freeze.Changed) as reason:
        print(f"STOPPED: {reason}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
