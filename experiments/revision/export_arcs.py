"""Derive the D3 test-orbit end constraints independently of the speed and forecast arrays."""

import argparse
import csv
from pathlib import Path
import sys

root = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(root / "reproduce"))
from prepare_folds import build, spacecraft, CORE, utc, require, digest


def export(cache, out):
    spacecraft.validate(CORE, cache)
    with out.open("x", encoding="utf8", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["task", "orbit", "start_utc", "end_utc"])
        for task, n in [("psp", 11), ("solo", 6)]:
            _, _, all_arcs = build.orbit_data(cache, task)
            test = [r for r in all_arcs if r["role"] == "test"]
            require(len(test) == n, "Orbit count")
            for r in test:
                w.writerow([task, r["id"], utc(r["start"].value), utc(r["end"].value)])
    print(digest(out))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("spacecraft", type=Path)
    p.add_argument("out", type=Path)
    args = p.parse_args()
    export(args.spacecraft, args.out)
