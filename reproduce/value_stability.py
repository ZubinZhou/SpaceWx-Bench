"""Account for every changed table field after the D2 parameter replay.

Run with SOURCE/experiments/refresh, full-materials/companions/refresh/results,
the observation run, and a fresh JSON output. No provider data are copied.
"""

import argparse
from collections import Counter
import csv
import hashlib
import json
import math
from pathlib import Path

import numpy as np


def need(ok, detail):
    if not ok:
        raise ValueError(detail)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def doc(p):
    return json.loads(p.read_bytes())


def signs(a, b):
    return (a < 0) != (b < 0) or (a > 0) != (b > 0)


def stress(folder):
    data = folder / "resilience"
    spec = doc(data / "resilience.json")
    methods = spec["methods"]
    with np.load(data / "resilience.npz", allow_pickle=False) as src:
        loss, n = src["loss"], src["n"]
    # Replicate the separate support calculations with explicit donor sums.
    partial = []
    for a, b in [(1, 11), (11, 23), (1, 23)]:
        total = np.zeros_like(loss[:, :, 0])
        for k in range(a, b):
            total += loss[:, :, k]
        partial.append(total / (b - a))
    pair = np.concatenate([loss, np.stack(partial, axis=2)], axis=2)
    return n, pair[:, :, :, methods.index("flags")], pair[:, :, :, methods.index("old")]


def audit(source, reference, run):
    tables = run / "summary/tables"
    expected = doc(source / "freeze.json")["expected"]
    need(len(expected) == 39, "Version mismatch")
    need({f.relative_to(tables).as_posix() for f in tables.glob("*/*") if f.is_file()}
         == set(expected), "Files")
    base = stress(source / "data")
    actual = stress(run / "data")
    masks = ["actual", *map(str, range(1975, 1997)), "1975-1984", "1985-1996", "1975-1996"]
    changes, shift, counts, sign, coverage = {}, {}, Counter(), Counter(), Counter()
    zeroes, flags = [], []
    active = ("annual", "blocks")
    for path, digest in sorted(expected.items()):
        before, after = reference / path, tables / path
        need(sha(before) == digest, path)
        counts["files"] += 1
        counts["exact"] += int(sha(after) == digest)
        if not path.endswith(".csv"):
            continue
        freq, maximum = Counter(), {}
        with before.open(encoding="ascii", newline="") as a, after.open(encoding="ascii", newline="") as b:
            x, y = (csv.DictReader(f, strict=True) for f in (a, b))
            need(x.fieldnames == y.fieldnames, path)
            for i, (old, new) in enumerate(zip(x, y, strict=True), start=2):
                counts["rows"] += 1
                need(old.keys() == new.keys() and None not in old, (path, i))
                if old == new:
                    continue
                counts["changed_rows"] += 1
                added = []
                for key, value in old.items():
                    if new[key] == value:
                        continue
                    freq[key] += 1
                    if "" in (value, new[key]):
                        need(value == "" and new[key] == "0", (i, key))
                        added.append(key)
                        continue
                    v, w = float(value), float(new[key])
                    need(math.isfinite(v) and math.isfinite(w), (path, i, key))
                    if signs(v, w):
                        sign[key] += 1
                    maximum[key] = max(maximum.get(key, 0), abs(w - v))
                if any(old.get(k) != new.get(k) for k in active) or added:
                    need(path == "resilience/changes.csv" and old["first"] == "flags" and
                         old["second"] == "old" and old["task"] in ("Dst", "Kp"), i)
                    year = list(map(int, old["period"].split("-")))
                    period = slice(year[0] - 1997, year[-1] - 1996)
                    j = masks.index(old["mask"])
                    h = ["Dst", "Kp"].index(old["task"])
                    maxima = []
                    for (n, u, v), r in [(base, old), (actual, new)]:
                        a1, b1 = u[period, :, j, h], v[period, :, j, h]
                        blocks = a1 - b1
                        # Keep the block order even on platforms using pairwise axis reductions.
                        annual = sum(a1.T) - sum(b1.T)
                        need(np.count_nonzero(abs(blocks) > 1e-13) == int(r["blocks"]) and
                             np.count_nonzero(abs(annual) > 1e-13) == int(r["annual"]), (i, r))
                        keep = n[period] > 0
                        rmse = [np.sqrt(m[keep] / n[period][keep]) for m in (a1, b1)]
                        maxima.append(float(np.max(abs(rmse[0] - rmse[1]))))
                    if added:
                        need(added == ["low", "high"] and old["delta"] == new["delta"] == "0"
                             and len(year) == 1 and maxima[0] == 0, i)
                        zeroes.append(dict(line=i, year=year[0], mask=old["mask"], task=old["task"],
                                           blocks=int(new["blocks"]), annual=int(new["annual"]),
                                           original_interval=None, reissued_interval=[0, 0],
                                           max_block_rmse_gap=maxima[1]))
                        coverage[old["period"] + "/" + old["task"]] += 1
                if old.get("violations") != new.get("violations"):
                    need(path == "diagnostics/projection.csv", path)
                    flags.append(dict(line=i, period=old["period"], learner=old["learner"],
                                      view=old["view"], before=int(old["violations"]),
                                      after=int(new["violations"])))
        changes[path] = dict(freq)
        shift[path] = maximum
    need(counts["rows"] == 313012, counts)
    return dict(program=sha(Path(__file__)), frozen=sha(source / "freeze.json"),
                counts=dict(counts), changed_fields=changes, maxima=shift,
                zero_or_sign_changes_among_present=dict(sign), changed_projection_counts=flags,
                added_intervals=zeroes, by_year_task=dict(coverage),
                max_gap={k: max((r["max_block_rmse_gap"] for r in zeroes if r["task"] == k),
                                default=0) for k in ("Dst", "Kp")})


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("source", "reference", "run", "out"):
        p.add_argument(name, type=Path)
    a = p.parse_args()
    results = audit(a.source, a.reference, a.run)
    with a.out.open("x", encoding="ascii", newline="\n") as f:
        f.write(json.dumps(results, sort_keys=True, indent=2, allow_nan=False) + "\n")
    for k in ("counts", "zero_or_sign_changes_among_present", "by_year_task", "max_gap"):
        print(k, results[k])
