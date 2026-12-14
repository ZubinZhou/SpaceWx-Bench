"""Independent integer DGD reader, replay and exhaustive tests of the joint limits.

The only calls to the production recursion are for comparison with explicit
small-world enumeration. Does not query any data provider.
"""

import argparse
from collections import Counter
import csv
from datetime import datetime, timedelta
from hashlib import sha256
import itertools
import json
import math
from pathlib import Path
import re

import numpy as np

ROOT = Path(__file__).resolve().parent
PAIRS = ((1, 0), (2, 1), (3, 2), (3, 0))
COUNT = 0


def check(flag, why):
    if not flag:
        raise ValueError(why)


def rows(f):
    with f.open(encoding="utf8", newline="") as g:
        return list(csv.DictReader(g, strict=True))


def eq(row, **expected):
    global COUNT
    for k, v in expected.items():
        check(
            row[k] and math.isclose(float(row[k]), v, abs_tol=1.0e-10, rel_tol=1.0e-10),
            f"{k} {row[k]} vs {v}",
        )
        COUNT += 1


def stamp(t):
    return t.isoformat() + "Z"


def raw_observations(folder):
    """Match the terminal group using the printed decimal representation."""
    spec = json.loads((ROOT / "dgd_sources.json").read_bytes())
    check(len(spec["files"]) == 15, "Quarters")
    result = {}
    for file, d in spec["files"].items():
        b = (folder / file).read_bytes()
        check(sha256(b).hexdigest() == d["sha256"], "Original digest")
        lines = b.decode("ascii").splitlines()
        check("Planetary" in "\n".join(lines[:12]), "Header")
        for line in lines:
            m = re.match(r"^(\d{4} \d\d \d\d).+?((?: +[0-9]\.(?:00|33|67)){8}) *$", line)
            if m:
                dt = datetime.strptime(m[1], "%Y %m %d")
                check(file == f"{dt.year}Q{(dt.month + 2) // 3}_DGD.txt", "Date outside quarter")
                for j, s in enumerate(m[2].split()):
                    key = stamp(dt + timedelta(hours=j * 3))
                    check(key not in result, "Duplicate target")
                    result[key] = (file, 3 * int(s[0]) + ["00", "33", "67"].index(s[-2:]))
    return result


def dgd_values(raw):
    content = (ROOT / "estimated.csv").read_bytes()
    check(
        sha256(content).hexdigest()
        == "c80f05186d78076920d44267cf20237d8a48c9ce39bb29402abd11ca7945d0ee",
        "Locked panel",
    )
    table = rows(ROOT / "estimated.csv")
    values = {z["target_utc"]: (z["quarter"], int(z["estimated_thirds"])) for z in table}
    check(len(table) == len(values) == 10952, "DGD count")
    if raw:
        check(values == raw_observations(raw), "DGD independent parser")
    return values


def world(phase, folder, labels):
    dates = rows(ROOT / folder / "observations.csv")
    keys = {r["target_utc"]: i for i, r in enumerate(dates)}
    y = np.array([[int(z["kp_thirds"]), labels[z["target_utc"]][1]] for z in dates]).T
    size = len(keys)
    check(size == y.shape[1] == (8768 if phase == "kp" else 2184), "Target schedule")
    cases = rows(ROOT / folder / "updates.csv")
    iem = {r["scheduled_utc"]: r for r in rows(ROOT / "wire.csv") if r["state"] == "chosen"}
    x = np.full((size, 4, 2), -1, dtype=int)
    lag = np.full((size, 4, 3), 10**10, dtype=np.int64)
    for z in cases:
        slot, target = z["scheduled_utc"], z["target_utc"]
        due = datetime.fromisoformat(slot[:-1])
        t = datetime.fromisoformat(target[:-1])
        i = keys[target]
        j = int(z["cycle"])
        check(
            t
            == datetime(year=int(dates[0]["target_utc"][:4]), month=1, day=1)
            + timedelta(hours=3 * i)
            and (t.replace(hour=0) - due) == timedelta(minutes=2850 - 720 * j),
            "Time grid",
        )

        def delay(s):
            return int((datetime.fromisoformat(s[:-1]) - due).total_seconds())

        if z["issued_utc"]:
            x[i, j, 0] = int(z["kp_thirds"])
            lag[i, j, 0] = delay(z["issued_utc"])
            lag[i, j, 1] = max(lag[i, j, 0], delay(z["modified_utc"]))
        if slot in iem:
            r = iem[slot]
            x[i, j, 1] = int(r[f"day{(t.date() - due.date()).days}_h{t.hour:02d}"])
            lag[i, j, 2] = max(delay(r["wmo_utc"]), delay(r["issued_utc"]))
    return y, x, lag


