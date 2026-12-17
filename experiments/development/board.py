"""Reproduce both reference systems. Run from the repository or extracted starter."""

from pathlib import Path
import argparse, sys, csv
import numpy as np
from report import export

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from spacewx import load_dataset
from spacewx.selection import develop


def constant(train):
    mean = float(train.weight @ train.y)
    return lambda part: np.full(len(part), mean)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--local", type=Path, default=Path("local"))
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--offline", action="store_true", help="D4, D5, D6 and KP only")
    args = parser.parse_args()
    args.out.mkdir(parents=True)
    tasks = ([] if args.offline else ["D1", "D2", "D3"]) + ["D4", "D5", "D6", "KP"]
    for task in tasks:
        ds = load_dataset(task, args.local / task if task in ("D1", "D2", "D3") else None)
        for method, models in [("ridge", None), ("mean", {"mean": constant})]:
            develop(ds, args.out / method / task, models)
            print(task, method, flush=True)
    summary = args.out / "summary"
    summary.mkdir()
    data = [export(args.out / method, tasks, method) for method in ("ridge", "mean")]
    if [dict(r, choice="", validation_loss=0) for r in data[0][0]] != [
        dict(r, choice="", validation_loss=0) for r in data[1][0]
    ]:
        raise ValueError("Different splits")
    if [dict(r, method="", loss=0) for r in data[0][1]] != [
        dict(r, method="", loss=0) for r in data[1][1]
    ]:
        raise ValueError("Different panels")
    for name, rows in [("manifest", data[0][0]), ("reference", data[0][1] + data[1][1])]:
        with (summary / (name + ".csv")).open("x", encoding="utf8", newline="") as stream:
            w = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator="\n")
            w.writeheader()
            w.writerows(rows)


if __name__ == "__main__":
    main()
