"""Separate a new bulletin's contribution from reports that arrived late.

The default is the complete reference study. To score your own CSV, give
--task, --period, --clock and --submission as for bulletins.py. The unit of
comparison is always one common target. No packages or network are required.
"""

import argparse
import csv
from datetime import timedelta
from hashlib import sha256
import io
import json
from math import fsum
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import bulletins as b

DESIGN = "2c67bd47c067c42581d2b12152ce0887f82ab0a8c7d0e2dbbdaf0e02ea140e44"
ARMS = "ABCD"
EFFECTS = (
    ("total", 3, 0),
    ("late", 1, 0),
    ("scheduled", 3, 1),
    ("scheduled_first", 2, 0),
    ("late_last", 3, 2),
)


def four(posts, deadlines, new, old, backup):
    """Pick (source cycle, value) under all four policy interventions."""
    b.need(0 <= old < new < len(deadlines) == len(posts), "Bad edge")
    none = (-1, backup)
    a = caught = extra = none
    for j in range(new + 1):
        post = posts[j]
        if post is None or post[0] > deadlines[new]:
            continue
        if j <= old:
            caught = (j, post[1])
            if post[0] <= deadlines[old]:
                a = caught
        else:
            extra = (j, post[1])
    c = a if extra == none else extra
    d = caught if extra == none else extra
    b.need(a[0] <= caught[0] <= old and a[0] <= c[0] <= d[0] <= new, "Source order")
    return a, caught, c, d


def csvdata(rows):
    buf = io.StringIO(newline="")
    w = csv.DictWriter(buf, fieldnames=list(rows[0]), lineterminator="\n")
    w.writeheader()
    w.writerows(rows)
    return buf.getvalue().encode()


def stage(task, period, clock, submission=None, ledger=None):
    grid = list(b.schedule(task, period))
    if submission:
        entries, identity = b.submission(task, grid, submission)
    else:
        entries, identity = b.reference(task, period, grid, clock)
    delay = timedelta(minutes=b.CLOCKS[clock])
    backup = 2.0 if task == "D4" else 0.05
    paths = {edge: [] for edge in b.EDGES}
    hashers = {edge: sha256() for edge in paths}
    for target, slots, _ in grid:
        deadlines = tuple(b.stamp(b.utc(s) + delay) for s in slots)
        b.need(deadlines[-1] < target, "Post-target decision")
        posts = [entries.get((s, target)) for s in slots]
        for edge, rows in paths.items():
            new, old = edge
            values = four(posts, deadlines, new, old, backup)
            rows.append(values)
            # Include the exact binary64 inputs to the loss, one line per target.
            line = (
                target
                + " "
                + deadlines[old]
                + " "
                + deadlines[new]
                + " "
                + " ".join(f"{j}/{v.hex()}" for j, v in values)
                + "\n"
            )
            hashers[edge].update(line.encode("ascii"))
            if ledger:
                ledger.writerow(
                    [
                        task,
                        period,
                        clock,
                        target,
                        old,
                        new,
                        deadlines[old],
                        deadlines[new],
                        *[item for j, v in values for item in (j, v)],
                    ]
                )
    proof = dict(
        task=task,
        period=period,
        clock=clock,
        input_sha256=identity,
        targets=len(grid),
        routes={f"{i}-{j}": x.hexdigest() for (j, i), x in hashers.items()},
    )
    return proof, grid, paths


def measure(info, grid, paths):
    task, period = info["task"], info["period"]
    y, _ = b.labels(task, period, grid)
    mult = b.draws(task, period)
    event = [v >= 5 if task == "D4" else bool(v) for v, _ in y]
    threshold = 5 if task == "D4" else 0.10
    result = []
    for (new, old), values in paths.items():
        out = []
        both = sum(a[0] != u[0] and d[0] > old for a, u, c, d in values)
        for term, k, h in EFFECTS:
            a = [r[k][1] for r in values]
            z = [r[h][1] for r in values]
            nums = [
                b.loss(task, x, y0) - b.loss(task, x0, y0)
                for x, x0, (y0, _) in zip(a, z, y, strict=True)
            ]
            # Ties between equidistant published thirds can differ by one binary ulp.
            better = sum(v < -1e-13 for v in nums)
            worse = sum(v > 1e-13 for v in nums)
            count = sum(r[k][0] != r[h][0] for r in values)
            report = b.compare(task, grid, y, a, z, mult)
            n = len(grid)
            actions = [int(p >= threshold) - int(q >= threshold) for p, q in zip(a, z, strict=True)]
            hits = sum(d for d, e in zip(actions, event, strict=True) if e)
            b.need(
                abs(fsum(nums) / n - report["delta"]) < 1e-13
                and better + worse <= report["changed"] <= count,
                "Accounting",
            )
            out.append(
                dict(
                    task=task,
                    period=period,
                    clock=info["clock"],
                    old=old,
                    new=new,
                    effect=term,
                    left=ARMS[k],
                    right=ARMS[h],
                    n=n,
                    simultaneous=both,
                    switched=count,
                    changed=report["changed"],
                    better=better,
                    neutral=n - better - worse,
                    worse=worse,
                    hits_delta=hits,
                    false_delta=sum(actions) - hits,
                    left_loss=report["a"]["score"],
                    right_loss=report["b"]["score"],
                    delta=report["delta"],
                    **{
                        name: report.get(name)
                        for name in ("active_blocks", "low", "high", "delete_min", "delete_max")
                    },
                )
            )
        for i in [1, 3]:
            for key in ["delta", "hits_delta", "false_delta"]:
                b.need(abs(out[0][key] - out[i][key] - out[i + 1][key]) < 1e-12, "Path totals")
        result.extend(out)
    return result