def selected(x, lag, clock):
    i = 0 if clock == "header" else 1 if clock == "modified_5" else 2
    wait = 0 if i == 0 else int(clock.split("_")[-1]) * 60
    q = x[:, :, int(i == 2)]
    times = lag[:, :, i] + np.arange(4) * 43200
    result = np.full_like(q, 6)
    direct = np.full_like(q, -1)
    for j in range(4):
        timely = times <= 43200 * j + wait
        if j < 3:
            timely[:, j + 1 :] = False
        # Reverse scan through the cycles already scheduled by this deadline.
        idx = np.argmax(timely[:, ::-1], axis=1)
        valid = np.nonzero(timely.any(1))[0]
        result[valid, j] = q[valid, 3 - idx[valid]]
        direct[timely[:, j], j] = q[timely[:, j], j]
    return {"paired": direct, "complete": result}


def compare(phase, y, x, lag, results):
    summary = rows(results / "agreement.csv")
    joint = Counter(zip(*y))
    for r in rows(results / "joint.csv"):
        if r["phase"] == phase:
            eq(r, n=joint[int(r["gfz_thirds"]), int(r["dgd_thirds"])])
    year = 2023 if phase == "kp" else 2026
    times = [datetime(year, 1, 1) + timedelta(hours=3 * i) for i in range(y.shape[1])]
    for r in summary:
        if r["phase"] != phase:
            continue
        mask = np.array([r["year"] in ("all", str(t.year)) for t in times])
        g, d = y[:, mask]
        eq(
            r,
            n=len(g),
            days=len(g) // 8,
            equal=int(sum(g == d)),
            higher=int(sum(d > g)),
            lower=int(sum(d < g)),
            bias=float((d - g).sum()) / (3 * len(g)),
            mae=float(abs(g - d).sum()) / (3 * len(g)),
            gfz_positive=int(sum(g >= 15)),
            dgd_positive=int(sum(d >= 15)),
            only_gfz=int(sum((g >= 15) & (d < 15))),
            only_dgd=int(sum((d >= 15) & (g < 15))),
            days_differ=int((g != d).reshape(-1, 8).any(axis=1).sum()),
        )
    rng = np.random.default_rng(140326)
    design = [14] * 3 if year == 2023 else [10]
    draws = np.column_stack([rng.multinomial(k, [1 / k] * k, size=10000) for k in design])
    grp = np.array([(t.year - year) * 14 + (t.timetuple().tm_yday - 1) // 28 for t in times])
    clocks = ["header", "modified_5", "wmo_0", "wmo_1", "wmo_5", "wmo_60"]
    scores = {
        (r["clock"], r["cohort"], int(r["new"]), int(r["old"])): r
        for r in rows(results / "estimates.csv")
        if r["phase"] == phase
    }
    check(len(scores) == 48, "Comparisons")
    for clock in clocks:
        for name, pred in selected(x, lag, clock).items():
            for j, k in PAIRS:
                rec = scores.pop((clock, name, j, k))
                mask = (pred[:, j] >= 0) & (pred[:, k] >= 0)
                before = pred[mask, k]
                after = pred[mask, j]
                eq(rec, n=int(sum(mask)), changed=int(sum(after != before)))
                if not mask.any():
                    check(
                        not rec["gfz_delta"] and not rec["dgd_delta"] and not rec["shift_delta"],
                        "Score without support",
                    )
                    continue
                g, d = y[:, mask]
                eq(
                    rec,
                    discordant_outcome=int(sum(g != d)),
                    discordant_event=int(sum((g >= 15) != (d >= 15))),
                )
                count = np.bincount(grp[mask], minlength=sum(design))
                denom = draws @ count
                before_diff = None
                for prefix, obs in [("gfz", g), ("dgd", d), ("shift", None)]:
                    if obs is not None:
                        gap = abs(after - obs) - abs(before - obs)
                        if prefix == "gfz":
                            before_diff = gap
                        info = dict(
                            positive=int(sum(obs >= 15)),
                            improved=int(sum(gap < 0)),
                            worsened=int(sum(gap > 0)),
                        )
                        for arm, v in [("new", after), ("old", before)]:
                            hit = int(sum((obs >= 15) & (v >= 15)))
                            info[arm + "_hits"] = hit
                            info[arm + "_false_alarms"] = int(sum(v >= 15)) - hit
                            info[arm + "_misses"] = info["positive"] - hit
                            info[arm + "_mae"] = float(sum(abs(v - obs))) / (3 * len(v))
                    else:
                        gap = gap - before_diff
                        info = {}
                    num = np.zeros(len(count), dtype=int)
                    np.add.at(num, grp[mask], gap)
                    blocks = int(sum(num != 0))
                    info.update(
                        delta=float(sum(gap)) / (3 * len(gap)),
                        net_loss_blocks=blocks,
                        nonzero=int(sum(gap != 0)),
                    )
                    if count.max() < len(gap):
                        delete = [
                            (num.sum() - v) / (3 * (len(gap) - n)) for n, v in zip(count, num)
                        ]
                        info.update(delete_min=min(delete), delete_max=max(delete))
                    good = denom > 0
                    if blocks >= 2 and good.mean() >= 0.95:
                        boot = np.sum(draws[good] * num[None, :], axis=1) / (3 * denom[good])
                        info["low"], info["high"] = np.percentile(boot, [2.5, 97.5])
                    else:
                        check(
                            not rec[prefix + "_low"] and not rec[prefix + "_high"],
                            "Unstable interval",
                        )
                    eq(rec, **{prefix + "_" + key: val for key, val in info.items()})
    check(not scores, "Extra comparisons")


def brute_data(y, x, lag, budget):
    """Enumerate ALL possible arrival patterns for a small chain.

    For any selected unknown forecast, explicitly test each Kp third against
    the reference, then combine independent values only after file selection.
    """
    n = x.shape[0] // 8
    missing = np.unique(np.where(x < 0)[0] // 8 * 2 + np.where(x < 0)[1])
    check(len(missing) <= 4, "Enumeration for small panels only")
    out = np.empty((budget + 1, 4, 4, 2), dtype=int)
    out[..., 0] = 10**8
    out[..., 1] = -(10**8)
    for arrival in itertools.product(range(5), repeat=len(missing)):
        cost = sum(v < 4 for v in arrival)
        if cost > budget:
            continue
        z = lag.copy()
        for file, delay in zip(missing, arrival):
            for j in range(4):
                take = np.arange(8 * n) // 8 * 2 + j == file
                z[take, j] = delay * 43200
        chosen = np.full((8 * n, 4), -1, dtype=int)
        for j in range(4):
            for i in range(j + 1):
                chosen[z[:, i] <= (j - i) * 43200, j] = i
        for e, (j, i) in enumerate(PAIRS):
            switches = chosen[:, j] != chosen[:, i]
            vals = np.zeros((2, n * 8, 2), dtype=int)
            for arm, sgn in [(j, 1), (i, -1)]:
                source = chosen[:, arm]
                q = np.where(source < 0, 6, x[np.arange(8 * n), source])
                known = (q >= 0) & switches
                vals[:, known, :] += (sgn * abs(q[known] - y[:, known]))[:, :, None]
                for pos in np.flatnonzero(switches & (q < 0)):
                    candidates = sgn * abs(y[:, pos, None] - np.arange(28))
                    vals[:, pos, 0] += candidates.min(axis=1)
                    vals[:, pos, 1] += candidates.max(axis=1)
            for side, reduce in [(0, np.minimum), (1, np.maximum)]:
                q = vals[:, :, side]
                fixed = q.sum(axis=1)
                daily = reduce.reduce(q.reshape(2, n, 8).sum(axis=2), axis=0).sum()
                bins = reduce.reduce(q, axis=0).sum()
                out[cost:, e, :, side] = reduce(out[cost:, e, :, side], [*fixed, daily, bins])
    return out


def small():
    from products import envelopes

    rng = np.random.default_rng(19576)
    checks = 0
    for _ in range(12):
        days = int(rng.integers(2, 6))
        d = rng.integers(0, 3, size=2 * (days + 1))
        d[rng.choice(len(d), size=3, replace=False)] = -1
        lat = np.array([d[2 * i : 2 * i + 4] for i in range(days)])
        data = rng.integers(0, 28, size=(days, 8, 4))
        raw = np.where(lat[:, None, :] < 0, -1, data)
        truth = rng.integers(0, 28, size=(2, days, 8))
        got = envelopes(d.reshape(-1, 2), np.where(raw < 0, np.nan, raw), truth)
        ref = brute_data(
            truth.reshape(2, -1), raw.reshape(-1, 4), np.repeat(lat, 8, axis=0) * 43200, 3
        )
        check(np.array_equal(got, ref), "Small-chain sharpness")
        checks += got.size
    return checks


def ranges(phase, y, x, lag, results):
    pairs = [r for r in rows(results / "envelopes.csv") if r["phase"] == phase]
    tasks = ["gfz", "dgd", "daily", "bin"]
    test = selected(x, lag, "header")["complete"]
    n = y.shape[1]
    budget = 2 if phase == "kp-2026" else 560
    if budget == 2:
        exact = brute_data(y, x[:, :, 0], lag[:, :, 0], budget)
    check(len(pairs) == (budget + 1) * 4, "Envelope count")
    for e, (j, i) in enumerate(PAIRS):
        paths = [r for r in pairs if (int(r["new"]), int(r["old"])) == (j, i)]
        check([int(r["budget"]) for r in paths] == list(range(budget + 1)), "Noncontiguous costs")
        a, b = abs(test[:, j] - y) - abs(test[:, i] - y)
        baseline = a.sum()
        for unit, change in [("days", (b - a).reshape(-1, 8).sum(axis=1)), ("bins", b - a)]:
            remain = abs(baseline)
            reverse = ""
            if baseline != 0:
                for k, v in enumerate(sorted(-change * np.sign(baseline), reverse=True), 1):
                    remain -= v
                    if remain < 0:
                        reverse = str(k)
                        break
            check(
                all(r[unit + "_to_reverse"] == reverse for r in paths), "Day and bin tipping counts"
            )
        for m, name in enumerate(tasks):
            for side, fn in enumerate(("lower", "upper")):
                v = np.rint([float(r[name + "_" + fn]) * n * 3 for r in paths]).astype(int)
                check((np.diff(v) * (2 * side - 1) >= 0).all(), "Increasing ambiguity")
                if budget == 2:
                    check(np.array_equal(v, exact[:, e, m, side]), "2026 exhaustive result")
                if baseline and ((side == 0) == (baseline > 0)):
                    p = [i for i, b in enumerate(v) if b * baseline < 0]
                    target = str(p[0]) if p else ""
                    check(
                        all(r[name + "_files_to_reverse"] == target for r in paths),
                        "File reversal count",
                    )
    return len(pairs)


def later_stress(results, labels):
    """Test every 2026 sensitivity directly, using per-slot dictionaries and brute choices."""
    digits = rows(ROOT / "data-2026/observations.csv")
    roster = rows(ROOT / "data-2026/updates.csv")
    lookup = {(z["target_utc"], int(z["cycle"])): z for z in roster}
    gaps = sorted({z["scheduled_utc"] for z in roster if not z["kp_thirds"]})
    check(len(gaps) == 2, "Expected two missing copies")
    days = [datetime(2026, 1, 1) + timedelta(days=i) for i in range(273)]

    def maximize(row):
        cap = 3 * int(row["radius"])
        timing = {slot: int(row[f"lag{j}"]) for j, slot in enumerate(gaps)}
        eq(row, files=sum(v < 4 for v in timing.values()))
        for j, gap in enumerate(gaps):
            check(row[f"file{j}"] == gap.replace("Z", "+00:00"), "Missing file identity")
        effects = []
        for record in digits:
            t = record["target_utc"]

            def pick(j, include):
                for k in range(j, -1, -1):
                    info = lookup[t, k]
                    if info["kp_thirds"]:
                        if info["issued_utc"] <= lookup[t, j]["scheduled_utc"]:
                            return k, [int(info["kp_thirds"])]
                    elif include and timing[info["scheduled_utc"]] <= j - k:
                        _, fallback = pick(k, False)
                        return k, range(max(0, fallback[0] - cap), min(27, fallback[0] + cap) + 1)
                return -1, [6]

            j, new = pick(3, True)
            k, old = pick(2, True)
            if j == k:
                effects.append([0, 0])
            else:
                effects.append(
                    [
                        max(abs(v - y) - abs(u - y) for u in old for v in new)
                        for y in (int(record["kp_thirds"]), labels[t][1])
                    ]
                )
        data = np.asarray(effects)
        v, w = data.sum(axis=0)
        by_date = data.reshape(273, 8, 2).sum(axis=1)
        prefix = by_date.cumsum(axis=0)
        once = max(
            v, w, (prefix[:, 0] + w - prefix[:, 1]).max(), (prefix[:, 1] + v - prefix[:, 0]).max()
        )
        cumulative = np.r_[0, prefix[:, 1] - prefix[:, 0]]
        best = max(v + int(cumulative[i:].max() - cumulative[i]) for i in range(274))
        z = dict(
            gfz=v,
            dgd=w,
            panel=max(v, w),
            once=once,
            contiguous=best,
            daily=by_date.max(axis=1).sum(),
            bin=data.max(axis=1).sum(),
        )
        for name, labels_by_day in [
            ("quarter", [(q.month - 1) // 3 for q in days]),
            ("month", [q.month for q in days]),
            ("block", [i // 28 for i in range(273)]),
        ]:
            z[name] = sum(
                max(by_date[np.asarray(labels_by_day) == g].sum(axis=0)) for g in set(labels_by_day)
            )
        eq(row, **z)
        # Minimum substitutions by exact cardinality recurrence, independent of sorting.
        score = [0]
        for a, b in by_date:
            score = [
                max(
                    score[i] + a if i < len(score) else -(10**7),
                    score[i - 1] + b if i else -(10**7),
                )
                for i in range(len(score) + 1)
            ]
        k = next((j for j, s in enumerate(score) if s > 0), None)
        need_days(row, k)
        return z, k

    def need_days(row, k):
        if k is None:
            check(row["min_days"] == "", "No strict reversal")
        else:
            eq(row, min_days=k)

    received = rows(results / "scenarios.csv")
    choices = {(int(z["radius"]), int(z["lag0"]), int(z["lag1"])): maximize(z) for z in received}
    check(len(received) == len(choices) == 75, "Scenario roster")
    out = rows(results / "stress.csv")
    check(len(out) == 9, "Stress summary")
    for r in out:
        chosen = [
            v
            for (radius, a, b), v in choices.items()
            if radius == int(r["radius"]) and int(a < 4) + int(b < 4) <= int(r["budget"])
        ]
        best = {k: max(z[0][k] for z in chosen) for k in chosen[0][0]}
        eq(r, configurations=len(chosen), n=2184, denominator=6552, **best)
        need_days(r, min((k for _, k in chosen if k is not None), default=None))
    return len(choices)


def run(a):
    labels = dgd_values(a.raw)
    total = 0
    for ph, f in (("kp", "data"), ("kp-2026", "data-2026")):
        y, x, lag = world(ph, f, labels)
        compare(ph, y, x, lag, a.results)
        total += ranges(ph, y, x, lag, a.results)
    return dict(
        status="passed",
        labels=len(labels),
        source_quarters=15 if a.raw else 0,
        contrasts=96,
        stress_scenarios=later_stress(a.results, labels),
        numeric_checks=COUNT,
        range_rows=total,
        enumerated_arrival_configurations_2026=25,
        small_chain_endpoints=small(),
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("results", type=Path)
    p.add_argument("--raw", type=Path)
    print(json.dumps(run(p.parse_args()), indent=2))
