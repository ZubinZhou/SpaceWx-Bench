"""Single offline entry point. Use --help on any subcommand."""

import argparse, csv
from pathlib import Path
from interface import prepare, example, report, replay, validate, need, load


def main(joint=False):
    parser = argparse.ArgumentParser(description=__doc__)
    subs = parser.add_subparsers(dest="action", required=True)
    for cmd in ["demo", "prepare", "example", "compare", "replay"]:
        p = subs.add_parser(cmd)
        p.add_argument("task", type=str.upper, choices=list(load))
        p.add_argument("--out", required=True, type=Path, help="new output directory")
        if cmd in ["example", "compare"]:
            p.add_argument("--data", required=True, type=Path, help="prepared folder")
        if cmd == "compare":
            p.add_argument("--predictions", type=Path, help="first id,p CSV")
            group = p.add_mutually_exclusive_group()
            group.add_argument("--against", type=Path, help="second id,p CSV")
            group.add_argument("--reference", help="named built-in opponent")
        if cmd == "replay":
            p.add_argument("--report", type=Path, required=True)
    a = parser.parse_args()
    cmd, t, out = a.action, a.task, a.out
    try:
        need(not out.exists(), "choose a new output directory")
        if cmd == "replay":
            return replay(t, a.report, out)
        if cmd == "prepare":
            return prepare(t, out)
        if cmd == "demo":
            data = out / "data"
            ids = prepare(t, data)
            example(t, data, out / "predictions")
            paths = [out / "predictions" / (n + ".csv") for n in ["entry", "other"]]
            for p in paths:
                validate(t, ids, p)
            report(t, paths, out / "report", joint=joint)
            replay(t, out / "report", out / "replay")
            return
        ids = prepare(t, a.data, verify=True)
        if cmd == "example":
            return example(t, a.data, out)
        need(
            a.predictions or not (a.against or a.reference),
            "supply --predictions first",
        )
        paths = [p for p in [a.predictions, a.against] if p]
        for p in paths:
            validate(t, ids, p)
        report(t, paths, out, a.reference, joint=joint)
    except (OSError, ValueError, KeyError, csv.Error) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
