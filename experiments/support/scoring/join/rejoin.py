"""Audit erasure counts after discarding one link. Offline CPython 3.11."""

from collections import defaultdict
import csv
import io
import json
import hashlib
import sys
from fractions import Fraction as Q
from zipfile import ZipFile
from pathlib import Path

HERE = Path(__file__).resolve().parent
PANELS = ("N96", "B01", "B13", "N15", "N24")
COUNTS = (6072, 3356, 4574, 2880, 981)
RESOLUTIONS = ("gain", "errors", "reading")
RATES = (0, 1, 5, 10, 25, 100)
SIDES = ("lower", "actual", "upper")
LOCK = "c292137d978e1285d38ad77dab8d3e004a34e022ff9079e66c274fb4d7666050"


def require(ok, what):
    if not ok:
        raise ValueError(str(what))


def sha(b):
    return hashlib.sha256(b).hexdigest()


def read(buf, k):
    with ZipFile(io.BytesIO(buf)) as z:
        return z.read(k)


def parse(b):
    return list(csv.DictReader(io.StringIO(b.decode())))


def archive(b, k):
    return parse(read(b, k))


def text(rows):
    s = io.StringIO()
    out = csv.DictWriter(s, fieldnames=list(rows[0]), lineterminator="\n")
    out.writeheader()
    out.writerows(rows)
    return s.getvalue().encode()


def inputs(src):
    lock = (HERE / "lock.json").read_bytes()
    require(sha(lock) == LOCK, "audit lock")
    meta = json.loads(lock)
    require(sha((HERE / "PLAN.md").read_bytes()) == meta["plan"], "plan")
    data = src.read_bytes()
    require(sha(data) == meta["kit"], "Horizons study")
    return read(read(data, "SpaceWx-Bench-Records.zip"), "inputs.zip"), read(
        data, "tables.zip"
    )


def scored(raw, panel):
    labels = {
        r["day"]: int(r["flux"]) * 2 for r in archive(raw, "target.csv") if r["flux"]
    }
    days = defaultdict(dict)
    reading = {}
    for r in archive(raw, panel + "-base.csv"):
        if r["active"] != "1" or r["target"] not in labels:
            continue
        y = labels[r["target"]]
        d = r["day"]
        j = int(r["step"]) - 1
        x, f = int(r["x"]), int(r["raw"])
        require(
            0 <= j < 3 and j not in days[d] and r["forecast"] == r["observation"],
            "report",
        )
        require(reading.setdefault(d, x) == x, "reading")
        change = (x - 2 * int(r["prior"])) * (f - x) if r["prior"] else 0
        cand = f if change > 0 else x if change < 0 else (x + f) // 2
        require(cand == int(r["direction"]), "prediction")
        days[d][j] = (abs(y - x), abs(y - cand))
    dates = sorted(d for d, v in days.items() if len(v) == 3)
    errors = [[days[d][j] for j in range(3)] for d in dates]
    return dates, [reading[d] for d in dates], errors


def groups(dates, readings, errors, fixed, depth):
    # Keyed by retained fields. All other assignments are free in each group.
    out = defaultdict(list)
    for i, t in enumerate(errors):
        ref, update = [sum(t[j][a] for j in range(3) if j != fixed) for a in (0, 1)]
        key = (dates[i][:7], ref - update, ref, readings[i])[: 2 + depth]
        out[key].append(i)
    return list(out.values())


def assign(groups, anchor, focus, n, upper):
    origin = list(range(n))
    for group in groups:
        if len(group) < 2:
            continue
        slots = sorted(group, key=lambda i: (anchor[i], i))
        sources = sorted(group, key=lambda i: ((-1 if upper else 1) * focus[i], i))
        for i, j in zip(slots, sources, strict=True):
            origin[i] = j
    return origin


def series(vals):
    res = [sum(vals)]
    for g in sorted(vals, reverse=True):
        res.append(res[-1] - max(g, 0))
    return res


def first(vals):
    return next(i for i, v in enumerate(vals) if v <= 0)


def remaining(total, focus, k, a, b):
    seq = sorted(
        range(len(total)), key=lambda i: a * total[i] + b * focus[i], reverse=True
    )
    lost = [i for i in seq[:k] if a * total[i] + b * focus[i] > 0]
    return (
        sum(total) - sum(total[i] for i in lost),
        sum(focus) - sum(focus[i] for i in lost),
    )


def tie(total, focus, k):
    # First nonpositive point on the path from equal weights to focus.
    p, q = remaining(total, focus, k, 1, 0)
    if p <= 0:
        return "initial"
    p, q = remaining(total, focus, k, 0, 1)
    if q > 0:
        return "never"
    while True:
        require(p > 0 and q <= 0, "tie inputs")
        r, s = remaining(total, focus, k, -q, p)
        score = p * s - q * r
        if not score:
            return str(Q(p - q, p - 3 * q))
        require(score < 0 and r > 0 and s < 0, "descent")
        p, q = r, s


