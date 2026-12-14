"""Evaluate an external multi-lead submission. Omitted UTC keys are abstentions."""

import argparse
import csv
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from threadpoolctl import threadpool_limits

from score import read, policies, require, pair, bounds, TRANSFER, LEADS

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "reproduce"))
from value_rules import decimal_value

HEADER = ["issue_utc", "target_utc", "prediction"]
TASKS = ("Wind", "Dst", "psp", "solo")


def template(frame, out):
    with out.open("x", encoding="utf8", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(HEADER)
        for t, u in frame[HEADER[:2]].itertuples(index=False, name=None):
            w.writerow([t, u, ""])


def entry(frame, path):
    keys = dict(zip(frame[HEADER[:2]].itertuples(index=False, name=None), range(len(frame))))
    pred = np.full(len(frame), np.nan)
    require(len(keys) == len(frame), "Nonunique schedule")
    with path.open(encoding="utf-8-sig", newline="") as f:
        r = csv.reader(f, strict=True)
        require(next(r, None) == HEADER, "Expected " + ",".join(HEADER))
        for i, row in enumerate(r, 2):
            require(len(row) == 3 and tuple(row[:2]) in keys, f"Unknown key or field count at {i}")
            v = decimal_value(row[2], name=f"Value at {i}")
            j = keys[tuple(row[:2])]
            require(
                np.isnan(pred[j]),
                f"Repeated or unsafe value at {i}",
            )
            pred[j] = v
    return pred


def compare(frame, pred, reference, fallback):
    f = frame.copy()
    f["entry"] = pred
    f["base"] = f[fallback]
    f["rival"] = reference
    f["a"] = f.entry.fillna(f.base)
    f["b"] = f.rival.fillna(f.base)
    lead_results = {}
    transfer = f.task.unique().item() in TRANSFER
    for k in LEADS:
        one = f[f.lead == k]
        report = dict(
            scheduled=len(one),
            measured=int(one.truth.notna().sum()),
            a_issued=int(one.entry.notna().sum()),
            b_issued=int(one.rival.notna().sum()),
            a_measured=int((one.entry.notna() & one.truth.notna()).sum()),
            b_measured=int((one.rival.notna() & one.truth.notna()).sum()),
            a_vs_base=pair(one, "a", "base"),
            b_vs_base=pair(one, "b", "base"),
            paired=pair(one, "entry", "rival"),
            complete=pair(one, "a", "b"),
        )
        if transfer:
            report["mse_bounds"] = bounds(one, "a", "b")
        lead_results[str(k)] = report
    updates = {}
    a, b = policies(f, "entry"), policies(f, "rival")
    require(a.target_utc.equals(b.target_utc), "Target mismatch")
    a["other_carry"] = b.carry
    for name, mask in [("all", a.lead == 24), ("aligned", a.aligned)]:
        q = a.loc[mask]
        info = dict(
            scheduled=len(q),
            observed=int(q.truth.notna().sum()),
            entry_sources={str(int(k)): int(n) for k, n in q.used.value_counts().items()},
            rival_sources={str(int(k)): int(n) for k, n in b.loc[mask].used.value_counts().items()},
            entry_change=pair(q, "carry", "direct"),
            services=pair(q, "carry", "other_carry"),
        )
        if transfer:
            info["mse_bounds"] = bounds(q, "carry", "other_carry")
        updates[name] = info
    result = dict(fallback=fallback, leads=lead_results, updates=updates)
    if transfer:
        result["all_leads_equal_mse_bounds"] = bounds(f, "a", "b", True)
    return result


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--run", type=Path, required=True, help="Directory produced by generate.py")
    p.add_argument("--task", choices=TASKS, required=True)
    p.add_argument("--fallback", choices=["base", "current", "constant"], default="base")
    p.add_argument("--out", type=Path, required=True)
    action = p.add_mutually_exclusive_group(required=True)
    action.add_argument("--template", action="store_true")
    action.add_argument("--a", type=Path)
    p.add_argument("--b", type=Path, help="Default is the strict forecast")
    args = p.parse_args()
    with threadpool_limits(limits=1):
        if args.template:
            require(not args.b, "No forecasts accepted in template mode")
            d = pd.read_csv(
                args.run / "predictions.csv", usecols=["task", "issue_utc", "target_utc"]
            )
            frame = d[d.task == args.task]
            require(
                len(frame) > 0 and not frame.duplicated().any(), "Incomplete or duplicated schedule"
            )
            template(frame, args.out)
            return
        d = read(args.run)
        frame = d.loc[d.task == args.task].reset_index(drop=True)
        pred = entry(frame, args.a)
        rival = entry(frame, args.b) if args.b else frame.strict.to_numpy()
        result = compare(frame, pred, rival, args.fallback)
        result.update(task=args.task, reference="external" if args.b else "strict")
        with args.out.open("x", encoding="utf8", newline="\n") as f:
            json.dump(result, f, indent=2, allow_nan=False)
            f.write("\n")


if __name__ == "__main__":
    main()
