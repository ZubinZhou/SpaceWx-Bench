"""Read bundled D4 panels with Python's standard library. No network or fitting."""

import argparse
import csv
from hashlib import sha256
import json
import math
from pathlib import Path

HERE = Path(__file__).resolve().parent


def calculate(folder, manifest, ratio):
    for name, h in json.loads(manifest.read_bytes()).items():
        if sha256((folder / name).read_bytes()).hexdigest() != h:
            raise ValueError("Digest mismatch for " + name)

    def load(name):
        with (folder / name).open(encoding="ascii", newline="") as f:
            yield from csv.DictReader(f)

    updates = load("updates.csv")
    paired, complete = [], []
    for label in load("observations.csv"):
        y = int(label["kp_thirds"])
        vintages = [next(updates) for _ in range(4)]
        if any(
            v["target_utc"] != label["target_utc"] or int(v["cycle"]) != i
            for i, v in enumerate(vintages)
        ):
            raise ValueError("Wrong schedule")
        service = []
        for slot in (2, 3):
            time = vintages[slot]["scheduled_utc"]
            eligible = [
                r for r in vintages[: slot + 1] if r["issued_utc"] and r["issued_utc"] <= time
            ]
            service.append(int(eligible[-1]["kp_thirds"]) if eligible else 6)
        complete.append((y, *service))
        if all(r["issued_utc"] and r["issued_utc"] <= r["scheduled_utc"] for r in vintages[2:]):
            paired.append((y, *service))
    if next(updates, None) is not None:
        raise ValueError("Extra updates")
    for name, data in [("paired", paired), ("complete", complete)]:
        n = len(data)
        err = sum(abs(b - y) - abs(a - y) for y, a, b in data) / (3 * n)
        alerts = [(y >= 15, a >= 15, b >= 15) for y, a, b in data]
        false = sum((b - a) for y, a, b in alerts if not y)
        misses = sum((a - b) for y, a, b in alerts if y)
        yield dict(
            support=name,
            n=n,
            mae_change=err,
            miss_change=misses,
            false_change=false,
            cost_change_per_bin=(misses * ratio + false) / n,
        )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument(
        "--miss-cost",
        type=float,
        default=1.0,
        help="Cost of a missed bin in units of one false alarm",
    )
    p.add_argument("--json", action="store_true")
    a = p.parse_args()
    if not math.isfinite(a.miss_cost) or not 0 <= a.miss_cost <= 1.0e12:
        p.error("Choose a finite miss cost between 0 and 1e12")
    data = {}
    for label, folder, lock in [
        ("2023-25", "data", "panel.json"),
        ("2026-Q1-Q3", "data-2026", "later.json"),
    ]:
        data[label] = list(calculate(HERE / folder, HERE / lock, a.miss_cost))
    if a.json:
        print(json.dumps(data, indent=2))
    else:
        print("Kp at least 5. Last minus penultimate update. Negative cost favors updating.")
        print(f"False-alarm cost 1, miss cost {a.miss_cost:g}. Each row counts 3 h target bins.")
        print("Period      Support       N   Delta MAE   Misses   False alarms   Delta cost/bin")
        for label, results in data.items():
            for row in results:
                print(
                    f"{label:11} {row['support']:9} {row['n']:5} {row['mae_change']:+11.5f}"
                    f" {row['miss_change']:+8d} {row['false_change']:+14d} {row['cost_change_per_bin']:+16.6f}"
                )
        print(
            "Paired requires both on-time headers. Complete carries the last same-target value, then Kp=2."
        )
        print(
            "These are historical point estimates. See the interval and archive-gap analyses before interpretation."
        )
