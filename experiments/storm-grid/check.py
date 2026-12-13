"""Check the storm analysis from native OMNI2. Write aggregates only.

Independent calculation of the two RMSE contrasts and paired episode resampling.
The added MSE contributions are a post hoc explanation, not another test of skill.
"""

import argparse
import csv
import hashlib
import json
import math
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path

import numpy as np

OMNI = {
    2022: "413ac4895d24cab0af4861710c437f12efab44f3cd6c814a614815fa0f2c8d88",
    2023: "df74e09c22b126841835c0add8c46933b93118c33a1978f7e977f9488cf7d743",
    2024: "41f3b5891ce3f1220719d5c1ea808f3014f28a1704557d3363eefb5ee7c249b1",
    2025: "0c1cbad73ad812883a4c1ab49fbe30dda842d65efb89f5c0ea9f3447f9f52a5b",
}
ARMS = ("shared_old", "shared_recent", "scalar")
GAPS = ("old_minus_recent", "recent_minus_scalar")
DAY = timedelta(hours=24)
POLICIES = ("mean", "carry")


def check(ok, key):
    if not ok:
        raise ValueError("Mismatch in " + str(key))


def read(p):
    with p.open(newline="", encoding="utf8") as f:
        return list(csv.DictReader(f, strict=True))


def clock(s):
    return datetime.fromisoformat(s.replace("Z", "+00:00"))


def iso(t):
    return t.isoformat().replace("+00:00", "Z")


def restore(run):
    # The Dst field is column 41 in the hourly text layout.
    truth = {}
    inputs = {}
    event = {}
    previous = None
    for y, h in OMNI.items():
        raw = (
            ((run / "calendar") if (run / "calendar/dst-grid").is_dir() else run)
            / "dst-grid/source/omni"
            / f"omni2_{y}.dat"
        ).read_bytes()
        check(hashlib.sha256(raw).hexdigest() == h, y)
        for line in raw.decode("ascii").splitlines():
            v = line.split()
            t = datetime(y, 1, 1, tzinfo=timezone.utc) + timedelta(
                days=int(v[1]) - 1, hours=int(v[2])
            )
            check(t not in truth and int(v[0]) == y, "OMNI clock")
            truth[t] = int(v[40])
            check(truth[t] != 99999, "OMNI verification")
            inputs[t] = sum(
                float(v[j]) == sentinel
                for j, sentinel in ((24, 9999), (23, 999.9), (16, 999.9), (8, 999.9), (40, 99999))
            )
            if truth[t] <= -50:
                if previous is None or t - previous > DAY:
                    start = t
                previous = t
                event[t] = iso(start)
    full = {}
    for target, val in sorted(truth.items()):
        t = target - DAY
        if val <= -100 and t.year in (2023, 2024):
            missing = sum(inputs[t - timedelta(hours=h)] for h in range(2, 26))
            full[iso(t)] = (val, event[target], missing)
    check(len(full) == 210 and len(set(v[1] for v in full.values())) == 18, "native count")
    return full


def rosters(raw):
    panels = defaultdict(list)
    minima = {}
    for t, (y, ev, lost) in raw.items():
        if ev not in minima or y < raw[minima[ev]][0]:
            minima[ev] = t
        panels["hourly"].append(t)
        panels["hourly_gaps" if lost else "hourly_complete"].append(t)
        phase = clock(t).hour % 3
        if phase:
            panels[f"phase_{phase}"].append(t)
            continue
        panels["grid"].append(t)
        panels["grid_" + t[:4]].append(t)
        panels["gap_grid" if lost else "complete_grid"].append(t)
        if y <= -200:
            panels["grid_extreme"].append(t)
        if not ev.startswith("2024-05-10"):
            panels["grid_no_may"].append(t)
    panels["minima_all"] = list(minima.values())
    panels["minima_grid_events"] = [minima[e] for e in sorted({raw[t][1] for t in panels["grid"]})]
    return panels


def labels(v):
    return dict(zip(ARMS + GAPS, [*v, v[0] - v[1], v[1] - v[2]]))


