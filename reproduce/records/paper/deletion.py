"""Compare grouped removal of evaluation cases with losing a forecast input.

See BASELINE.md for the exact conditions. Only the two complete GB schedules
and their individual years and year omissions are used. No fitting or downloads.
"""

from argparse import ArgumentParser
from collections import defaultdict
import csv
from datetime import date, datetime, timedelta
from hashlib import sha256
import io
import json
from pathlib import Path
import sys
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parent
KIT = "SpaceWx-Bench-Records.zip"
PINS = {
    KIT: "caae96368b06266abff10c6b421e4a7b508e170b20a700dbab0b82d39de03ecb",
    "inputs.zip": "3bf94cce9338ba0988837a30cea69e15716ed48dea04ec05cd2eb008e79abcee",
    "tables.zip": "73dac3c64c24e305d44243b08715151878c2297ac0ca20832fe7080db1978ef3",
}
START = date(2022, 1, 1)
STOP = date(2026, 1, 1)
DAY = timedelta(days=1)
PANELS = {"GB12": range(2, 14), "GB3": (2, 7, 13)}
YEARS = tuple(map(str, range(2022, 2026)))
SPLITS = ("main", *YEARS, *("omit" + y for y in YEARS))


def check(v, name):
    if not v:
        raise ValueError(name)


def verified(name, data):
    check(sha256(data).hexdigest() == PINS[name], "different edition of " + name)
    return data


def member(root, name):
    if root is None:
        with ZipFile(io.BytesIO(verified(KIT, (ROOT / KIT).read_bytes()))) as kit:
            data = kit.read(name)
    else:
        data = (root / name).read_bytes()
    return ZipFile(io.BytesIO(verified(name, data)))


def rows(z, name):
    with z.open(name + ".csv") as f:
        yield from csv.DictReader(io.TextIOWrapper(f, encoding="utf8", newline=""))


def settlement_count(d):
    # Final Sunday of March and October. Only 2022 to January 2026 in this check.
    if d.weekday() == 6 and d.day >= 25:
        if d.month == 3:
            return 46
        if d.month == 10:
            return 50
    return 48


def sources(root):
    forecast = {}
    groups = defaultdict(dict)
    with member(root, "inputs.zip") as z:
        for r in rows(z, "NDFD"):
            t = datetime.fromisoformat(r["publishTime"])
            d = t.date()
            if START - DAY <= d < STOP:
                target = date.fromisoformat(r["forecastDate"])
                check(
                    t.utcoffset() == timedelta()
                    and t <= t.replace(hour=18, minute=0, second=0, microsecond=0)
                    and 2 <= (target - d).days <= 14,
                    "issue clock",
                )
                check((d, target) not in forecast, "ambiguous forecast")
                forecast[d, target] = int(r["demand"])
        for r in rows(z, "INDO"):
            d = date.fromisoformat(r["settlementDate"])
            if START + 2 * DAY <= d < STOP + 13 * DAY:
                p = int(r["settlementPeriod"])
                check(
                    p not in groups[d] and 1 <= p <= settlement_count(d),
                    "settlement period",
                )
                groups[d][p] = int(r["demand"])
    peak = {
        k: max(g.values()) for k, g in groups.items() if len(g) == settlement_count(k)
    }
    check(
        len(forecast) == 1462 * 13 and len(peak) == 1461 + 11 - 4, "historical coverage"
    )
    return forecast, peak


def actual_records(forecast, peak, leads):
    gains = {}
    for i in range((STOP - START).days):
        d = START + DAY * i
        parts = []
        for h in leads:
            t = d + DAY * h
            a, b = forecast[d - DAY, t], forecast[d, t]
            if t in peak:
                parts.append(abs(a - peak[t]) - abs(b - peak[t]))
        gains[d.isoformat()] = sum(parts), len(parts)
    return gains


