"""Test a separate, parameter-free D2 entrant and a second implementation of its score.

Run on the pinned 2012–2026 archive bytes. Do not publish private predictions.
This example deliberately ignores some available information. Use it to check
the API, never to choose a scientific reference or make a skill claim.
"""
import argparse
import csv
from datetime import datetime, timedelta
import hashlib
import json
import math
from pathlib import Path
import re
import sys

import numpy as np


def check(ok, msg):
    if not ok:
        raise ValueError(msg)


def contestant(year, view, offered, x, y):
    # No reference imports or saved predictions. No estimation or validation.
    check(x.shape[1:] == offered.shape == (5, 72) and y.shape == (len(x), 4), "Training API")
    check(np.isnan(x[:, ~offered]).all() and np.isfinite(y).all(), "Training mask")
    h = np.flatnonzero(offered[0])[-1]
    v = np.flatnonzero(offered[1])[-1]
    def point(a):
        check(a.shape == offered.shape and np.isnan(a[~offered]).all(), "Inference mask")
        day = a[0, h-23:h+1]
        check(np.isfinite(day).all(), "Expected complete Dst")
        # Dst halfway to its daily mean. A constant Kp=2 if V is unavailable,
        # else a bounded speed proxy with 400 km/s mapped to 2.
        speed = a[1, v]
        kp = min(9., max(0., speed/200)) if np.isfinite(speed) else 2.
        return [(day[-1] + day.mean())/2, kp, 0., float(day.min() <= -50)]
    return point


def check_entry(year, name, array, forecasts, directory):
    # No benchmark parsing, label generation, view or scoring code below.
    jan = datetime(year, 1, 1)
    old, new = (24, 24) if name == "all" else (int(name[1:3]), int(name[1:3]))
    if "_" in name:
        check(re.fullmatch(r"h\d\d_\d\d[DWB]", name), "Unexpected view")
        new = int(name[4:6])
    last_d = old if name.endswith("W") else new
    last_w = old if name.endswith("D") else new
    def fmt(t):
        return t.strftime("%Y-%m-%dT%H:%M:%SZ")
    count = (datetime(2026, 10, 1) if year == 2026 else datetime(year+1, 1, 1)) - jan
    checks = [[], [], [], []]
    used_default = 0
    with forecasts.open(encoding="ascii") as f:
        r = csv.DictReader(f)
        for i in range(72, count.days * 24, 3):
            row = next(r)
            expected = [name, fmt(jan+timedelta(hours=i)), fmt(jan+timedelta(hours=i-new)),
                        fmt(jan+timedelta(hours=i-new-2)), f"{year-1}-12-05T00:00:00Z"]
            check(list(row.values())[:5] == expected, "Wrong key")
            a = i-last_d-2
            ds = [array[j][0] for j in range(a-23, a+1)]
            speed = array[i-last_w-2][1]
            used_default += int(speed == 9999)
            targets = [array[j][0] <= -50 for j in range(i-48, i)]
            hit = any(targets[k] and not any(targets[k-24:k]) for k in range(24, 48))
            truth = [array[i][0], round(array[i][2]*3/10)/3, int(hit), int(any(targets[24:]))]
            pred = [(sum(ds)+24*ds[-1])/48, 2 if speed == 9999 else max(0, min(9, speed*.005)),
                    0, int(any(d <= -50 for d in ds))]
            for j, x in enumerate(list(row.values())[5:]):
                check(abs(pred[j]-float(x)) <= 1e-12, "View access")
                checks[j].append((pred[j] - truth[j])**2)
        check(next(r, None) is None, "Unexpected key")
    n = len(checks[0])
    ref = json.loads((directory/"report.json").read_bytes())
    check(ref["submission"] == hashlib.sha256(forecasts.read_bytes()).hexdigest() and ref["rows"] == n
          and ref["nesting_violations"] == 0, "Score receipt")
    tasks = ("Dst", "Kp", "entry", "occupancy")
    with (directory/"scores.csv").open(encoding="ascii") as f:
        rows = list(csv.DictReader(f))
    expected = {(u, b, str(a)) for u in tasks for b in ("linear", "tree", "attention") for a in (28, 56)}
    check(len(rows) == 24 and {(r["task"], r["comparator"], r["span"]) for r in rows} == expected,
          "Score roster")
    worst = 0.
    for r in rows:
        j = tasks.index(r["task"])
        value = math.fsum(checks[j])/n
        if j < 2:
            value = math.sqrt(value)
        worst = max(worst, abs(value - float(r["score"])))
        check(abs(float(r["score"])-float(r["baseline"])-float(r["delta"])) < 1e-8, "Reference")
    check(worst < 1e-8, "Independent score")
    return dict(view=name, year=year, n=n, fallback=used_default, submission=ref["submission"],
                scores=ref["scores"], error=worst)


def inspect(cache, year):
    # Key by hour relative to Jan 1, including negative offsets in December.
    result = {}
    for y in (year-1, year):
        path = cache/("omni2_2026_Jan-Sep.dat" if y == 2026 else f"omni2_{y}.dat")
        for line in path.read_bytes().splitlines():
            x = line.split()
            dt = datetime(int(x[0]), 1, 1) + timedelta(days=int(x[1])-1, hours=int(x[2]))
            index = (dt-datetime(year, 1, 1)) // timedelta(hours=1)
            check(index not in result, "Time collision")
            result[index] = int(x[40]), float(x[24]), int(x[38])
    return result


def run(root, cache, out):
    sys.path.insert(0, str(root/"experiments"/"refresh"))
    import entrant
    from threadpoolctl import threadpool_limits
    out.mkdir(parents=True, exist_ok=False)
    years = (2024, 2025, 2026)
    records = []
    check(len(entrant.NAMES) == len(set(entrant.NAMES)) == 13, "Incomplete views")
    with threadpool_limits(limits=1):
        for year in years:
            for name in entrant.NAMES:
                f = out / f"{year}_{name}.csv"
                entrant.predict(cache, year, name, f, contestant)
        for year in years:
            raw = inspect(cache, year)
            for name in entrant.NAMES:
                f = out / f"{year}_{name}.csv"
                path = f.with_suffix("")
                entrant.grade(cache, year, name, f, path)
                records.append(check_entry(year, name, raw, f, path))
    report = dict(entrant=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                  rows=sum(x["n"] for x in records), scored=len(records)*24, tests=records)
    with (out/"independent.json").open("x", encoding="ascii", newline="\n") as f:
        f.write(json.dumps(report, sort_keys=True, indent=2)+"\n")
    print("Checked", report["rows"], "predictions and", report["scored"], "scores")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("cache", type=Path)
    cli.add_argument("out", type=Path)
    cli.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    args = cli.parse_args()
    run(args.root, args.cache, args.out)
