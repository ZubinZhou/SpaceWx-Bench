"""Check the standard-library runner against raw scenarios and optional full results.

Usage: python -IBS reproduce/check_bulletins.py OUT [--reference companions/updates]
"""

import argparse
import csv
from datetime import timedelta
import itertools
import json
import math
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bulletins as run


def require(v, why):
    if not v:
        raise ValueError(why)


def edge_cases(out):
    rejects = 0
    for task in ("D4", "D5"):
        for period in run.PANELS:
            grid = list(run.schedule(task, period))
            dest = out / (task + period + ".csv")
            run.write_template(dest, grid)
            t, slots, _ = grid[0]
            rows = list(run.rows(dest.read_bytes()))
            require(
                len(rows)
                == len(set((r["scheduled_utc"], r["target_utc"]) for r in rows))
                == len(grid) * 4,
                "Template",
            )
            require(all(not r["prediction"] and not r["issued_utc"] for r in rows), "Unfilled")
            path = out / ("probe-" + task + period + ".csv")
            good = [slots[0], t, slots[0], ".2"]
            for bad in [
                [good, good],
                [good + ["extra"]],
                [good[:3]],
                [["bogus", *good[1:]]],
                [[good[0], "2025-01-02T00:00:13Z", *good[2:]]],
                *[
                    [[*good[:2], k, ".1"]]
                    for k in [
                        t,
                        t[:-1],
                        t[:-1] + "+00:00",
                        "2025-01-02T00:00:60Z",
                        run.stamp(run.utc(slots[0]) - timedelta(hours=12)),
                    ]
                ],
                *[
                    [[*good[:3], k]]
                    for k in [
                        "nan",
                        "1e500",
                        "inf",
                        "-0.1",
                        "1_0",
                        "0.2 ",
                        "",
                        "9.1" if task == "D4" else "1.01",
                        "9.00000000000000001" if task == "D4" else "1.00000000000000001",
                        "-1e-400",
                        "1e-400",
                        "١",
                    ]
                ],
            ]:
                with path.open("w", newline="", encoding="utf8") as f:
                    w = csv.writer(f)
                    w.writerow(run.HEADER)
                    w.writerows(bad)
                try:
                    run.submission(task, grid, path)
                except ValueError:
                    rejects += 1
                else:
                    raise ValueError("Accepted invalid candidate")
            path.write_bytes((",".join(run.HEADER) + "\n").encode())
            require(
                not run.submission(task, grid, path)[0], "An empty service can abstain everywhere"
            )

            def change(i, s):
                return run.stamp(run.utc(slots[i]) + timedelta(seconds=s))

            good = [
                (slots[j], t, change(j, lag), p)
                for j, lag, p in [(0, 301, 0.3), (1, 13 * 3600, 0.4), (2, 0, 0.5), (3, 1, 0.6)]
            ]
            with path.open("w", newline="", encoding="utf8") as f:
                w = csv.writer(f)
                w.writerow(run.HEADER)
                w.writerows(reversed(good))
            data, _ = run.submission(task, grid, path)
            for delay, expected in [
                (0, [-1, 0, 2, 2]),
                (1, [-1, 0, 2, 3]),
                (5, [-1, 0, 2, 3]),
                (60, [0, 0, 2, 3]),
            ]:
                d = run.route(slots, t, data, delay, 0)
                require([r["source"] for r in d] == expected, "Vintage priority")
                require(
                    [r["complete"] for r in d] == [0 if j < 0 else good[j][3] for j in expected],
                    "Values",
                )
                require(
                    [r["direct"] is not None for r in d]
                    == [k == j for k, j in enumerate(expected)],
                    "On-time",
                )
                # Other targets, including other bins in the very same message, must stay absent.
                u, s, _ = grid[1]
                require(
                    all(r["source"] == -1 for r in run.route(s, u, data, delay, 1)),
                    "Cross-target carry",
                )
            for x in (0.0, 0.5, 1.0):
                bounds = run.compare(
                    "D5",
                    [(None, None, 0)] * 3,
                    [(0, True), (1, True), (1, False)],
                    [x, 0.2, 0.4],
                    [0.4, 0.4, 0.6],
                    [(1,)],
                )["catalog_bounds"]
                gaps = [
                    (
                        (x - a) ** 2
                        - (0.4 - a) ** 2
                        + (0.2 - b) ** 2
                        - (0.4 - b) ** 2
                        + (0.4 - 1) ** 2
                        - (0.6 - 1) ** 2
                    )
                    / 3
                    for a, b in itertools.product((0, 1), repeat=2)
                ]
                require(
                    max(abs(min(gaps) - bounds["minimum"]), abs(max(gaps) - bounds["maximum"]))
                    < 1.0e-14,
                    "Coupled binary bounds",
                )
    return rejects


