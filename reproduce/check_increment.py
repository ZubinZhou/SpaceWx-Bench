"""Reconstruct publication effects independently from the wide archive table.

Only NumPy is required. The alternate reader uses integer Kp thirds or whole
percents and disjoint sets of messages. No submission code is imported.
"""

import argparse
from collections import Counter
import csv
from datetime import datetime, timedelta
from functools import lru_cache
from hashlib import sha256
import json
from math import isclose
from pathlib import Path
import numpy as np


ROOT = Path(__file__).resolve().parents[1]
EXP = ROOT / "experiments"
MESSAGES = "434f21c5cb2a3c648c80f9a054fa2591671dde2f590a42666ed8888d7f5a273e"
PRE = "274a75523ebfa0d23648176ff6774bd5ed112abcb09a4bcffa38871efe96acec"
CLOCKS = {"header": 0, "modified_5": 5, "wmo_0": 0, "wmo_1": 1, "wmo_5": 5, "wmo_60": 60}
EDGES = [(0, 1), (1, 2), (2, 3), (0, 3)]
CONTRASTS = {
    "total": "DA",
    "late": "BA",
    "scheduled": "DB",
    "scheduled_first": "CA",
    "late_last": "DC",
}


def need(q, why):
    if not q:
        raise ValueError(why)


@lru_cache(maxsize=16)
def read(path):
    with path.open(encoding="utf8", newline="") as f:
        return list(csv.DictReader(f, strict=True))


def stamps(t):
    return t.isoformat() + "Z"


def load():
    p = EXP / "vintages/messages.csv"
    need(sha256(p.read_bytes()).hexdigest() == MESSAGES, "Versions")
    index = {}
    for row in read(p):
        if row["status"] in ["chosen", "retained"]:
            k = (row["archive"], row["scheduled_utc"])
            need(k not in index, "Multiple versions")
            index[k] = row
    need(len(index) == 4221, "Message assignment")
    return index


def choices(info, index):
    task, year, clock = (info[k] for k in ("task", "period", "clock"))
    kp = task == "D4"
    source = "iem" if clock.startswith("wmo") else "ncei"
    delay = timedelta(minutes=CLOCKS[clock])
    start, stop, n = (2023, 2026, 1096) if year == "2023-25" else (2026, 2027, 273)
    day = datetime(start, 1, 1)
    blocks = []
    targets = []
    headers = []
    paths = {e: [] for e in EDGES}
    size = 3 if kp else 100
    for i in range(n):
        t = day + timedelta(days=i)
        block = (t.year - start) * 14 + (t.timetuple().tm_yday - 1) // 28
        slots = [t - timedelta(hours=47.5 - 12 * k) for k in range(4)]
        ds = [stamps(x + delay) for x in slots]
        r = []
        for j, s in enumerate(slots):
            row = index.get((source, stamps(s)))
            if row is not None:
                when = row["issued_utc"]
                if clock != "header":
                    when = max(when, row["stamp_utc"])
                r.append((j, when, row))
        # Set P has the ordinary earlier prefix, Q has late additions,
        # R contains newly scheduled messages that can enter at the later deadline.
        for old, new in EDGES:
            p = {k for k, a, _ in r if k <= old and a <= ds[old]}
            q = {k for k, a, _ in r if k <= old and ds[old] < a <= ds[new]}
            z = {k for k, a, _ in r if old < k <= new and a <= ds[new]}
            winner = [max(v, default=-1) for v in (p, p | q, p | z, p | q | z)]
            for hour in range(0, 24, 3 if kp else 24):
                col = f"kp{hour:02d}" if kp else "r3"
                values = {-1: 6 if kp else 5}
                for k, _, row in r:
                    values[k] = int(row[("d2_" if k <= 1 else "d1_") + col])
                paths[old, new].append([(k, values[k]) for k in winner])
        for hour in range(0, 24, 3 if kp else 24):
            blocks.append(block)
            targets.append(stamps(t + timedelta(hours=hour)))
            headers.append(ds)
    need(len(targets) == info["targets"] and t.year < stop, "Panel size")
    for (i, j), path in paths.items():
        h = sha256()
        for t, ds, row in zip(targets, headers, path, strict=True):
            fields = [t, ds[i], ds[j]] + [str(k) + "/" + float(v / size).hex() for k, v in row]
            h.update((" ".join(fields) + "\n").encode())
        need(info["routes"][f"{i}-{j}"] == h.hexdigest(), "Forecast key or value")
    return targets, np.asarray(blocks), paths


def truth(keys, task, period):
    if task == "D4":
        base = EXP / "kp" / ("data-2026" if period == "2026" else "data")
        y = {r["target_utc"]: int(r["kp_thirds"]) for r in read(base / "observations.csv")}
    else:
        y = {r["target_utc"]: 100 * int(r["flux"]) for r in read(EXP / "flare/data/days.csv")}
    return np.array([y[t] for t in keys])


@lru_cache(maxsize=4)
def weights(task, period):
    rng = np.random.default_rng({"D4": 140326, "D5": 141201}[task])
    return np.hstack(
        [
            rng.multinomial(m, np.ones(m) / m, size=10000)
            for m in ([10] if period == "2026" else [14] * 3)
        ]
    )