def assess(study, run, out):
    raw = restore(run)
    groups = rosters(raw)
    rows = read(study / "forecasts.csv")
    expected = read(study / "summary.csv")
    measured = read(out / "summary.csv")
    check(len(expected) == len(measured) == 56, "reference size")
    fields = ("policy", "panel", "weight")

    def key(r):
        return tuple(r[k] for k in fields)

    points = {(method, k, w) for method in POLICIES for k in groups for w in ("pooled", "equal")}
    check(set(map(key, expected)) == set(map(key, measured)) == points, "summary keys")
    seen = set()
    loo = {(key(r), r["excluded_event"]): r for r in read(out / "leave-one-out.csv")}
    records = {(r["policy"], r["panel"], r["event_start_utc"]): r for r in read(out / "episodes.csv")}
    errors = []
    checks = Counter()

    def compare(ref, values, kind):
        for name, x in values.items():
            y = ref[name]
            if isinstance(x, str):
                check(x == y, name)
            else:
                delta = abs(float(x) - float(y))
                errors.append(delta)
                check(delta < 1e-9 and math.isfinite(delta), (kind, name, delta))
            checks[kind] += 1

    for a, b in zip(expected, measured):
        check(key(a) == key(b), "reference order")
        checks["reference"] += 3
        compare(b, {k: (float(v) if v else "") for k, v in a.items() if k not in fields}, "reference")
    decomp = []
    for method in POLICIES:
        pred = {r["issue_utc"]: r for r in rows if r["policy"] == method}
        check(set(pred) == set(raw) and len(rows) == 420, "prediction keys")
        loss = {}
        for t, (y, e, n) in raw.items():
            r = pred[t]
            check(
                clock(r["target_utc"]) == clock(t) + DAY and int(r["missing_cells"]) == n,
                "lag or target",
            )
            loss[t] = [(float(r[k]) - y) ** 2 for k in ARMS]
        for k, issues in groups.items():
            events = sorted(set(raw[t][1] for t in issues))
            n = len(events)
            mask = np.zeros((n, len(issues)))
            for j, t in enumerate(issues):
                mask[events.index(raw[t][1]), j] = 1
            per = mask.sum(1)
            values = np.asarray([loss[t] for t in issues])
            means = (mask / per[:, None]) @ values
            event_rmse = np.sqrt(means)
            for i, e in enumerate(events):
                compare(records[method, k, e], {"issues": per[i], **labels(event_rmse[i])}, "event")
            rng = np.random.default_rng(314159)
            draw = rng.choice(n, (10000, n), replace=True)
            multiplicity = np.vstack([np.bincount(sample, minlength=n) for sample in draw])
            for w in ("pooled", "equal"):
                name = (method, k, w)
                seen.add(name)
                ref = next(r for r in measured if key(r) == name)
                counts = per if w == "pooled" else np.ones(n)
                scores = np.sqrt(np.average(means, axis=0, weights=counts))
                data = {"issues": len(issues), "episodes": n, **labels(scores)}
                cut = np.ones((n, n)) - np.eye(n)
                omitted = np.sqrt((cut * counts) @ means / (cut @ counts)[:, None])
                for i, e in enumerate(events):
                    compare(loo[name, e], labels(omitted[i]), "leave_one_out")
                boot = np.sqrt((multiplicity * counts) @ means / (multiplicity @ counts)[:, None])
                for j, label in enumerate(GAPS):
                    for sign, func in (("positive", np.greater), ("negative", np.less)):
                        data[label + "_" + sign] = int(
                            func(event_rmse[:, j], event_rmse[:, j + 1]).sum()
                        )
                    band = (
                        np.percentile(boot[:, j] - boot[:, j + 1], [2.5, 97.5])
                        if n >= 3
                        else ("", "")
                    )
                    data[label + "_lo"], data[label + "_hi"] = band
                compare(ref, data, "summary")
        # Additive contributions to each full-grid MSE difference using one common divisor.
        for j, contrast in enumerate(GAPS):

            def contribution(d):
                return math.fsum(loss[t][j] - loss[t][j + 1] for t in d) / len(groups["grid"])

            base = contribution(groups["complete_grid"])
            extras = groups["gap_grid"]
            may = contribution([t for t in extras if t.startswith("2024-05")])
            feb = contribution([t for t in extras if t.startswith("2023-02")])
            total = contribution(groups["grid"])
            check(abs(base + may + feb - total) < 1e-10, "MSE additivity")
            decomp.append(
                dict(
                    policy=method,
                    contrast=contrast,
                    complete_58=base,
                    extra_february_3=feb,
                    extra_may_8=may,
                    total_69=total,
                )
            )
    check(seen == points and len(records) == 348 and len(loo) == 696, "panel count")
    return dict(
        status="passed",
        native_hours=len(raw),
        annual_files=len(OMNI),
        maximum_difference=max(errors),
        checks=dict(checks),
        panels=len(groups),
        paired_draws_per_panel=10000,
        post_hoc_grid_contributions_nt2=decomp,
    )


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("run", "study", "scores", "out"):
        p.add_argument("--" + name, type=Path, required=True)
    a = p.parse_args()
    result = assess(a.study, a.run, a.scores)
    result["code_sha256"] = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    with a.out.open("x", encoding="utf8") as f:
        json.dump(result, f, indent=2, allow_nan=False)
        f.write("\n")
    print(result["status"], result["checks"], result["maximum_difference"])


if __name__ == "__main__":
    main()