def build(src):
    raw, tables = inputs(src)

    def relevant(name):
        return [
            r
            for r in archive(tables, "solar/" + name + ".csv")
            if all(
                r[k] == v
                for k, v in zip(
                    ("scope", "rule", "reference", "contract"),
                    ("triples", "direction", "x", "T"),
                )
            )
        ]

    known = {(r["panel"], r["lead"]): int(r["first"]) for r in relevant("crossings")}
    witnesses = {
        (r["panel"], r["lead"], int(r["percent"])): r["final_exact"]
        for r in relevant("witnesses")
    }
    moves, bounds, ranges, grid = [], [], [], []
    for panel, n in zip(PANELS, COUNTS, strict=True):
        dates, rr, err = scored(raw, panel)
        require(n == len(dates), "counts")
        leads = (7, 31, 55) if panel[0] == "B" else (21, 45, 69)
        gains = [[v[k][0] - v[k][1] for v in err] for k in range(3)]
        total = list(map(sum, zip(*gains)))
        for lead, vals in zip((*leads, "pool"), (*gains, total), strict=True):
            require(first(series(vals)) == known[panel, str(lead)], (panel, lead))
        for fixed in range(3):
            anchor = gains[fixed]
            for depth, resolution in enumerate(RESOLUTIONS):
                buckets = groups(dates, rr, err, fixed, depth)
                for h, lead in enumerate(leads):
                    common = dict(
                        panel=panel,
                        n=n,
                        fixed=leads[fixed],
                        emphasized=lead,
                        resolution=resolution,
                    )
                    f = gains[h]
                    focus0 = {}
                    for side in SIDES:
                        origin = (
                            assign(buckets, anchor, f, n, side == "upper")
                            if side != "actual" and h != fixed
                            else list(range(n))
                        )
                        focus0[side] = [f[i] for i in origin]
                        if side != "actual":
                            moves.extend(
                                dict(
                                    **common,
                                    side=side,
                                    slot=dates[i],
                                    take_pair_from=dates[j],
                                )
                                for i, j in enumerate(origin)
                                if i != j
                            )
                    for mult in (1, 2, 3):
                        curves = {
                            s: series(
                                [
                                    t + (mult - 1) * v
                                    for t, v in zip(total, z, strict=True)
                                ]
                            )
                            for s, z in focus0.items()
                        }
                        lo, obs, hi = [curves[s] for s in SIDES]
                        require(
                            all(
                                u <= v <= w for u, v, w in zip(lo, obs, hi, strict=True)
                            ),
                            "range",
                        )
                        largest = max(y - x for x, y in zip(lo, hi, strict=True))
                        k0 = next(i for i in range(n + 1) if hi[i] - lo[i] == largest)
                        den = 2 * n * (mult + 2)
                        ranges.append(
                            dict(
                                **common,
                                multiple=mult,
                                lower_first=first(lo),
                                actual_first=first(obs),
                                upper_first=first(hi),
                                ambiguity=first(hi) - first(lo),
                                max_range=str(Q(largest, den)),
                                earliest_k=k0,
                                denominator=den,
                                low=lo[k0],
                                actual=obs[k0],
                                high=hi[k0],
                            )
                        )
                        for rate in RATES:
                            k = rate * n // 100
                            grid.append(
                                dict(
                                    **common,
                                    multiple=mult,
                                    rate=rate,
                                    k=k,
                                    denominator=den,
                                    low=lo[k],
                                    actual=obs[k],
                                    high=hi[k],
                                )
                            )
                    for rate in RATES:
                        k = rate * n // 100
                        a, b, c = [tie(total, focus0[s], k) for s in SIDES]
                        if b not in ("initial", "never"):
                            require(b == witnesses[panel, str(lead), rate], "prior tie")
                        else:
                            require(
                                (panel, str(lead), rate) not in witnesses,
                                "prior pass or fail",
                            )
                        bounds.append(
                            dict(**common, rate=rate, k=k, lower=a, actual=b, upper=c)
                        )
        print("Scored", panel, n, flush=True)
    return {
        "moves.csv": text(moves),
        "bounds.csv": text(bounds),
        "ranges.csv": text(ranges),
        "grid.csv": text(grid),
    }


def run(src, out):
    files = build(src)
    out.mkdir(exist_ok=False)
    for k, b in files.items():
        (out / k).write_bytes(b)
        print(k, len(b), sha(b))


if __name__ == "__main__":
    if len(sys.argv) != 3:
        raise SystemExit("python -IBS rejoin.py SpaceWx-Bench-Horizons.zip new-output")
    run(Path(sys.argv[1]), Path(sys.argv[2]))
