"""Score a forecast or replay a NOAA bulletin under a fixed decision clock.

Standard-library runner for the D4 and D5 deadline panels. No web access,
model fitting, source discovery or observation lookup during routing.
"""

import argparse
import csv
from datetime import datetime, timedelta
from functools import lru_cache
from hashlib import sha256
import io
import json
from math import fsum, sqrt
from pathlib import Path
import sys
from statistics import mean

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from value_rules import decimal_value

EXP = HERE.parent / "experiments"
KP, FLARE = EXP / "kp", EXP / "flare"
PANELS = {
    "2023-25": (
        "data",
        "panel.json",
        "27163b2aff5656311f2a61d42d22704da51819d5de7780668a61a3920799491f",
    ),
    "2026": (
        "data-2026",
        "later.json",
        "dbacb5be0c585cdfc9ad08b267ab424afa158811ac889618089e803f0f83b6b6",
    ),
}
FLARE_SEAL = "0920d9749a1978e51c239e0aadd6994f75839498420097496180ea32f09d0352"
WIRE = "87c1fbff7821cdf4df550fe78c561e5d369e95f5decf138157abe359d8851c1c"
DRAWS = "404bdefa48c049d5c535320fe7c9ea6420948c4817587df586ed9f0779516dfd"
CLOCKS = {"header": 0, "modified_5": 5, "wmo_0": 0, "wmo_1": 1, "wmo_5": 5, "wmo_60": 60}
EDGES = ((1, 0), (2, 1), (3, 2), (3, 0))
FORMAT = "%Y-%m-%dT%H:%M:%SZ"
HEADER = ["scheduled_utc", "target_utc", "issued_utc", "prediction"]
MAX_BYTES = 16 * 1024 * 1024


def need(ok, why):
    if not ok:
        raise ValueError(why)


def digest(b):
    return sha256(b).hexdigest()


def locked(file, expected):
    b = file.read_bytes()
    need(digest(b) == expected, "Changed reference file " + file.name)
    return b


def rows(b):
    return csv.DictReader(io.StringIO(b.decode("utf-8-sig"), newline=""), strict=True)


def stamp(t):
    return t.strftime(FORMAT)


def utc(s):
    t = datetime.strptime(s, FORMAT)
    need(stamp(t) == s, "Expected UTC with seconds and Z")
    return t


def schedule(task, period):
    """One target key per bin or day. The target calendar alone defines all slots."""
    start, n = (datetime(2023, 1, 1), 1096) if period == "2023-25" else (datetime(2026, 1, 1), 273)
    for i in range(n):
        d = start + timedelta(days=i)
        slots = [stamp(d - timedelta(minutes=m)) for m in [2850, 2130, 1410, 690]]
        block = (d.year - start.year) * 14 + (d.timetuple().tm_yday - 1) // 28
        for h in range(0, 24, 3) if task == "D4" else [0]:
            yield stamp(d + timedelta(hours=h)), slots, block


