"""Read a graded Kp submission from outside the scorer. Uses only the standard library.

Read the pinned bulletin/observation tables instead of any scorer cache.
Enumerate local survival patterns and optimize in reverse time directly on
gains. No model is loaded and no benchmark module is imported here.
"""
import argparse
from collections import defaultdict
import csv
from datetime import datetime, timedelta
import gzip
import hashlib
import io
import json
import math
from pathlib import Path
from zipfile import ZipFile

PIN = "dfa2e784c7f0e8159a456201cf639d88fcb2bd4a70d1b611d8038a3557065c10"
CLOCKS = ("header", "modified", "wmo")
LEADS = (24, 48, 72)
PERIODS = (("2025-02-01", "2026-01-01"), ("2026-01-01", "2026-10-01"))
SCALE = 10**11


def check(condition, part):
    if not condition:
        raise ValueError(part)


def rows(data):
    return csv.DictReader(io.StringIO(data.decode("utf8")))


def timestamp(dt):
    return dt.isoformat() + "Z"


def inputs(z):
    by_target = defaultdict(list)
    observed = {}
    for directory in ("data", "data-2026"):
        root = "experiments/kp/" + directory
        for r in rows(z.read(root + "/observations.csv")):
            key = r["target_utc"]
            check(key not in observed, "repeated observation")
            observed[key] = int(r["kp_thirds"]) >= 15
        for r in rows(z.read(root + "/updates.csv")):
            if not r["kp_thirds"]:
                continue
            for clock in ("header", "modified"):
                timestamps = (r["scheduled_utc"], r["issued_utc"])
                if clock == "modified":
                    timestamps += (r["modified_utc"],)
                if all(timestamps):
                    by_target[clock, r["target_utc"]].append(
                        (timestamps, r["file"], int(r["kp_thirds"])))
    for r in rows(z.read("experiments/kp/wire.csv")):
        stamps = (r["scheduled_utc"], r["issued_utc"], r["wmo_utc"])
        if r["state"] != "chosen" or not all(stamps):
            continue
        date = datetime.fromisoformat(stamps[0][:10])
        for offset in range(24, 72, 3):
            value = r[f"day{offset // 24}_h{offset % 24:02d}"]
            if value:
                target = timestamp(date + timedelta(hours=offset))
                by_target["wmo", target].append((stamps, r["member"], int(value)))
    model = {}
    folder = "reference/forecasts/"
    for path in ("exceedance/annual.csv", "replication/base.csv.gz"):
        raw = z.read(folder + path)
        for r in rows(gzip.decompress(raw) if path.endswith(".gz") else raw):
            if "fit_year" in r and r["fit_year"] != "2026":
                continue
            model[r["issue_utc"], r["target_utc"]] = float(r["native"])
    return by_target, observed, model


def score(record, availability, truth, model, clock, half):
    issue, target = record["issue"], record["target"]
    pool = sorted((s[0], name, val) for s, name, val in availability[clock, target]
                  if all(t <= issue for t in s))
    expected = [(name, slot) for slot, name, _ in reversed(pool)]
    check(len({s for _, s in expected}) == len(expected), "ambiguous issue slot")
    check([(x, s) for x, s, p in record["options"]] == expected, "option order or clock")
    check(len({k for k, _ in expected}) == len(expected), "duplicate candidate")
    reference = record["matched"]
    check(0 <= reference <= 1 and record["cal"] == reference, "fallback")
    if half:
        check(reference == model[issue, target], "native probability")
    obs = truth[target]
    error = (obs - reference)**2
    options = []
    candidate = error
    for i, (name, slot, probability) in enumerate(record["options"]):
        check(0 <= probability <= 1, "probability")
        if half:
            expected_p = (reference + (pool[-1-i][-1] >= 15)) / 2
            check(probability == expected_p, "half mixture")
        loss = (obs - probability)**2
        if i == 0:
            candidate = loss
        options.append((slot, name, round(SCALE * (error - loss))))
    return error, candidate, options


def minimum(tables, cap, width):
    # Reverse chronological order. The state records more recent missing files.
    # Each row of a table supplies the total gain at one local missing pattern.
    # The update shifts the history toward older reports. No traceback needed.
    states = {(0, 0): 0}
    for values in reversed(tables):
        next_states = {}
        for (hist, spent), total in states.items():
            for drop in range(2 if spent < cap else 1):
                mask = 2 * hist + drop
                new = total + values[mask]
                key = (mask % (1 << width), spent + drop)
                if key not in next_states or new < next_states[key]:
                    next_states[key] = new
        states = next_states
    return {k: min(s for (_, n), s in states.items() if n <= k) for k in range(cap+1)}


def surviving(options, lost):
    return next((value for name, value in options if name not in lost), 0)


