"""Independent day-wise calculations for the two-target file sensitivity study.

Read the released bulletin fields directly. Enumerate every single insertion,
test actual IEM recoveries, and provide the schedule for an independent audit.
"""

import argparse
from collections import defaultdict
import csv
from datetime import datetime, timedelta, timezone
from hashlib import sha256
from itertools import product
from pathlib import Path

KP = Path(__file__).resolve().parent
F = KP.parent / "flare"
PHASE = {"2023-25": ("data", "2023-01-01", 1096), "2026": ("data-2026", "2026-01-01", 273)}
HOURS = 12 * 3600
EDGES = [(1, 0), (2, 1), (3, 2), (3, 0)]
BASE = (6,) * 8 + (5,)
DESIGN = "5134e65d7fba5a5cc1f0c0f1300aaf4454906bbfd67d293fba361d1948f8cd5e"


def require(v, msg):
    if not v:
        raise ValueError(msg)


def read(file):
    with file.open("r", encoding="utf8", newline="") as f:
        yield from csv.DictReader(f, strict=True)


def utc(t):
    return t.isoformat().replace("+00:00", "Z")


def parse(t):
    return datetime.fromisoformat(t.replace("Z", "+00:00"))


def delay(nominal, header):
    d = int((parse(header) - parse(nominal)).total_seconds())
    return min(4, max(0, (d + HOURS - 1) // HOURS))


def choose(lags, j):
    for i in range(j, -1, -1):
        if lags[i] <= j - i:
            return i
    return 4


def load(phase):
    require(sha256((KP / "shared_recovery.md").read_bytes()).hexdigest() == DESIGN, "Protocol")
    require(
        sha256((KP / "wire.csv").read_bytes()).hexdigest()
        == "87c1fbff7821cdf4df550fe78c561e5d369e95f5decf138157abe359d8851c1c",
        "Second archive",
    )
    name, day, n = PHASE[phase]
    wire = {r["scheduled_utc"]: r for r in read(KP / "wire.csv") if r["state"] == "chosen"}
    kp = {(r["scheduled_utc"], r["target_utc"]): r for r in read(KP / name / "updates.csv")}
    gfz = {r["target_utc"]: int(r["kp_thirds"]) for r in read(KP / name / "observations.csv")}
    dgd = {r["target_utc"]: int(r["estimated_thirds"]) for r in read(KP / "estimated.csv")}
    reports = {
        (r["archive"], r["scheduled_utc"], r["target_utc"]): r for r in read(F / "forecasts.csv")
    }
    flare = {r["target_utc"]: 100 * int(r["flux"]) for r in read(F / "data/days.csv")}
    items = []
    late = {}
    recover = {}
    for d in range(n):
        midnight = datetime.fromisoformat(day).replace(tzinfo=timezone.utc) + timedelta(days=d)
        bins = [utc(midnight + timedelta(hours=h)) for h in range(0, 24, 3)]
        outcomes = {
            a: tuple(val[t] for t in bins) + (flare[bins[0]],)
            for a, val in [("gfz", gfz), ("dgd", dgd)]
        }
        names = []
        retained = []
        second = []
        lags = []
        keys = []
        for j in range(4):
            slot = utc(midnight + timedelta(hours=12 * j - 48, minutes=30))
            names.append(slot)
            r = reports["ncei", slot, bins[0]]
            k = [kp[slot, t] for t in bins]
            require(
                all(m["issued_utc"] == r["issued_utc"] and int(m["cycle"]) == j for m in k),
                "Conflicting archive clocks",
            )
            h = delay(slot, r["issued_utc"]) if r["issued_utc"] else None
            require(late.setdefault(slot, h) == h, "Inconsistent file")
            retained.append(
                tuple(int(m["kp_thirds"]) for m in k) + (int(r["r3_pct"]),)
                if h is not None
                else None
            )
            lags.append(4 if h is None else h)
            u = reports["iem", slot, bins[0]]
            require((slot in wire) == (u["state"] == "ok"), "Joint restoration support")
            other = None
            if h is None and slot in wire:
                z = wire[slot]
                require(
                    z["member"] == u["message"]
                    and u["issued_utc"] == z["issued_utc"]
                    and z["wmo_utc"] == u["archive_utc"],
                    "Message identity",
                )
                lag = delay(slot, u["issued_utc"])
                require(recover.setdefault(slot, lag) == lag, "Mixed delivery")
                other = tuple(int(z[f"day{2 - j // 2}_h{b:02}"]) for b in range(0, 24, 3)) + (
                    int(u["r3_pct"]),
                )
            second.append(other)
            keys.append(tuple("Kp/" + t for t in bins) + ("flare/" + bins[0],))
        retained.append(BASE)
        anchors = [retained[choose(lags, j)] for j in range(4)]
        items.append(
            dict(
                slots=names,
                lag=lags,
                kept=retained,
                archive=second,
                anchor=anchors,
                outcomes=outcomes,
                ids=keys[0],
            )
        )
    require(len(late) == 2 * n + 2 and len(wire) == 2043, "Unique source counts")
    return items, late, recover


def loss(x, y):
    return sum(abs(a - b) for a, b in zip(x[:8], y[:8])), (x[8] - y[8]) ** 2


def limits(base, domain):
    if domain == "full":
        return (0,) * 9, (27,) * 8 + (100,)
    return (
        tuple(max(0, v - 3) for v in base[:8]) + (max(0, base[8] - 10),),
        tuple(min(27, v + 3) for v in base[:8]) + (min(100, base[8] + 10),),
    )


def extrema(ref, y):
    lo, hi = ref
    nearest = tuple(min(b, max(a, t)) for a, b, t in zip(lo, hi, y))
    far = tuple(a if abs(a - t) >= abs(b - t) else b for a, b, t in zip(lo, hi, y))
    return loss(nearest, y), loss(far, y)


def scores(item, label, domain, restored=False):
    y = item["outcomes"][label]
    values = []
    for j, base in enumerate(item["kept"]):
        copy = base
        if base is None and restored:
            copy = item["archive"][j]
        if copy is not None:
            q = loss(copy, y)
            values.append((q, q))
        else:
            values.append(extrema(limits(item["anchor"][j], domain), y))
    return values


def range_of(lags, costs, new, old):
    a, b = choose(lags, new), choose(lags, old)
    if a == b:
        return (0, 0, 0, 0)
    return (
        costs[a][0][0] - costs[b][1][0],
        costs[a][1][0] - costs[b][0][0],
        costs[a][0][1] - costs[b][1][1],
        costs[a][1][1] - costs[b][0][1],
    )


def add(a, b):
    return tuple(x + y for x, y in zip(a, b))


def sub(a, b):
    return tuple(x - y for x, y in zip(a, b))


def initial(v):
    return v[0], v[2]


def flips(v, base, k):
    x = base[2 * k]
    return v[2 * k] * x < 0 if x > 0 else v[2 * k + 1] * x < 0


def study(items, late, recover, label, domain, new, old):
    zero = (0, 0, 0, 0)
    reference = zero
    observed = zero
    outside = [set(), set()]
    delta = defaultdict(lambda: zero)
    measured = defaultdict(lambda: zero)
    for item in items:
        lags = item["lag"]
        cost = scores(item, label, domain)
        actual = scores(item, label, domain, True)
        base = range_of(lags, cost, new, old)
        reference = add(reference, base)
        restored = lags.copy()
        for j, f in enumerate(item["slots"]):
            if late[f] is not None:
                continue
            for v in range(4):
                x = lags.copy()
                x[j] = v
                delta[f, v] = add(delta[f, v], sub(range_of(x, cost, new, old), base))
            if f not in recover:
                continue
            restored[j] = recover[f]
            hypothetical = lags.copy()
            hypothetical[j] = recover[f]
            z = range_of(hypothetical, actual, new, old)
            measured[f] = add(measured[f], sub(z, base))
            lower, upper = limits(item["anchor"][j], domain)
            for h, p in enumerate(item["archive"][j]):
                if not lower[h] <= p <= upper[h]:
                    outside[int(h == 8)].add(f)
        observed = add(observed, range_of(restored, actual, new, old))
    require(
        reference[0] == reference[1]
        and reference[2] == reference[3]
        and observed[0] == observed[1]
        and observed[2] == observed[3],
        "Complete service",
    )
    single = {z: add(reference, change) for z, change in delta.items()}
    selected = {z: add(reference, change) for z, change in measured.items()}
    require(
        len(single) == sum(t is None for t in late.values()) * 4 and len(selected) == len(recover),
        "Single intervention roster",
    )
    K, F = [{z for z, v in single.items() if flips(v, reference, k)} for k in range(2)]
    kk, ff = {f for f, _ in K}, {f for f, _ in F}
    actual_k, actual_f = [
        {f for f, v in selected.items() if flips(v, reference, k)} for k in range(2)
    ]
    tied = [sum(r[2 * k] == 0 or r[2 * k + 1] == 0 for r in single.values()) for k in range(2)]
    lows = [min([reference[i]] + [x[i] for x in single.values()]) for i in (0, 2)]
    highs = [max([reference[i]] + [x[i] for x in single.values()]) for i in (1, 3)]
    return dict(
        n=len(items),
        absent=len(single) // 4,
        restored=len(recover),
        kp_sum=reference[0],
        flare_sum=reference[2],
        kp_files=len(kk),
        flare_files=len(ff),
        intersect=len(kk & ff),
        common_files=len({s for s, _ in K & F}),
        kp_pairs=len(K),
        flare_pairs=len(F),
        joint_pairs=len(K & F),
        kp_zero_endpoints=tied[0],
        flare_zero_endpoints=tied[1],
        kp_min=lows[0],
        kp_max=highs[0],
        flare_min=lows[1],
        flare_max=highs[1],
        real_kp_flips=len(actual_k),
        real_flare_flips=len(actual_f),
        real_joint_flips=len(actual_k & actual_f),
        outside_kp=len(outside[0]),
        outside_flare=len(outside[1]),
        outside_either=len(outside[0] | outside[1]),
        restored_kp_sum=observed[0],
        restored_flare_sum=observed[2],
    )


def run(out):
    rows = []
    for phase in PHASE:
        inputs = load(phase)
        for label, domain, (j, i) in product(("gfz", "dgd"), ("full", "restricted"), EDGES):
            record = study(*inputs, label, domain, j, i)
            rows.append(dict(period=phase, product=label, domain=domain, new=j, old=i, **record))
    with out.open("x", encoding="utf8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    print(len(rows), "complete recovery settings")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("out", type=Path)
    run(p.parse_args().out)