def estimates(task, period, path, blocks, y):
    r = np.asarray(path)
    sources, v = r[:, :, 0], r[:, :, 1]
    kp = task == "D4"
    loss = np.abs(v - y[:, None]) ** (1 if kp else 2)
    scale = 3 if kp else 10000
    state = y >= (15 if kp else 100)
    fired = (v >= (15 if kp else 10)).astype(int)
    overlap = ((sources[:, 0] != sources[:, 1]) & (sources[:, 1] != sources[:, 3])).sum()
    mult = weights(task, period)
    counts = np.bincount(blocks)
    n = len(y)
    den = mult @ counts
    for name, (a, b) in CONTRASTS.items():
        i, j = map("ABCD".index, (a, b))
        diff = loss[:, i] - loss[:, j]
        acted = fired[:, i] - fired[:, j]
        changed = v[:, i] != v[:, j]
        nonzero = np.unique(blocks[changed]).size
        d = dict(
            left=a,
            right=b,
            n=n,
            simultaneous=overlap,
            switched=(sources[:, i] != sources[:, j]).sum(),
            changed=changed.sum(),
            better=(diff < 0).sum(),
            neutral=(diff == 0).sum(),
            worse=(diff > 0).sum(),
            hits_delta=acted[state].sum(),
            false_delta=acted[~state].sum(),
            left_loss=loss[:, i].mean() / scale,
            right_loss=loss[:, j].mean() / scale,
            delta=diff.mean() / scale,
            active_blocks=nonzero,
            low=None,
            high=None,
            delete_min=None,
            delete_max=None,
        )
        if nonzero >= 2:
            sums = np.bincount(blocks, diff).astype(np.int64)
            low, high = np.percentile((mult @ sums) / den / scale, [2.5, 97.5])
            delete = (int(diff.sum()) - sums) / (n - counts) / scale
            d.update(low=low, high=high, delete_min=delete.min(), delete_max=delete.max())
        yield name, d


def original(root, task, period, clock, old, new):
    def one(name, **keys):
        values = [
            row
            for row in read(root / (name + ".csv"))
            if all(row[k] == str(v) for k, v in keys.items())
            and row["new"] == str(new)
            and row["old"] == str(old)
        ]
        need(len(values) == 1, "Non-unique anchor")
        return values[0]

    if task == "D5":
        return one("flare/changes", period=period, clock=clock, backup="0.05")
    group = "kp" if period == "2023-25" else "kp-2026"
    if clock == "modified_5":
        if old != 2:
            return None
        return one(
            group + "/updates",
            mode="archive_plus5min",
            subset="all",
            unit="bin",
            comparison="complete",
        )
    if clock == "wmo_1":
        return one("wait/complete", phase=group, minutes=1, subset="all")
    code = {"wmo_0": "wmo", "wmo_5": "wmo_5m", "wmo_60": "wmo_1h", "header": "ncei"}[clock]
    return one("wire/updates", phase=group, mode=code, cohort="complete")


def audit(study, reference):
    blob = (study / "before-labels.json").read_bytes()
    need(sha256(blob).hexdigest() == PRE, "Different seal")
    meta = json.loads(blob)
    data = read(study / "effects.csv")
    fields = "task period clock old new effect".split()
    scores = {tuple(r.pop(k) for k in fields): r for r in data}
    need(len(data) == len(scores) == 480, "Repeated contrast")
    version = load()
    checks = Counter()
    largest = 0.0

    def compare(d, r, kind):
        nonlocal largest
        for k, v in d.items():
            if v is None or isinstance(v, str):
                need(r[k] == (v or ""), "String mismatch " + k)
            elif isinstance(v, (int, np.integer)):
                need(r[k] == str(v), "Count discrepancy " + k)
            else:
                err = abs(float(r[k]) - v)
                need(
                    isclose(float(r[k]), v, abs_tol=2e-12, rel_tol=8e-12),
                    f"Mismatch {k} {v} {r[k]}",
                )
                largest = max(largest, float(err))
            checks[kind] += 1

    for info in meta["panels"]:
        t, y, c = tuple(info[k] for k in fields[:3])
        keys, blocks, records = choices(info, version)
        observed = truth(keys, t, y)
        for (i, j), path in records.items():
            checks["decisions"] += 4 * len(path)
            for term, d in estimates(t, y, path, blocks, observed):
                r = scores.pop((t, y, c, str(i), str(j), term))
                need(r.keys() == d.keys(), "Field set")
                compare(d, r, "fields")
                if term == "total":
                    prev = original(reference / "outputs", t, y, c, i, j)
                    if prev:
                        compare(
                            {k: d[k] for k in ("n", "changed", "delta", "low", "high")},
                            prev,
                            "anchors",
                        )
                        checks["old_contrasts"] += 1
    need(
        not scores and checks["old_contrasts"] == 90 and checks["decisions"] == meta["decisions"],
        "Unexpected checks",
    )
    return dict(status="passed", rows=len(data), **checks, maximum_absolute_difference=largest)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--study", required=True, type=Path)
    p.add_argument("--reference", required=True, type=Path)
    p.add_argument("--out", required=True, type=Path)
    a = p.parse_args()
    result = audit(a.study, a.reference)
    with a.out.open("x", encoding="utf8", newline="\n") as f:
        json.dump(result, f, indent=2)
        f.write("\n")
    print(result)
