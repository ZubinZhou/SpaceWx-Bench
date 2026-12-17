"""Compare every Kp decision ID and the two upstream inputs on shared rows.

Run from a complete checkout. Nothing is downloaded and no labels are scored.
"""

from pathlib import Path
import sys
import csv
import argparse
import zipfile
from io import TextIOWrapper

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "experiments/choice/src"))

from common import np, need
from inputs import view, records
from spacewx import load_split


def compare(part, ds, periods):
    need(tuple(ds.columns) == ("native", "kp_thirds", "lead"), "KP column names")
    calls = {
        (str(i), str(t), int(x[2])): x[:2] for i, t, x in zip(ds.issue, ds.target, ds.x)
    }
    need(len(calls) == len(ds.issue), "duplicate development ID")
    grid = {}
    slots = {}
    late = {}
    unrestricted = records("header")
    no_freeze = {}
    with zipfile.ZipFile(ROOT / "spacewx/data/KP.zip") as z:
        with z.open("test.csv" if part == "test" else "train.csv") as f:
            published = {
                (r["issue_utc"], r["target_utc"], int(r["lead"])): r["slot_utc"]
                for r in csv.DictReader(TextIOWrapper(f, encoding="utf8"))
            }
    for period in periods:
        d = view("fixed", period)
        for j, issue in enumerate(d.issue):
            key = (
                str(issue),
                str(d.target[j % len(d.target)]),
                24 * (1 + j // len(d.target)),
            )
            need(key not in grid, "duplicate fixed ID")
            kp = round(3 * d.x[j, 0, 1]) if d.ids[j, 0] >= 0 else None
            grid[key] = (d.native[j], kp)
            slots[key] = d.slots[d.ids[j, 0]] if kp is not None else ""
            late[key] = (
                next(
                    (
                        v
                        for v in unrestricted[key[1]]
                        if max(v[:2]) <= key[0]
                        and v[0] == published[key]
                        and d.stop
                        and v[2] >= d.stop
                    ),
                    None,
                )
                is not None
            )
            no_freeze[key] = next(
                (
                    s
                    for s, printed, _, __, ___ in unrestricted[key[1]]
                    if max(s, printed) <= key[0]
                ),
                "",
            )
    need(grid.keys() <= calls.keys(), "fixed IDs missing in development")
    for h in (24, 48):
        shared = [k for k in grid if k[2] == h]
        extra = [k for k in calls if k[2] == h and k not in grid]
        different = unavailable = 0
        for key in shared:
            native, kp = grid[key]
            a, b = calls[key]
            unavailable += int(not np.isfinite(b))
            different += int((None if not np.isfinite(b) else float(b)) != kp)
        yield dict(
            split=part,
            lead_h=h,
            development=len(shared) + len(extra),
            fixed=len(shared),
            extra=len(extra),
            extra_utc_dates=" ".join(sorted({t[:10] for i, t, _ in extra})),
            max_native_delta=max(abs(float(calls[k][0] - grid[k][0])) for k in shared),
            unrestricted_vs_development=sum(
                published[k] != no_freeze[k] for k in shared
            ),
            unrestricted_vs_fixed=sum(slots[k] != no_freeze[k] for k in shared),
            different_slot=sum(published[k] != slots[k] for k in shared),
            development_slot_after_lock=sum(late[k] for k in shared),
            different_kp_or_coverage=different,
            development_absent=unavailable,
            fixed_absent=sum(grid[k][1] is None for k in shared),
        )


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out", type=Path)
    args = p.parse_args()
    task = load_split("KP")
    rows = []
    for tag, periods in [
        ("train", ["train"]),
        ("val", ["valid24"]),
        ("test", ["year25", "year26"]),
    ]:
        rows.extend(compare(tag, getattr(task, tag), periods))
    fields = ("development", "fixed", "different_slot", "different_kp_or_coverage")
    need(
        [tuple(r[k] for k in fields) for r in rows]
        == [
            (2912, 2904, 8, 1),
            (2904, 2904, 7, 7),
            (2656, 2656, 0, 0),
            (2656, 2656, 0, 0),
            (4840, 4824, 0, 0),
            (4824, 4824, 0, 0),
        ],
        "KP crosswalk counts",
    )
    need(
        all(
            r["max_native_delta"] == 0
            and r["different_slot"] == r["development_slot_after_lock"]
            for r in rows
        ),
        "upstream or archive mismatch",
    )
    target = args.out.open("x", encoding="utf8", newline="") if args.out else sys.stdout
    try:
        w = csv.DictWriter(target, fieldnames=list(rows[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    finally:
        if args.out:
            target.close()


if __name__ == "__main__":
    main()
