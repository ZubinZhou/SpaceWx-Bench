"""Separate readers for clocks, measurements, lag hashes and coupled decisions.

No calls to the forecaster, its CSV joins, metric implementation or bounds solver.
"""

import argparse
import csv
from collections import defaultdict
from datetime import datetime, timedelta
from hashlib import sha256
from io import BytesIO
import gzip
import json
from math import sqrt, isclose
from pathlib import Path
from zipfile import ZipFile

import numpy as np
from scipy.signal import find_peaks
from threadpoolctl import threadpool_limits

H = 3600 * 10**9
ZERO = datetime(1970, 1, 1)
LEADS = (24, 48, 72)
TRANSFER = ("psp", "solo")


def must(x, msg):
    if not x:
        raise ValueError(msg)


def hour(t):
    return (datetime.fromisoformat(t.rstrip("Z")) - ZERO) // timedelta(hours=1)


def text(t):
    return (ZERO + timedelta(hours=int(t))).strftime("%Y-%m-%dT%H:%M:%SZ")


def rows(path):
    with path.open(encoding="utf8", newline="") as f:
        return list(csv.DictReader(f))


def digest(a):
    return sha256(np.ascontiguousarray(a).tobytes()).hexdigest()


def near(cache, calendar, bundle, task):
    start = hour("2008-01-01")
    raw = np.full((hour("2027-01-01") - start, 4 if task == "Wind" else 5), np.nan)
    if task == "Wind":
        roster = json.loads(bundle.read("wind_raw_file_manifest.json"))
        n = 0
        for rec in roster:
            name = rec["path"]
            if not (name.endswith("_wind_mag_1hour.asc") or name.startswith("wind_merged_hr")):
                continue
            file = cache / "wind" / name
            if not file.exists():
                continue
            must(sha256(file.read_bytes()).hexdigest() == rec["sha256"], name)
            n += 1
            if name.endswith(".asc"):
                for row in file.read_bytes().splitlines():
                    f = row.split()
                    if not f:
                        continue
                    try:
                        z = datetime(*map(int, f[:5]))
                    except ValueError:
                        continue
                    if z.strftime("%Y%m") != name[:6] or float(f[15]) <= 0:
                        continue
                    pos = (z - ZERO) // timedelta(hours=1) - start
                    u, v = float(f[10]), float(f[9])
                    if u >= 0 and np.isfinite(u):
                        raw[pos, 0] = u
                    if v > -1.0e29 and np.isfinite(v):
                        raw[pos, 3] = v
            else:
                a = np.loadtxt(file, usecols=[0, 1, 2, 10, 16])
                ix = (
                    hour(str(int(a[0, 0])) + "-01-01")
                    - start
                    + ((a[:, 1] - 1) * 24 + a[:, 2]).astype(int)
                )
                for j, miss in enumerate([99999.9, 999.99]):
                    z = a[:, 3 + j]
                    raw[ix, j + 1] = np.where((z > 0) & (z != miss), z, np.nan)
        must(n == 219, "Wind revision count")
        train = {
            f: np.array(list(map(hour, r["target_valid_fit_origins_utc"])))
            for f, r in json.loads(bundle.read("folds.json"))["c1_wind_b72"].items()
        }
    else:
        recs = json.loads(bundle.read("c2_scalar_raw_file_manifest.json"))["OMNI2_and_Kyoto_Dst"]
        for rec in recs:
            yr = int(rec["year"])
            if not 2010 <= yr <= 2025:
                continue
            file = calendar / "dst-grid/source/omni" / f"omni2_{yr}.dat"
            must(sha256(file.read_bytes()).hexdigest() == rec["sha256"], "OMNI revision")
            m = np.loadtxt(file, usecols=[0, 1, 2, 40, 24, 23, 16, 8])
            ix = hour(str(yr) + "-01-01") - start + ((m[:, 1] - 1) * 24 + m[:, 2]).astype(int)
            z = m[:, 3:]
            # The hourly mean in the registered reader normalizes IEEE -0 to +0.
            raw[ix] = np.where(z == [99999, 9999, 999.9, 999.9, 999.9], np.nan, z + 0.0)
        members = [
            json.loads(line)
            for line in gzip.decompress(
                bundle.read("c2_training_memberships.jsonl.gz")
            ).splitlines()
        ]
        train = {
            str(y): np.array([hour(r["issue_utc"]) for r in members if y in r["tree_fit_years"]])
            for y in range(2023, 2026)
        }

    def history(t):
        pos = t[:, None] - start - np.arange(2, 26)
        must(pos.min() >= 0 and (pos.max(axis=1) == t - start - 2).all(), "Input bounds")
        return (
            raw[pos]
            .transpose(0, 2, 1)
            .reshape(len(t), -1)
            .astype("<f4" if task == "Dst" else "<f8")
        )

    return train, history, lambda t: raw[t - start, 0]