def stress(groups, policy, reported):
    files = {}
    uses = []
    n, m = map(len, groups)
    for group, factor in zip(groups, (m, n)):
        for options in group:
            if not options:
                continue
            for slot, name, _ in options:
                check(files.setdefault(name, slot) == slot, "file identity")
            kept = options if policy == "chain" else options[:1]
            uses.append([(name, factor * gain) for _, name, gain in kept])
    order = sorted(files, key=lambda f: (files[f], f))
    ix = {name: i for i, name in enumerate(order)}
    denominator = (SCALE // 1000) * 2 * n * m
    caps = [len(files) * percent // 100 for percent in (0, 1, 5, 10)]
    check(sorted(int(r["k"]) for r in reported) == caps, "budget coverage")
    # Index each use by its oldest option, charging it when that decision is known.
    width = max(ix[use[0][0]] - ix[use[-1][0]] for use in uses)
    check(0 <= width <= 3, "unexpected span in this archive")
    tables = [[0] * (2 << width) for _ in order]
    for use in uses:
        start = ix[use[-1][0]]
        local = [(1 << (ix[key] - start), gain) for key, gain in use]
        for mask in range(2 << width):
            tables[start][mask] += next((v for bit, v in local if not bit & mask), 0)
    optimum = minimum(tables, max(caps), width)
    for row in reported:
        k = int(row["k"])
        names = row["witness"].split("|") if row["witness"] else []
        lost = set(names)
        check(len(lost) == len(names) <= k and lost <= files.keys(), "outage set")
        check(int(row["reports"]) == len(files), "file population")
        check(sum(surviving(u, lost) for u in uses) == optimum[k], "suboptimal witness")
        check(f"{optimum[k]/denominator:.9f}" == row["reduction"], "wrong minimum")


def verify(trial, pin, archive, half):
    folder = trial / "entrant"
    sign = (folder / "seal.json").read_bytes()
    check(hashlib.sha256(sign).hexdigest() == pin, "changed signature")
    seal = json.loads(sign)
    check(seal["input_zip"] == PIN == hashlib.sha256(archive.read_bytes()).hexdigest(),
          "different input archive")
    expected = {f"{c}-{h}.json" for c in CLOCKS for h in LEADS}
    check(set(seal["files"]) == expected, "file list")
    submitted = {}
    for name in expected:
        data = (folder / name).read_bytes()
        check(hashlib.sha256(data).hexdigest() == seal["files"][name], "changed predictions")
        submitted[name] = json.loads(data)
    with ZipFile(archive) as z:
        args = inputs(z)
    reports = list(rows((folder / "report.csv").read_bytes()))
    adverse = list(rows((folder / "stress.csv").read_bytes()))
    check(len(reports) == 18 and len(adverse) == 48, "result grid")
    count = 0
    for clock in CLOCKS:
        for start, stop in PERIODS:
            year = start[:4]
            groups = []
            for lead in LEADS:
                forecasts = submitted[f"{clock}-{lead}.json"]
                current = [r for r in forecasts if r["issue"][:4] == year]
                t = datetime.fromisoformat(start)
                records = []
                while t + timedelta(hours=lead) < datetime.fromisoformat(stop):
                    r = current[len(records)]
                    check(r["issue"] == timestamp(t) and
                          r["target"] == timestamp(t + timedelta(hours=lead)), "calendar")
                    records.append(score(r, *args, clock, half))
                    t += timedelta(hours=3)
                size = len(records)
                check(size == len(current), "extra forecast")
                count += size
                a, b = (1000 * math.fsum(q[j] for q in records)/size for j in (0, 1))
                available = sum(bool(q[2]) for q in records)
                [row] = [v for v in reports if (v["year"], v["clock"], v["lead"]) ==
                         (year, clock, str(lead))]
                check((row["n"], row["available"]) == (str(size), str(available)), "counts")
                check([row[k] for k in ("baseline", "candidate", "gain")] ==
                      [f"{v:.8f}" for v in (a, b, a-b)], "calendar scores")
                if lead == 72:
                    check(available == 0 and a == b, "inactive lead")
                else:
                    groups.append([q[2] for q in records])
            for policy in ("direct", "chain"):
                selected = [r for r in adverse if (r["year"], r["clock"], r["policy"]) ==
                            (year, clock, policy)]
                stress(groups, policy, selected)
    check(sum(map(len, submitted.values())) == seal["issued"] == count == 43416, "total")
    print("Verified 43,416 rows, 18 schedules, 48 exact minima and their missing sets.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("trial", type=Path)
    parser.add_argument("pin", help="SHA-256 printed at issue time")
    parser.add_argument("--archive", type=Path, default=Path(__file__).resolve().parents[2] /
                        "kits/SpaceWx-Bench-Decisions.zip")
    parser.add_argument("--half", action="store_true", help="also reconstruct the half mixture")
    opts = parser.parse_args()
    verify(opts.trial, opts.pin, opts.archive, opts.half)
