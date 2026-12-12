"""Reconstruct eligible, issued, truth-available and paired counts for benchmark v1.1.0."""
import argparse
import csv
import hashlib
import io
import json
import math
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

EXPECTED_SHA256 = "6779fb5bef833f3ddf57a71226e58ca60dbd5e669eaa75fe116981f93524d79c"

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def check(value, msg):
    if not value:
        raise ValueError(msg)

def csv_rows(path):
    with path.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))

def clock(stamp):
    return datetime.fromisoformat(stamp.replace("Z", "+00:00")).astimezone(timezone.utc)

def registered(rows, i="issue_utc", t="target_utc"):
    keys = [(clock(row[i]), clock(row[t])) for row in rows]
    check(len(keys) == len(set(keys)) == len({issue for issue, _ in keys}), "Duplicate origin")
    return set(keys)

def count_support(kit, replay):
    original = json.loads((replay/"main.json").read_bytes())
    sources = [replay/"main.json", kit/"expected_table.json"]
    by_task = {}
    for task in ("c1", "c2", "c5-solo", "c5-psp"):
        roster = kit/"origins"/(task+".csv")
        sources.append(roster)
        issues = registered(csv_rows(roster))
        if task in ("c1", "c2"):
            path = replay/"r2/references"/(task+"_reference.npz")
            sources.append(path)
            truth, reference = set(), set()
            pairs = dict(issues)
            with np.load(path, allow_pickle=False) as packet:
                check(str(packet["task"]) == task, task)
                for ns, val, ref in zip(packet["issue_ns"], packet["truth_nt"], packet["baseline_nt"]):
                    check(int(ns) % 10**9 == 0, "Fractional issue second")
                    issue = datetime.fromtimestamp(int(ns)//10**9, tz=timezone.utc)
                    key = (issue, pairs[issue])
                    if math.isfinite(val):
                        truth.add(key)
                    if math.isfinite(ref):
                        reference.add(key)
        else:
            path = replay/"c5/base/daily_pairs.csv"
            sources.append(path)
            panel = [r for r in csv_rows(path) if r["mission"] == task[3:]]
            check(registered(panel, "issue", "target") == issues, "C5 roster")
            truth = registered([r for r in panel if r["truth"] and math.isfinite(float(r["truth"]))], "issue", "target")
            reference = registered([r for r in panel if math.isfinite(float(r["ar"]))], "issue", "target")
        check(truth <= issues and reference == issues, "Unexpected reference coverage")
        by_task[task] = (issues, truth, reference)
    data = {}
    for score in original:
        task, method = score["task"], score["method"]
        path = replay/"examples"/task/(method+".csv")
        sources.append(path)
        issues, truth, reference = by_task[task]
        predictions = csv_rows(path)
        check(all(math.isfinite(float(r["prediction"])) for r in predictions), "Invalid prediction")
        issued = registered(predictions)
        check(issued <= issues, "Unexpected origin")
        matched = issued & reference & truth
        counts = (len(issues), len(issued), len(truth), len(matched))
        check(counts == tuple(score[k] for k in ("eligible","submitted","scorable","matched")), score)
        n, submitted, scorable, paired = counts
        data[(task, method)] = dict(task=task, method=method, eligible=n, issued=submitted, truth_available=scorable,
                                    matched=paired, issued_rate=submitted/n, truth_available_rate=scorable/n,
                                    matched_rate=paired/n)
    check(len(data) == len(original) == 26, "Method inventory")
    return data, original, {p.as_posix():sha(p) for p in dict.fromkeys(sources)}

def csv_bytes(counts):
    buffer = io.StringIO(newline="")
    writer = csv.DictWriter(buffer, fieldnames=list(next(iter(counts.values())).keys()), lineterminator="\n")
    writer.writeheader()
    writer.writerows(counts.values())
    return buffer.getvalue().encode("utf-8")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--kit", type=Path, required=True, help="Extracted v1.1.0 core benchmark directory")
    p.add_argument("--replay", type=Path, required=True, help="Completed v1.1.0 replay directory containing main.json")
    p.add_argument("--out", type=Path, required=True, help="New CSV output path")
    args = p.parse_args()
    data, _, _ = count_support(args.kit, args.replay)
    rendered = csv_bytes(data)
    sha256 = hashlib.sha256(rendered).hexdigest()
    check(sha256 == EXPECTED_SHA256, "The reconstructed table differs from the accepted v1.1.0 table")
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with args.out.open("xb") as handle:
        handle.write(rendered)
    print(len(data), "task/method rows reproduced;", sha256)


if __name__ == "__main__":
    main()