def wanted(s, d):
    if s == "main":
        return True
    if s.startswith("omit"):
        return not d.startswith(s[4:])
    return d.startswith(s)


def released(root):
    stored = defaultdict(dict)
    with member(root, "tables.zip") as z:
        for group, contract, key, col in [
            ("coefficients", "P", "end", "r1"),
            ("curves", "T", "k", "damage2"),
            ("curves", "P", "k", "damage2"),
        ]:
            for r in rows(z, "primary/" + group):
                if r["scope"] in SPLITS and r["contract"] == contract:
                    idx = r["panel"], r["scope"], group, contract
                    item = r[key] if key == "end" else int(r[key])
                    check(item not in stored[idx], "duplicate row")
                    stored[idx][item] = int(r[col])
        for r in rows(z, "primary/stress"):
            if r["scope"] in SPLITS and r["contract"] in ("P", "T"):
                idx = r["panel"], r["scope"], "levels", r["contract"]
                check(idx not in stored, "duplicate service")
                stored[idx] = r
    return stored


def paired(p, s, raw, stored):
    # Removing uses on a date and abstaining in favor of the reference have the same numerator.
    days = {d: v for d, v in raw.items() if wanted(s, d)}
    n = len(days)
    G = sum(g for g, m in days.values())
    N = sum(m for g, m in days.values())
    check(
        {d: 2 * g for d, (g, m) in days.items()} == stored[p, s, "coefficients", "P"],
        "every singleton",
    )
    positive = sorted(
        [d for d in days if days[d][0] > 0], key=lambda d: (-days[d][0], d)
    )
    nominal, remaining = G, N
    curve = []
    retained = []
    for k in range(n + 1):
        if k and k <= len(positive):
            g, m = days[positive[k - 1]]
            nominal -= g
            remaining -= m
        curve.append(nominal)
        retained.append(remaining)
    check(
        {j: 2 * (G - g) for j, g in enumerate(curve)} == stored[p, s, "curves", "T"],
        "all temporary numerators",
    )
    delete = next((i for i, g in enumerate(curve) if g <= 0 and retained[i] > 0), None)
    crossings = {}
    for service in ("P", "T"):
        row = stored[p, s, "levels", service]
        check(
            (n, N, 2 * G)
            == tuple(int(row[f]) for f in ("batches", "scored", "initial2")),
            "record totals",
        )
        gains = stored[p, s, "curves", service]
        check(set(gains) == set(range(n + 1)), "budget coverage")
        first = next((j for j in range(n + 1) if gains[j] >= 2 * G), None)
        check(first == (int(row["first"]) if row["first"] else None), "erasure point")
        crossings[service] = first
    check(delete == crossings["T"] and delete is not None, "nonempty first witness")
    return dict(
        panel=p,
        scope=s,
        scored=N,
        releases=n,
        grouped_deletion=delete,
        scores_left_at_crossing=retained[delete],
        remaining_sum=curve[delete],
        temporary=crossings["T"],
        permanent=crossings["P"],
    )


def compare(root=None):
    forecast, peak = sources(root)
    stored = released(root)
    results = []
    for p, leads in PANELS.items():
        facts = actual_records(forecast, peak, leads)
        results.extend(paired(p, s, facts, stored) for s in SPLITS)
    return dict(
        records=results,
        singletons=sum(x["releases"] for x in results),
        numerators=sum(x["releases"] + 1 for x in results),
        calendar_splits=len(results),
        coincident_first_counts=sum(
            x["grouped_deletion"] == x["permanent"] for x in results
        ),
        note="Overlapping schedules. N is fixed under loss, changes under deletion. Each crossing leaves a nonempty deletion sample.",
    )


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument(
        "--records", type=Path, help="directory containing the two pinned study inputs"
    )
    args = parser.parse_args()
    result = compare(args.records)
    sys.stdout.buffer.write(
        (json.dumps(result, sort_keys=True, indent=2) + "\n").encode()
    )
