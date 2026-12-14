"""Reproduce participant scores and check the split, as-of joins and invalid inputs.

Uses the standard library only. The other path is epochs/exceedance.py or
reuse.py with pandas, SciPy, scikit-learn and their own archived issue keys.
"""

from argparse import ArgumentParser
from pathlib import Path
import sys
import json
from datetime import datetime, timedelta
import csv

sys.path.insert(0, str(Path(__file__).resolve().parent))
import task as t
import example


def check_views(out, ref):
    v = out / "views"
    t.build(ref, v)
    info = json.loads((ref / "forecasts/exceedance/seal.json").read_bytes())
    observed = {}
    train_ok = 0
    for rec in info["parameters"]:
        k, c = str(rec["lead"]), rec["clock"]
        group = v / c / k
        for train in (True, False):
            name = "train.csv" if train else "test.csv"
            cols = t.PUBLIC + ((t.TARGET,) if train else ())
            total = pos = used = events = 0
            last = ""
            for r in t.rows(group / name):
                start = r["issue_utc"]
                target = r["target_utc"]
                t.need(
                    start > last and tuple(r) == cols and (r["lead"], r["clock"]) == (k, c),
                    "View order, schema or group",
                )
                t.need(
                    datetime.fromisoformat(target) - datetime.fromisoformat(start)
                    == timedelta(hours=int(k)),
                    "Lead",
                )
                t.need(target < "2025" if train else start >= info["cutoff"], "Split")
                last = start
                has = bool(r["kp_thirds"])
                slot, issued, e = (r[f] for f in ("slot_utc", "printed_utc", "evidence_utc"))
                t.need(
                    (bool(slot), bool(issued), bool(e)) == (has, has, has and c != "header")
                    and max(slot, issued, e) <= start,
                    "Evidence",
                )
                if train:
                    total += 1
                    pos += int(r[t.TARGET])
                    used += has
                    events += int(r[t.TARGET]) * has
                else:
                    observed[tuple(r[f] for f in t.KEY)] = [slot, issued, e, r["kp_thirds"]]
            if train:
                t.need(
                    (total, pos, used, events)
                    == tuple(
                        rec[f] for f in ("calibration", "positive", "paired", "paired_positive")
                    ),
                    "Calibration support",
                )
                train_ok += total
    t.need(train_ok == 52488 and len(observed) == 43416, "View coverage")
    sub = out / "joint.csv"
    example.run(v, ref, sub)
    for key, q in t.read_submission(sub):
        observed[key].append(q)
    for run, name in (("exceedance", "forecast.csv"), ("replication", "forecast.csv.gz")):
        for r in t.rows(ref / "forecasts" / run / name):
            if r.get("fit_year", "2026") != "2026":
                continue
            key = tuple(r[f] for f in t.KEY)
            slot, printed, e, kp, q = observed.pop(key)
            t.need(
                slot == r["source_utc"] and abs(q - float(r["joint"])) < 2e-14, "Wrong cycle or map"
            )
            if run == "replication":
                t.need(
                    [printed, e, kp] == [r["printed_utc"], r["second_utc"], r["kp_thirds"]],
                    "Ledger",
                )
    t.need(not observed, "Unexpected issues")
    return sub


def check_metrics(sub, out, ref):
    path = out / "evaluation"
    t.score(sub, path)
    data = t.index(t.rows(path / "scores.csv"), ["period", "lead", "clock", "scope"])
    n = len(data)
    for year, group in (("2025", "exceedance"), ("2026", "replication")):
        for r in t.rows(ref / "outputs" / group / "scores.csv"):
            if (
                r["method"] != "joint"
                or r.get("fit", "update") != "update"
                or r.get("skip_days", "0") != "0"
            ):
                continue
            row = data.pop((year, r["lead"], r["clock"], r["scope"]))
            for f in (
                "n",
                "positive",
                "base_rate",
                "mean_probability",
                "brier",
                "log_loss",
                "average_precision",
            ):
                a, b = row[f], r[f]
                t.need(
                    a == b
                    or (
                        f not in ("n", "positive") and a and b and abs(float(a) - float(b)) < 1e-11
                    ),
                    "Participant metric " + f,
                )
    t.need(n == 36 and not data, "Score coverage")
    t.need(t.evaluate([(0.2, 0), (0.2, 1)])[-1] == 0.5, "Ties")
    return n


def mutations(out):
    cutoff = t.CUT
    early = "2024-10-01T00:00:00Z"
    after = "2024-10-01T00:00:01Z"
    for mode in t.CLOCKS:
        for x in (
            (after, early, early, "2"),
            (early, after, early, "1"),
            (early, early, cutoff, "3"),
            (early, early, "", "4"),
        ):
            t.need(not t.latest([x], early, mode, True)[0], "Late or missing evidence")
        row = (early, early, after, "7")
        t.need(bool(t.latest([row], early, mode, False)[0]) == (mode == "header"), "Test scenario")
        t.need(
            t.latest([(early, early, early, "8")], early, mode, False)[0] == early,
            "Inclusive deadline",
        )
    key = next(t.sample())[:-1]
    bad = [
        (*key, q)
        for q in (
            "",
            "nan",
            "inf",
            "1.00000000000000000001",
            "-1e-2000",
            "2e-900",
            "١",
            "1_0",
            " 1",
            "1" + "0" * 64,
        )
    ]
    good = (*key, "0.3")
    cases = [[r] for r in bad] + [
        [good, good],
        [good, (*key[:-1], "wmo", "0.9")],
        [good, (*key, "0.2", "more")],
    ]
    for i, case in enumerate(cases):
        f = out / f"invalid-{i}.csv"
        t.publish(f, t.HEADER, case)
        with f.open(newline="", encoding="utf8") as stream:
            t.need(list(csv.reader(stream))[0] == list(t.HEADER), "Test header")
        # Read exactly these rows. A short CSV alone must not explain rejection.
        try:
            it = t.read_submission(f)
            for _ in case:
                next(it)
        except ValueError as exc:
            t.need("zip()" not in str(exc), "Invalid row accepted")
        else:
            raise ValueError(f"Invalid prediction accepted at {i}")
    short = out / "short.csv"
    t.publish(short, t.HEADER, [good])
    try:
        list(t.read_submission(short))
    except ValueError:
        pass
    else:
        raise ValueError("Truncated roster")
    return len(cases) + 1


def run(out, ref):
    out.mkdir(parents=True, exist_ok=False)
    sub = check_views(out, ref)
    groups = check_metrics(sub, out, ref)
    invalid = mutations(out)
    result = dict(
        status="passed",
        train=52488,
        test=43416,
        files=18,
        groups=groups,
        invalid=invalid,
        views=t.digest(out / "views/views.json"),
    )
    t.save(out / "report.json", result)
    print(result)


if __name__ == "__main__":
    p = ArgumentParser(description=__doc__)
    for opt in ("reference", "out"):
        p.add_argument("--" + opt, type=Path, required=True)
    a = p.parse_args()
    run(a.out, a.reference)