def write_template(path, grid):
    with path.open("x", encoding="utf8", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(HEADER)
        for target, slots, _ in grid:
            for slot in slots:
                w.writerow([slot, target, "", ""])


def number(task, s):
    return decimal_value(s, 9 if task == "D4" else 1)


def submission(task, grid, path):
    with path.open("rb") as f:
        b = f.read(MAX_BYTES + 1)
    need(len(b) <= MAX_BYTES, "Submission exceeds 16 MiB")
    r = csv.reader(io.StringIO(b.decode("utf-8-sig"), newline=""), strict=True)
    need(next(r, None) == HEADER, "Invalid submission header")
    allowed = {(s, t) for t, slots, _ in grid for s in slots}
    ans = {}
    for i, row in enumerate(r, 2):
        key = tuple(row[:2])
        need(
            len(row) == 4 and key in allowed and key not in ans,
            f"Malformed, repeated or off-grid row {i}",
        )
        s, t = key
        # Even a very late value may become usable at a later decision. A
        # submission starting in the preceding cycle is a different forecast.
        need(
            utc(s) - timedelta(hours=12) < utc(row[2]) < utc(t), f"Invalid posting time at row {i}"
        )
        ans[key] = (row[2], number(task, row[3]))
    return ans, digest(b)


def table(task, period, truth):
    if task == "D4":
        folder, name, seal = PANELS[period]
        file = "observations.csv" if truth else "updates.csv"
        lock = json.loads(locked(KP / name, seal))
        return locked(KP / folder / file, lock[file])
    file = "data/days.csv" if truth else "forecasts.csv"
    lock = json.loads(locked(FLARE / "panel.json", FLARE_SEAL))
    return locked(FLARE / file, lock[file])


def reference(task, period, grid, mode):
    wire = mode.startswith("wmo_")
    result = {}
    if task == "D4" and wire:
        b = locked(KP / "wire.csv", WIRE)
        copies = {r["scheduled_utc"]: r for r in rows(b) if r["state"] == "chosen"}
        for target, slots, _ in grid:
            for i, s in enumerate(slots):
                if s in copies:
                    r = copies[s]
                    key = f"day{2 - i // 2}_h{target[11:13]}"
                    result[s, target] = (max(r["issued_utc"], r["wmo_utc"]), int(r[key]) / 3)
    else:
        b = table(task, period, False)
        allowed = {(s, t) for t, slots, _ in grid for s in slots}
        for r in rows(b):
            key = (r["scheduled_utc"], r["target_utc"])
            if key not in allowed:
                continue
            if task == "D5":
                if r["state"] != "ok" or r["archive"] != ("iem" if wire else "ncei"):
                    continue
                v, aux = int(r["r3_pct"]) / 100, r["archive_utc"]
            else:
                if not r["kp_thirds"]:
                    continue
                v, aux = int(r["kp_thirds"]) / 3, r["modified_utc"]
            need(key not in result, "Ambiguous reference")
            issue = r["issued_utc"]
            result[key] = (issue if mode == "header" else max(issue, aux), v)
    return result, digest(b)


def route(slots, target, entries, delay, backup):
    """Latest eligible scheduled cycle, not the last arrival or a future cycle."""
    choices = []
    for i, s in enumerate(slots):
        due = stamp(utc(s) + timedelta(minutes=delay))
        posted, v = entries.get((s, target), (None, None))
        chosen = -1
        origin = None
        effective = backup
        for j in range(i, -1, -1):
            item = entries.get((slots[j], target))
            if item and item[0] <= due:
                chosen = j
                origin, effective = item
                break
        direct = v if chosen == i else None
        choices.append(
            dict(
                deadline_utc=due,
                available_utc=posted,
                submitted=v,
                direct=direct,
                source=chosen,
                source_available_utc=origin,
                complete=effective,
            )
        )
    return choices


def labels(task, period, grid):
    b = table(task, period, True)
    y = {
        r["target_utc"]: (int(r["kp_thirds"]) / 3, False)
        if task == "D4"
        else (int(r["flux"]), bool(int(r["uncertain"])))
        for r in rows(b)
    }
    return [y[t] for t, _, _ in grid], digest(b)


@lru_cache(maxsize=4)
def draws(task, period):
    raw = locked(HERE / "bulletin_draws.csv", DRAWS)
    mult = []
    for r in rows(raw):
        if (r["task"], r["period"]) == (task, period):
            v = tuple(map(int, r["multiplicities"].split()))
            need(
                int(r["draw"]) == len(mult) and len(v) == (42 if period == "2023-25" else 10),
                "Draw index",
            )
            mult.append(v)
    need(len(mult) == 10000, "Bootstrap size")
    return mult


def qtile(points, p):
    z = (len(points) - 1) * p
    j = int(z)
    return points[j] + (z - j) * (points[j + 1] - points[j])


def interval(groups, active, mult):
    if len(active) < 2:
        return {}
    # Each block contributes both a numerator and its actual eligible count.
    # Repeated draws of a block repeat the whole set of physical targets.
    nums = [fsum(g) for g in groups]
    den = [len(g) for g in groups]
    tot, n = fsum(nums), sum(den)
    drop = [(tot - u) / (n - v) for u, v in zip(nums, den)]
    out = {"delete_min": min(drop), "delete_max": max(drop)}
    bs = []
    for draw in mult:
        count = sum(map(int.__mul__, draw, den))
        if count:
            bs.append(fsum(map(float.__mul__, nums, draw)) / count)
    if len(bs) >= 0.95 * len(mult):
        bs.sort()
        out.update(low=qtile(bs, 0.025), high=qtile(bs, 0.975))
    return out


def loss(task, x, y):
    return abs(x - y) if task == "D4" else (x - y) ** 2


def stats(task, xy):
    n = len(xy)
    if not n:
        return dict(n=0)
    event = lambda y: y >= 5 if task == "D4" else bool(y)
    thresholds = [5] if task == "D4" else [0.05, 0.1, 0.2, 0.5]
    result = {
        "n": n,
        "positive": sum(event(y) for _, y in xy),
        "score": fsum(loss(task, x, y) for x, y in xy) / n,
    }
    if task == "D4":
        result["rmse"] = sqrt(fsum((x - y) ** 2 for x, y in xy) / n)
    else:
        result["mean_probability"] = mean(x for x, _ in xy)
    result["alerts"] = []
    for c in thresholds:
        hits = sum(x >= c and event(y) for x, y in xy)
        fp = sum(x >= c and not event(y) for x, y in xy)
        miss = result["positive"] - hits
        result["alerts"].append(
            dict(
                threshold=c,
                hits=hits,
                false_alarms=fp,
                misses=miss,
                correct_negatives=n - hits - fp - miss,
            )
        )
    return result


def compare(task, grid, targets, a, b, mult):
    """A minus B. Hold the physical target and its label fixed in both arms."""
    groups = [[] for _ in mult[0]]
    active = set()
    u, v = [], []
    lower, upper = [], []
    unknown = active_unknown = changed = 0
    for (_, _, j), (y, amb), p, q in zip(grid, targets, a, b):
        if p is None or q is None:
            continue
        u.append((p, y))
        v.append((q, y))
        if p != q:
            changed += 1
            active.add(j)
        d = loss(task, p, y) - loss(task, q, y)
        groups[j].append(d)
        if task == "D5":
            if amb:
                unknown += 1
                active_unknown += int(p != q)
                alt = loss(task, p, 1 - y) - loss(task, q, 1 - y)
                lower.append(min(d, alt))
                upper.append(max(d, alt))
            else:
                lower.append(d)
                upper.append(d)
    n = len(u)
    out = dict(
        n=n,
        changed=changed,
        active_blocks=len(active),
        net_loss_blocks=sum(abs(fsum(g)) > 1.0e-12 for g in groups),
        a=stats(task, u),
        b=stats(task, v),
    )
    if n:
        out.update(delta=fsum(fsum(g) for g in groups) / n, **interval(groups, active, mult))
        if task == "D5":
            out["catalog_bounds"] = dict(
                ambiguous=unknown,
                active=active_unknown,
                minimum=fsum(lower) / n,
                maximum=fsum(upper) / n,
            )
    return out


def report(task, period, mode, grid, streams, backup, identities):
    # Freeze all decisions in memory before reading any target values.
    mult = draws(task, period)
    delay = CLOCKS[mode]
    decisions = {
        name: [route(s, t, data, delay, backup) for t, s, _ in grid]
        for name, data in streams.items()
    }
    targets, h = labels(task, period, grid)
    info = dict(
        task=task,
        period=period,
        clock=mode,
        delay_minutes=delay,
        backup=backup,
        metric="MAE (Kp)" if task == "D4" else "Brier (GOES X1+ peak day)",
        sign="A minus B, negative favors A",
        schedule=len(grid) * 4,
        targets=len(grid),
        blocks=len(mult[0]),
        draws=len(mult),
        sha256=dict(**identities, labels=h, block_draws=DRAWS),
        scores=[],
        contrasts=[],
    )
    arrays = {}
    for name, d in decisions.items():
        for i in range(4):
            r = [row[i] for row in d]
            row = dict(
                model=name,
                cycle=i,
                submitted=sum(z["submitted"] is not None for z in r),
                on_time=sum(z["source"] == i for z in r),
                carried=sum(0 <= z["source"] < i for z in r),
                backup=sum(z["source"] < 0 for z in r),
            )
            row["late"] = row["submitted"] - row["on_time"]
            for support in ("direct", "complete"):
                arr = [z[support] for z in r]
                arrays[name, i, support] = arr
                row[support] = stats(
                    task, [(x, y) for x, (y, _) in zip(arr, targets) if x is not None]
                )
            info["scores"].append(row)
    for support in ("direct", "complete"):

        def gap(a, i, b, j):
            obj = compare(task, grid, targets, arrays[a, i, support], arrays[b, j, support], mult)
            info["contrasts"].append(
                dict(a_model=a, a_cycle=i, b_model=b, b_cycle=j, support=support, **obj)
            )

        for name in streams:
            for i, j in EDGES:
                gap(name, i, name, j)
        if "candidate" in streams:
            for i in range(4):
                gap("candidate", i, "reference", i)
    return info, decisions


def write(out, grid, info, decisions):
    raw = json.dumps(info, indent=2, allow_nan=False) + "\n"
    out.mkdir(parents=True, exist_ok=False)
    with (out / "decisions.csv").open("x", encoding="utf8", newline="") as f:
        fields = [
            "model",
            "target_utc",
            "cycle",
            "scheduled_utc",
            "deadline_utc",
            "available_utc",
            "submitted",
            "direct",
            "source",
            "source_available_utc",
            "complete",
        ]
        w = csv.DictWriter(f, fields, lineterminator="\n")
        w.writeheader()
        for name, d in decisions.items():
            for (t, slots, _), r in zip(grid, d):
                for i, z in enumerate(r):
                    w.writerow(dict(model=name, target_utc=t, cycle=i, scheduled_utc=slots[i], **z))
    (out / "scores.json").write_bytes(raw.encode())


def run(args):
    task, period = args.task, args.period
    grid = list(schedule(task, period))
    if args.template:
        write_template(args.out, grid)
        return
    mode = args.clock or ("header" if task == "D4" else "wmo_5")
    backup = (
        number(task, args.backup) if args.backup is not None else (2.0 if task == "D4" else 0.05)
    )
    data, h = reference(task, period, grid, mode)
    streams = dict(reference=data)
    ids = dict(reference=h)
    if args.submission:
        streams["candidate"], ids["submission"] = submission(task, grid, args.submission)
    if args.constant is not None:
        v = number(task, args.constant)
        streams["candidate"] = {(s, t): (s, v) for t, slots, _ in grid for s in slots}
        ids["constant_on_schedule"] = digest(str(v).encode())
    info, decisions = report(task, period, mode, grid, streams, backup, ids)
    write(args.out, grid, info, decisions)
    print(f"{task} {period} {mode} | {info['metric']} | A minus B")
    for r in info["contrasts"]:
        if r["a_cycle"] != 3:
            continue
        if r["a_model"] == r["b_model"] and r["b_cycle"] != 2:
            continue
        z = "no overlap" if not r["n"] else f"{r['delta']:+.6f}"
        if "low" in r:
            z += f" [{r['low']:+.6f}, {r['high']:+.6f}]"
        print(r["support"], r["a_model"], r["a_cycle"], "-", r["b_model"], r["b_cycle"], r["n"], z)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--task", choices=["D4", "D5"], required=True)
    p.add_argument(
        "--period", choices=list(PANELS), required=True, help="2026 means Jan through Sep only"
    )
    p.add_argument("--clock", choices=list(CLOCKS), help="Default header for D4, wmo_5 for D5")
    p.add_argument("--backup", help="Common fallback, default Kp 2 or probability 0.05")
    p.add_argument(
        "--out", type=Path, required=True, help="New directory, or new CSV path with --template"
    )
    group = p.add_mutually_exclusive_group()
    group.add_argument(
        "--template", action="store_true", help="Write a blank CSV without loading any inputs"
    )
    group.add_argument("--submission", type=Path, help="Score a sparse CSV against the reference")
    group.add_argument("--constant", help="Add a constant posted at every nominal slot")
    try:
        run(p.parse_args())
    except (OSError, csv.Error, ValueError) as e:
        p.error(str(e))