def preflight(panels, submission, ledger):
    b.locked(b.EXP / "vintages/increment.md", DESIGN)
    proof = dict(
        design=DESIGN,
        kind="candidate" if submission else "reference",
        panels=[stage(*p, submission, ledger)[0] for p in panels],
    )
    proof["decisions"] = sum(16 * q["targets"] for q in proof["panels"])
    return (json.dumps(proof, indent=2) + "\n").encode("utf8")


def run(a):
    combos = [(t, y, k) for t in ("D4", "D5") for y in b.PANELS for k in b.CLOCKS]
    query = (a.task, a.period, a.clock)
    b.need(not any(query) or all(query), "Specify --task, --period and --clock together")
    b.need(not a.submission or all(query), "A submission needs one complete panel key")
    full = not any(query)
    panels = combos if full else [query]
    b.need(not a.reference or full, "Use --reference on the full replay")
    a.out.mkdir(parents=True, exist_ok=False)
    if a.ledger:
        with (a.out / "paths.csv").open("x", encoding="utf8", newline="") as f:
            w = csv.writer(f, lineterminator="\n")
            w.writerow(
                [
                    "task",
                    "period",
                    "clock",
                    "target_utc",
                    "old",
                    "new",
                    "old_deadline",
                    "new_deadline",
                    *[k + "_" + field for k in ARMS for field in ("source", "value")],
                ]
            )
            seal = preflight(panels, a.submission, w)
    else:
        seal = preflight(panels, a.submission, None)
    (a.out / "before-labels.json").write_bytes(seal)
    print("Sealed", json.loads(seal)["decisions"], "decisions", b.digest(seal), flush=True)
    if a.seal:
        b.need(a.seal.read_bytes() == seal, "Changed route, clock or input")
    if a.reference:
        b.need((a.reference / "checks/increment-seal.json").read_bytes() == seal, "Reference seal")
    if a.seal_only:
        return
    rows = []
    for key, expected in zip(panels, json.loads(seal)["panels"], strict=True):
        info, grid, paths = stage(*key, a.submission)
        b.need(info == expected, "Forecast changed")
        rows.extend(measure(info, grid, paths))
    b.need(len(rows) == 20 * len(panels), "Missing effect")
    blob = csvdata(
        [
            {k: (format(x, ".12g") if isinstance(x, float) else x) for k, x in row.items()}
            for row in rows
        ]
    )
    if a.reference:
        b.need(
            (a.reference / "outputs/increment/effects.csv").read_bytes() == blob,
            "Reference results",
        )
    (a.out / "effects.csv").write_bytes(blob)
    print(len(rows), "rows", b.digest(blob))
    if not full:
        for r in rows:
            if r["new"] == 3 and r["old"] == 2:
                print(
                    r["effect"],
                    r["left"],
                    "minus",
                    r["right"],
                    "gap",
                    format(r["delta"], ".7g"),
                    "changed",
                    r["changed"],
                )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--task", choices=("D4", "D5"))
    p.add_argument("--period", choices=b.PANELS)
    p.add_argument("--clock", choices=b.CLOCKS)
    p.add_argument("--submission", type=Path)
    p.add_argument("--ledger", action="store_true")
    p.add_argument("--seal-only", action="store_true", help="Do not open verification labels")
    p.add_argument(
        "--seal", type=Path, help="Require these exact forecast-only bytes before scoring"
    )
    p.add_argument("--reference", type=Path, help="Published companion directory")
    try:
        run(p.parse_args())
    except (OSError, csv.Error, ValueError) as ex:
        print(ex, file=sys.stderr)
        sys.exit(2)
