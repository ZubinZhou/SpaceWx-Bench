"""Score one dated file per slot for both NOAA tasks and both periods.

The two days are offsets +1 and +2 from the scheduled date. Blank cells
abstain. A file has exactly one posting time for all its nonempty cells.
The two slots crossing New Year appear only once. Leave out-of-range
cells blank. Keep all decisions when scoring either task.
"""

import argparse
from collections import defaultdict
import csv
from datetime import timedelta
from hashlib import sha256
import io
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bulletins as b

HEADER = ["scheduled_utc", "issued_utc"] + [
    "day" + str(d) + "_" + suffix
    for d in (1, 2)
    for suffix in [f"kp_h{h:02d}" for h in range(0, 24, 3)] + ["x1_probability"]
]


def schedule():
    slots = defaultdict(lambda: [None] * 18)
    for year in b.PANELS:
        for task in ("D4", "D5"):
            for target, names, _ in b.schedule(task, year):
                for j, s in enumerate(names):
                    col = 9 * (1 - j // 2) + (int(target[11:13]) // 3 if task == "D4" else 8)
                    b.need(slots[s][col] is None, "Cell scheduled twice")
                    slots[s][col] = (task, year, target)
    b.need(
        len(slots) == 2740 and sum(t is not None for v in slots.values() for t in v) == 49284,
        "Schedule",
    )
    return dict(sorted(slots.items()))


def create(path, slots, demo=False):
    with path.open("x", newline="", encoding="utf8") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(HEADER)
        for s, keys in slots.items():
            if demo:
                # Synthetic software example. Omit the evening update.
                if s[11:13] == "12":
                    continue
                w.writerow(
                    [s, s] + [("" if k is None else "2" if k[0] == "D4" else "0.05") for k in keys]
                )
            else:
                w.writerow([s] + [""] * 19)


def submission(path, slots):
    with path.open("rb") as f:
        raw = f.read(b.MAX_BYTES + 1)
    b.need(len(raw) <= b.MAX_BYTES, "Oversized file")
    it = csv.reader(io.StringIO(raw.decode("utf-8-sig"), newline=""), strict=True)
    b.need(next(it, None) == HEADER, "Expected the paired bulletin header")
    data = defaultdict(dict)
    seen = set()
    for j, row in enumerate(it, 2):
        msg = " at line " + str(j)
        b.need(len(row) == len(HEADER), "Field count" + msg)
        s, at = row[:2]
        b.need(s in slots and s not in seen, "Duplicate or unknown scheduled file" + msg)
        seen.add(s)
        if not any(row[2:]):
            b.need(not at, "Time without any forecasts" + msg)
            continue
        b.need(
            b.utc(at) > b.utc(s) - timedelta(hours=12),
            "Posting time belongs to a previous slot" + msg,
        )
        for key, x in zip(slots[s], row[2:]):
            if not x:
                continue
            b.need(key is not None, "Outside the target calendar" + msg)
            task, period, target = key
            b.need(at < target, "Forecast posted at or after target start" + msg)
            data[task, period][s, target] = at, b.number(task, x)
    return data, sha256(raw).hexdigest()


def check_clock(streams):
    ready = {}
    cells = 0
    for table in streams.values():
        for (s, _), (at, _) in table.items():
            b.need(ready.setdefault(s, at) == at, "Conflicting timestamps for " + s)
            cells += 1
    return dict(files=len(ready), cells=cells)


def run(a):
    slots = schedule()
    if a.template or a.demo:
        create(a.out, slots, a.demo)
        return
    ref = {}
    grids = {}
    hashes = {}
    for period in b.PANELS:
        for task in ("D4", "D5"):
            k = task, period
            grids[k] = list(b.schedule(*k))
            ref[k], hashes[k] = b.reference(*k, grids[k], a.clock)
    summary = dict(clock=a.clock, files=len(slots), cells=49284, reference=check_clock(ref))
    if a.submission:
        data, h = submission(a.submission, slots)
        summary["candidate"] = dict(**check_clock(data), sha256=h)
    a.out.mkdir(parents=True, exist_ok=False)
    rows = []
    for k, grid in grids.items():
        task, period = k
        streams = dict(reference=ref[k])
        ids = dict(reference=hashes[k])
        if a.submission:
            streams["candidate"] = data[k]
            ids["submission"] = h
        report, archive = b.report(*k, a.clock, grid, streams, 2.0 if task == "D4" else 0.05, ids)
        b.write(a.out / (task + "-" + period), grid, report, archive)
        for g in report["contrasts"]:
            if g["support"] != "complete":
                continue
            rows.append(
                dict(
                    task=task,
                    period=period,
                    metric=report["metric"],
                    **{
                        c: g[c]
                        for c in (
                            "a_model",
                            "a_cycle",
                            "b_model",
                            "b_cycle",
                            "n",
                            "changed",
                            "delta",
                        )
                    },
                )
            )
    with (a.out / "comparisons.csv").open("x", encoding="utf8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    (a.out / "index.json").write_bytes((json.dumps(summary, indent=2) + "\n").encode())
    print(json.dumps(summary))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    m = p.add_mutually_exclusive_group()
    m.add_argument("--template", action="store_true")
    m.add_argument(
        "--demo", action="store_true", help="Write a synthetic constant example with no PM issues"
    )
    m.add_argument("--submission", type=Path)
    p.add_argument("--clock", choices=b.CLOCKS, default="header")
    p.add_argument("--out", type=Path, required=True)
    try:
        run(p.parse_args())
    except (OSError, csv.Error, ValueError) as err:
        print(err, file=sys.stderr)
        sys.exit(2)
