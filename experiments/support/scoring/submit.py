"""A standalone participant. This script reads no verification or benchmark modules."""

import argparse
import csv
from datetime import date, timedelta
from pathlib import Path

INPUT = ("release", "hours", "asof", "reading", "previous", "previous_day")
OUTPUT = ("release", "hours", "asof", "point2", "no_prior2")


def issue(r):
    day = date.fromisoformat(r["release"])
    h = int(r["hours"])
    if h not in (21, 45, 69) or r["asof"] != day.isoformat() + "T23:00:00Z":
        raise ValueError("decision")
    x = int(r["reading"])
    z = x
    if r["previous"]:
        earlier = date.fromisoformat(r["previous_day"])
        if earlier != day - timedelta(days=(h + 3) // 24):
            raise ValueError("earlier day")
        z = int(r["previous"])
    elif r["previous_day"]:
        raise ValueError("unpaired prior")
    # Predict the current reading plus half the signed historical change.
    # The interface uses integer half-sfu for both output states.
    return (r["release"], h, r["asof"], 3 * x - z, 2 * x)


def main(inputs, output):
    with inputs.open(encoding="utf-8", newline="") as f:
        items = csv.DictReader(f, strict=True)
        if tuple(items.fieldnames) != INPUT:
            raise ValueError("predictor schema")
        points = [issue(r) for r in items]
    if not points or len(set(r[:2] for r in points)) != len(points):
        raise ValueError("keys")
    with output.open("x", encoding="utf-8", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(OUTPUT)
        w.writerows(points)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("inputs", type=Path)
    p.add_argument("output", type=Path)
    args = p.parse_args()
    main(args.inputs, args.output)
