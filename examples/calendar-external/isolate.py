"""Optional file-level check: no scoring files, then bad scoring files and changed future features."""
from pathlib import Path
import argparse
import csv
import json
import shutil
import tempfile

from submit import TASKS, LAGS, check, read, schedule, generate


def mutate(path, destination, task, cutoff):
    channel = TASKS[task][-1]
    fields = [channel] if task == "dst-grid" else [f"{channel}_t_minus_{i}" for i in LAGS]
    with destination.open("x", encoding="utf-8", newline="") as out:
        writer = None
        for row in read(path):
            if writer is None:
                writer = csv.DictWriter(out, fieldnames=list(row), lineterminator="\n")
                writer.writeheader()
            if row["issue_utc"] > cutoff:
                for f in fields:
                    row[f] = "123456"
            writer.writerow(row)


def verify(args, temp):
    results = []
    features, altered = temp/"clean", temp/"altered"
    base, test = temp/"first", temp/"second"
    base.mkdir()
    test.mkdir()
    for task, (_, n, name, _) in TASKS.items():
        rows, _ = schedule(args.root, task)
        split = n // 2
        cutoff = rows[split - 1]["issue_utc"]
        for folder in (features, altered):
            (folder/name).parent.mkdir(parents=True, exist_ok=True)
            if task == "dst-grid":
                warmup = Path(name).with_name("features_warmup.csv")
                shutil.copyfile(args.run/warmup, folder/warmup)
        shutil.copyfile(args.run/name, features/name)
        mutate(args.run/name, altered/name, task, cutoff)
        # Include invalid files at the original score-data locations in the second run.
        for scoring in ("input-grid/d1/ledger.csv", "input-grid/d3/ledger.csv",
                        "dst-grid/inputs/grid.csv", "dst-grid/inputs/hourly.csv"):
            (altered/scoring).parent.mkdir(parents=True, exist_ok=True)
            (altered/scoring).write_bytes(b"\xffinvalid verification data\n")
        generate(args.root, features, task, base)
        generate(args.root, altered, task, test)
        filename = task + ".csv"
        check((base/filename).read_bytes() == (args.submissions/filename).read_bytes(),
              "The feature-only result differed from the full run")
        original = {r["issue_utc"]:r["prediction"] for r in read(base/filename)}
        changed = {r["issue_utc"]:r["prediction"] for r in read(test/filename)}
        equal = [original.get(r["issue_utc"]) == changed.get(r["issue_utc"]) for r in rows]
        check(all(equal[:split]), "Predictions changed before the intervention")
        check(not all(equal[split:]), "Future perturbation did not reach the model")
        results.append(dict(task=task, feature_only_identical=True,
                            unchanged_prefix=split, suffix=n-split,
                            changed_suffix=equal[split:].count(False)))
    return results


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[2])
    p.add_argument("--run", type=Path, required=True)
    p.add_argument("--submissions", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    args = p.parse_args()
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=args.out.parent) as temp:
        records = verify(args, Path(temp))
    with args.out.open("x", encoding="utf-8", newline="\n") as stream:
        json.dump(records, stream, indent=2)
        stream.write("\n")
    print("Passed", len(records), "feature visibility checks")