def mission(cache, m):
    root = cache / "spacecraft"
    j = (
        json.loads((root / (m + "_orbits.json")).read_bytes())["result"]
        .split("$$SOE")[1]
        .split("$$EOE")[0]
    )
    lines = [line.split(",") for line in j.splitlines() if line.strip()]
    z = np.array([round((float(f[0]) - 2440587.5) * 24) for f in lines])
    rad = np.array([sqrt(sum(float(v) ** 2 for v in f[2:5])) / 149597870.7 for f in lines])
    must((np.diff(z) == 6).all(), "Orbit clock")
    peaks = find_peaks(rad, distance=160 if m == "psp" else 300, prominence=0.04)[0]
    epochs = [
        (z[left], z[r], m + "_" + text(z[left + np.argmin(rad[left:r])])[:10].replace("-", ""))
        for left, r in zip(peaks, peaks[1:])
    ]
    obs = {}
    for yr in range(2018 if m == "psp" else 2020, 2026):
        first = hour(str(yr) + "-01-01")
        buf = (root / (m + f"_merged_hr{yr}.txt")).read_bytes().splitlines()
        t, vr, den = [], [], []
        for line in buf:
            if not line.strip():
                continue
            t.append(first + (int(line[4:8]) - 1) * 24 + int(line[8:11]))
            vr.append(float(line[68:76]))
            den.append(float(line[116:124]))
        rr = np.interp(np.array(t) + 0.5, z, rad, left=np.nan, right=np.nan)
        for h, r, v, n in zip(t, rr, vr, den):
            if 0.04 <= r < 1.05 and 125 <= v <= 1000 and 0.01 <= n <= 9500:
                obs[h] = v

    def panel(k, train):
        result = {}
        split = hour("2023-01-01")
        for start, end, key in epochs:
            if not (end <= split if train else start >= split):
                continue
            for t in range(((start + 25 + 23) // 24) * 24, end - k, 24):
                if not 0.32 <= np.interp(t - 1.5, z, rad) < 0.80:
                    continue
                last = obs.get(t - 2, np.nan)
                hist = [(t - i) in obs for i in range(2, 26)]
                gate = hist[0] and sum(hist[:6]) >= 4 and sum(hist) >= 18
                label = obs.get(t + k, np.nan)
                if not train or (gate and np.isfinite(label)):
                    result[t] = (key, last, gate, label, 24 - sum(hist))
        return result

    return panel


def check_folds(args, records, seal):
    spec = {(r["task"], r["fold"], r["lead"]): r for r in seal["folds"]}
    must(len(spec) == 27, "Missing fit receipt")
    with ZipFile(args.kit or args.calendar / "artifacts/AlphaSolar-Bench-v1.1.0.zip") as z:
        raw = z.read("r2/public_manifest.zip")
    ms = {m: mission(args.cache, m) for m in TRANSFER}
    checked = 0
    with ZipFile(BytesIO(raw)) as bundle:
        for task in ("Wind", "Dst", "psp", "solo"):
            if task not in TRANSFER:
                train, history, label = near(args.cache, args.calendar, bundle, task)
            for (name, fold, k), r in spec.items():
                if name != task:
                    continue
                q = [
                    row
                    for row in records
                    if row["task"] == task and row["fold"] == fold and int(row["lead"]) == k
                ]
                test = np.array([hour(row["issue_utc"]) for row in q])
                if task in TRANSFER:
                    src = "solo" if task == "psp" else "psp"
                    tr = ms[src](k, True)
                    te = ms[task](k, False)
                    must(list(te) == test.tolist() and r["source"] == src, "Transfer roster")
                    fit = np.array(list(tr))
                    x = np.array([v[1] for v in tr.values()])
                    y = np.array([v[3] for v in tr.values()])
                    z = np.array([v[1] for v in te.values()])
                    obs = np.array([v[3] for v in te.values()])
                    gate = np.array([v[2] for v in te.values()])
                    missing = np.array([v[4] for v in te.values()])
                    must(
                        [v[0] for v in te.values()] == [row["group"] for row in q], "Orbit identity"
                    )
                    must(
                        sorted({v[0] for v in tr.values()}) == r["train_orbits"], "Training orbits"
                    )
                else:
                    cut = hour(str(int(fold) - 1) + "-12-05")
                    fit = train[fold]
                    fit = fit[(fit + k + 2 < cut) & np.isfinite(label(fit + k))]
                    x = history(fit)
                    y = label(fit + k)
                    z = history(test)
                    obs = label(test + k)
                    missing = np.isnan(z).sum(axis=1)
                    gate = missing == 0
                must(
                    len(fit) == r["n"] and digest((fit * H).astype("<i8")) == r["train_issue"],
                    "Fit times " + str((task, fold, k)),
                )
                must(
                    hour(r["last_ready"]) == fit[-1] + k + (1 if task in TRANSFER else 2)
                    and hour(r["last_ready"]) <= hour(r["cutoff"]) <= test.min(),
                    "Release clock",
                )
                for col, array in [("x", x), ("y", y), ("history", z)]:
                    must(digest(array) == r[col], "Array " + str((task, fold, k, col)))
                must(
                    np.array_equal(gate, [bool(v["strict"]) for v in q])
                    and np.array_equal(missing, [int(v["gaps"]) for v in q]),
                    "Strict gate",
                )
                must(
                    np.array_equal(obs, [float(v["truth"] or "nan") for v in q], equal_nan=True),
                    "Test labels",
                )
                checked += len(test)
    must(checked == len(records), "Record count")
    return checked


def numbers(row):
    return {
        c: (float(row[c]) if row[c] else None)
        for c in ["strict", "flex", "base", "current", "constant", "last", "truth"]
    }


def estimates(d, table):
    total = 0

    def check(x, y):
        nonlocal total
        must(isclose(x, float(y), rel_tol=1.0e-9, abs_tol=1.0e-8), f"Score {x} vs {y}")
        total += 1

    samples = defaultdict(dict)
    physical = {}
    grouped = defaultdict(list)
    for r in d:
        a = r["task"]
        t = hour(r["issue_utc"])
        u = hour(r["target_utc"])
        k = int(r["lead"])
        must(u - t == k and k in LEADS and (a, t, k) not in samples, "Invalid clocks")
        sample = numbers(r)
        group = r["group"]
        must(
            sample["truth"] == physical.setdefault((a, u), sample["truth"]), "Inconsistent outcome"
        )
        samples[a, t, k] = group, sample
        grouped[a, k].append((u, group, sample))

    def loss(items, key, orbit):
        group = defaultdict(list)
        for _, g, r in items:
            if r[key] is not None and r["truth"] is not None:
                group[g if orbit else "all"].append(r[key] - r["truth"])
        sq = [
            sum(v * v for v in items_for_group) / len(items_for_group)
            for items_for_group in group.values()
        ]
        absolute = [
            sum(map(abs, items_for_group)) / len(items_for_group)
            for items_for_group in group.values()
        ]
        return sqrt(sum(sq) / len(sq)), sum(absolute) / len(absolute)

    for line in rows(table / "horizons.csv"):
        a, k, method = line["task"], int(line["lead"]), line["method"]
        q = grouped[a, k]
        if line["subset"] == "same_issue":
            q = [
                (u, g, r)
                for u, g, r in q
                if all(
                    physical.get((a, u - k + lead)) is not None and (a, u - k, lead) in samples
                    for lead in LEADS
                )
            ]
        for u, g, r in q:
            r["relaxed"] = r["flex"] if r["flex"] is not None else r["base"]
            r["direct"] = r["strict"] if r["strict"] is not None else r["base"]
        check(len(q), line["scheduled"])
        check(sum(r["truth"] is not None for _, _, r in q), line["observed"])
        check(sum(r[method] is not None for _, _, r in q), line["issued"])
        check(sum(None not in [r[method], r["truth"]] for _, _, r in q), line["n"])
        rm, ma = loss(q, method, a in TRANSFER)
        check(rm, line["rmse_a"])
        check(ma, line["mae_a"])
    panels = defaultdict(list)
    for (a, t, k), (g, r) in list(samples.items()):
        if k != 24:
            continue
        leads = [72] if a == "Wind" else [48, 72]
        ready = [
            (a, t + 24 - j, j)
            for j in leads
            if (a, t + 24 - j, j) in samples
            and (a not in TRANSFER or samples[a, t + 24 - j, j][0] == g)
        ]
        s = [samples[v][1]["strict"] for v in ready]
        old = next((v for v in s if v is not None), None)
        pk = lambda *z: next(v for v in z if v is not None)
        strict = r["strict"]
        r.update(
            carry=pk(strict, old, r["base"]),
            now=pk(strict, r["current"]),
            carry_now=pk(strict, old, r["current"]),
            mean=pk(strict, r["constant"]),
            carry_mean=pk(strict, old, r["constant"]),
            old_first=pk(strict, old, r["flex"], r["base"]),
            flex_first=pk(r["flex"], old, r["base"]),
        )
        panels[a, "all"].append((t, g, r))
        if len(ready) == len(leads):
            panels[a, "aligned"].append((t, g, r))
    for row in rows(table / "services.csv"):
        if row["subset"] != "total":
            continue
        name, x, y = row["task"], row["a"], row["b"]
        q = panels[name, row["scope"]]
        p = loss(q, x, name in TRANSFER)
        b = loss(q, y, name in TRANSFER)
        for val, col in zip(
            [p[0], p[1], b[0], b[1], p[0] - b[0], p[1] - b[1]],
            ["rmse_a", "mae_a", "rmse_b", "mae_b", "delta", "mae_delta"],
        ):
            check(val, row[col])
        if (x, y, row["scope"]) != ("carry", "direct", "aligned"):
            continue
        # Re-derive intervals by explicitly repeating sampled cluster contributions.
        clusters = defaultdict(list)
        for t, g, r in q:
            day = ZERO + timedelta(hours=t)
            block = (0, g) if name in TRANSFER else (day.year, (day.timetuple().tm_yday - 1) // 28)
            clusters[block]
            if r["truth"] is not None:
                clusters[block].append([(r[x] - r["truth"]) ** 2, (r[y] - r["truth"]) ** 2, 1])
        matrix = []
        weights = []
        rng = np.random.default_rng(6102026)
        for stratum in sorted({key[0] for key in clusters}):
            select = sorted(key for key in clusters if key[0] == stratum)
            n = len(select)
            mult = rng.multinomial(n, [1.0 / n] * n, size=10000)
            for j, key in enumerate(select):
                raw = clusters[key]
                agg = np.sum(raw, axis=0) if raw else np.zeros(3)
                matrix.append(agg / (len(raw) if raw and name in TRANSFER else 1))
                weights.append(mult[:, j])
        result = np.einsum("ji,jk->ik", np.stack(weights), np.stack(matrix))
        dif = (np.sqrt(result[:, 0]) - np.sqrt(result[:, 1])) / np.sqrt(result[:, 2])
        for prob, key in [
            (0.025, "low"),
            (0.975, "high"),
            (0.00625, "adjusted_low"),
            (0.99375, "adjusted_high"),
        ]:
            check(np.quantile(dif, prob), row[key])
    for row in rows(table / "bounds.csv"):
        name, x, y = row["task"], row["a"], row["b"]
        if row["scope"] == "equal_leads":
            groups = [grouped[name, k] for k in LEADS]
        else:
            groups = [[(t + 24, g, r) for t, g, r in panels[name, row["scope"]]]]
        intervals = defaultdict(lambda: [0.0, 0.0])
        separate = [0.0, 0.0]
        known = 0.0
        for q in groups:
            by = defaultdict(list)
            for u, g, r in q:
                by[g].append((u, r))
            for obs in by.values():
                weight = 1.0 / (len(groups) * len(by) * len(obs))
                for u, r in obs:
                    v = lambda z: weight * ((z - r[x]) ** 2 - (z - r[y]) ** 2)
                    if r["truth"] is None:
                        points = [v(125), v(1000)]
                        for i, z in enumerate(points):
                            intervals[u][i] += z
                            separate[i] += sorted(points)[i]
                    else:
                        known += v(r["truth"])
        for j, key in enumerate(["lower", "upper"]):
            check(known + sum(sorted(v)[j] for v in intervals.values()), row[key])
            check(known + separate[j], row["separate_" + key])
    return total


def run(args):
    seal = json.loads((args.run / "seal.json").read_bytes())
    records = rows(args.run / "evaluation.csv")
    checked = check_folds(args, records, seal)
    numbers_checked = estimates(records, args.tables)
    return dict(
        status="passed",
        folds=len(seal["folds"]),
        forecasts=checked,
        numeric_checks=numbers_checked,
        scope="Independent raw readings and histories, all horizon point scores, total service scores, primary intervals and D3 squared-loss ranges.",
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for item in ["calendar", "cache", "run", "tables", "kit"]:
        p.add_argument("--" + item, required=item != "kit", type=Path)
    with threadpool_limits(limits=1):
        print(json.dumps(run(p.parse_args()), indent=2))