def checks(reference):
    checked = cases = 0
    worst = 0.0
    if not reference:
        return dict(panels=0)

    def get(name):
        return list(run.rows((reference / "outputs" / (name + ".csv")).read_bytes()))

    def eq(a, b, field):
        nonlocal checked, worst
        if b == "" or b is None:
            require(a is None, field + " should be empty")
        else:
            require(
                a is not None
                and math.isclose(float(a), float(b), rel_tol=1.0e-10, abs_tol=1.0e-10),
                f"{field} {a} vs {b}",
            )
            worst = max(worst, abs(float(a) - float(b)))
        checked += 1

    def unique(rows, **parts):
        z = [r for r in rows if all(str(v) == r[k] for k, v in parts.items())]
        require(len(z) == 1, str(parts))
        return z[0]

    wire, wait, changes, bounds = map(
        get, ("wire/updates", "wait/complete", "flare/changes", "flare/bounds")
    )
    for task, period in itertools.product(("D4", "D5"), run.PANELS):
        phase = "kp" if period == "2023-25" else "kp-2026"
        kp = get(phase + "/updates")
        grid = list(run.schedule(task, period))
        backup = 2 if task == "D4" else 0.05
        for mode in run.CLOCKS:
            data, h = run.reference(task, period, grid, mode)
            res, _ = run.report(
                task, period, mode, grid, {"reference": data}, backup, {"reference": h}
            )
            cases += 1
            for r in res["contrasts"]:
                args = dict(new=r["a_cycle"], old=r["b_cycle"])
                direct = r["support"] == "direct"
                cohort = "paired" if direct else "complete"
                if task == "D4":
                    if mode == "wmo_1":
                        z = unique(wait, phase=phase, subset="all", minutes=1, **args)
                        if direct:
                            eq(r["n"], z["paired"], "matched")
                            continue
                    elif mode == "modified_5":
                        # The original paper table only evaluates the final pair for this sensitivity.
                        if args != dict(new=3, old=2):
                            continue
                        z = unique(
                            kp,
                            unit="bin",
                            mode="archive_plus5min",
                            subset="all",
                            comparison=cohort,
                            **args,
                        )
                    else:
                        name = {
                            "wmo_0": "wmo",
                            "header": "ncei",
                            "wmo_5": "wmo_5m",
                            "wmo_60": "wmo_1h",
                        }[mode]
                        z = unique(wire, phase=phase, mode=name, cohort=cohort, **args)
                    if "mae_a" in z and r["n"]:
                        eq(r["a"]["score"], z["mae_a"], "MAE")
                        eq(r["b"]["rmse"], z["rmse_b"], "RMSE")
                else:
                    args.update(period=period, clock=mode, backup="direct" if direct else "0.05")
                    z = unique(changes, **args)
                    if r["n"]:
                        eq(r["a"]["score"], z["newer"], "Brier")
                        eq(r["b"]["score"], z["older"], "Brier")
                        truth = unique(bounds, **args)
                        for k, v in r["catalog_bounds"].items():
                            eq(v, truth[k], k)
                for k in (
                    "n",
                    "changed",
                    "active_blocks",
                    "net_loss_blocks",
                    "delta",
                    "low",
                    "high",
                    "delete_min",
                    "delete_max",
                ):
                    if k in z:
                        # Original tables leave block fields blank on empty support.
                        if k == "active_blocks" and z[k] == "" and r["n"] == 0:
                            eq(r[k], "0", k)
                        else:
                            eq(r.get(k), z[k], f"{task} {period} {mode} {args} {k}")
    return dict(panels=cases, checks=checked, maximum_absolute_difference=worst)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("out", type=Path)
    p.add_argument("--reference", type=Path)
    args = p.parse_args()
    args.out.mkdir(parents=True, exist_ok=False)
    report = dict(
        invalid_rows_rejected=edge_cases(args.out), **checks(args.reference), status="passed"
    )
    (args.out / "report.json").write_bytes((json.dumps(report, indent=2) + "\n").encode())
    print(report)
