"""Evaluate four historical Kp updates, or submit a partial forecast on the same schedule."""

import argparse
import sys
import csv
import json
from hashlib import sha256
from pathlib import Path
import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "reproduce"))
from value_rules import decimal_value

REPS = 10000
SEED = 140326
H = 3600 * 10**9
DAYS = pd.date_range("2023-01-01", "2025-12-31", tz="UTC", freq="D")
SLOTS = np.array([47.5, 35.5, 23.5, 11.5])
EDGES = [(1, 0), (2, 1), (3, 2), (3, 0)]


def require(cond, msg):
    if not cond:
        raise ValueError(msg)


def digest(file):
    return sha256(file.read_bytes()).hexdigest()


def output(path, rows):
    pd.DataFrame(rows).to_csv(
        path, index=False, mode="x", float_format="%.12g", lineterminator="\n"
    )


def schedule(days=DAYS):
    # Canonical keys are generated without opening an outcomes file.
    t = np.repeat(days.as_unit("ns").asi8, 32)
    target = t + np.tile(np.repeat(np.arange(8) * 3 * H, 4), len(days))
    clock = t - np.tile((SLOTS * H).astype("int64"), 8 * len(days))
    label = lambda x: pd.to_datetime(x, utc=True).strftime("%Y-%m-%dT%H:%M:%SZ")
    return pd.DataFrame(dict(scheduled_utc=label(clock), target_utc=label(target)))


def check_files(data):
    lock = json.loads(Path(__file__).with_name("panel.json").read_bytes())
    for n in ("updates.csv", "observations.csv"):
        require(digest(data / n) == lock[n], "Changed " + n)


def forecasts(data, days=DAYS):
    rows = pd.read_csv(data / "updates.csv")
    keys = schedule(days)
    require(
        rows[list(keys)].equals(keys) and (rows.cycle.to_numpy() == np.arange(len(rows)) % 4).all(),
        "Grid",
    )
    require(
        (rows.issued_utc.isna() == rows.kp_thirds.isna()).all()
        and (rows.modified_utc.isna() == rows.kp_thirds.isna()).all(),
        "Clock without a number",
    )
    mat = lambda x: np.asarray(x).reshape(len(days), 8, 4)
    times = lambda s: mat(pd.to_datetime(s, utc=True).array.as_unit("ns").asi8)
    x = mat(rows.kp_thirds) / 3
    require(np.all(np.isnan(x) | ((x >= 0) & (x <= 9))), "Kp range")
    alias = mat(rows.file.str[:12] == "202301061203")
    return x, times(rows.issued_utc), times(rows.modified_utc), times(rows.scheduled_utc), alias


def external(path, days=DAYS):
    keys = schedule(days)
    ref = {k: i for i, k in enumerate(keys.itertuples(index=False, name=None))}
    x = np.full(len(keys), np.nan)
    posted = np.full(len(keys), np.iinfo("int64").min, dtype="int64")
    with path.open(encoding="utf-8-sig", newline="") as f:
        r = csv.reader(f, strict=True)
        require(
            next(r, None) == ["scheduled_utc", "target_utc", "issued_utc", "prediction"],
            "Submission header",
        )
        for line, row in enumerate(r, 2):
            require(len(row) == 4 and tuple(row[:2]) in ref, f"Unknown key at {line}")
            i = ref[tuple(row[:2])]
            y = decimal_value(row[3], 9, f"Kp at line {line}")
            issue = pd.Timestamp(row[2])
            require(
                pd.notna(issue)
                and issue.tzinfo is not None
                and issue.strftime("%Y-%m-%dT%H:%M:%SZ") == row[2]
                and pd.Timestamp(row[0]) - pd.Timedelta(hours=12) < issue < pd.Timestamp(row[1])
                and np.isnan(x[i])
                and 0 <= y <= 9,
                f"Invalid or repeated entry at {line}",
            )
            x[i] = y
            posted[i] = issue.value
    return x.reshape(-1, 8, 4), posted.reshape(-1, 8, 4)


def observations(data, days=DAYS):
    g = pd.read_csv(data / "observations.csv")
    require(
        (g.target_utc.to_numpy() == schedule(days).target_utc.to_numpy()[::4]).all(), "Target key"
    )
    require(g.kp_thirds.between(0, 27).all(), "Verification range")
    return g.kp_thirds.to_numpy().reshape(-1, 8) / 3


def policy(x, issued, clock):
    """Decide before opening truth. No late or future cycle can repair an earlier decision."""
    direct = np.where(issued <= clock, x, np.nan)
    service = np.full_like(x, 2.0, dtype=float)
    used = np.full(x.shape, -1, dtype=int)
    for j in range(4):
        for i in range(j + 1):
            good = np.isfinite(x[:, :, i]) & (issued[:, :, i] <= clock[:, :, j])
            service[:, :, j] = np.where(good, x[:, :, i], service[:, :, j])
            used[:, :, j] = np.where(good, i, used[:, :, j])
        require(np.array_equal(used[:, :, j] == j, np.isfinite(direct[:, :, j])), "Vintage")
    return direct, service, used


def blocks(days=DAYS):
    b = days.year * 100 + (days.dayofyear - 1) // 28
    names, index = np.unique(b, return_inverse=True)
    rng = np.random.default_rng(SEED)
    draws = []
    for y in sorted(set(days.year)):
        size = int((names // 100 == y).sum())
        draws.append(rng.multinomial(size, np.full(size, 1.0 / size), size=REPS))
    return index, np.column_stack(draws).astype(float)


def compare(a, b, y, block, mask=None):
    keep = np.isfinite(a) & np.isfinite(b)
    if mask is not None:
        keep &= mask
    d = np.abs(a - y) - np.abs(b - y)
    n = int(keep.sum())
    info = dict(
        n=n,
        changed=int((keep & (a != b)).sum()),
        improved=int((keep & (d < -1.0e-10)).sum()),
        worsened=int((keep & (d > 1.0e-10)).sum()),
    )
    if not n:
        return info
    err = lambda x: x[keep] - y[keep]
    info.update(
        mae_a=np.abs(err(a)).mean(),
        mae_b=np.abs(err(b)).mean(),
        delta=d[keep].mean(),
        rmse_a=np.sqrt((err(a) ** 2).mean()),
        rmse_b=np.sqrt((err(b) ** 2).mean()),
    )
    ids, mults = block
    z = np.column_stack([np.where(keep, d, 0).sum(axis=1), keep.sum(axis=1)])
    sums = np.zeros((mults.shape[1], 2))
    np.add.at(sums, ids, z)
    info["blocks"] = int((sums[:, 1] > 0).sum())
    info["active_blocks"] = int(len(set(ids[(keep & (a != b)).any(axis=1)])))
    if info["active_blocks"] < 2:
        return info
    leave = sums.sum(axis=0) - sums
    points = leave[:, 0] / leave[:, 1]
    info.update(delete_min=points.min(), delete_max=points.max())
    boot = mults @ sums
    boot = boot[boot[:, 1] > 0]
    if len(boot) >= 0.95 * REPS:
        info["low"], info["high"] = np.quantile(boot[:, 0] / boot[:, 1], [0.025, 0.975])
    return info


def hit(x, y, threshold):
    keep = np.isfinite(x)
    a, b = x >= threshold, y >= threshold
    tp, fp, fn, tn = [int((keep & u).sum()) for u in (a & b, a & ~b, ~a & b, ~a & ~b)]
    return dict(
        n=tp + fp + fn + tn,
        hits=tp,
        false_alarms=fp,
        misses=fn,
        correct_negatives=tn,
        csi=tp / (tp + fp + fn) if tp + fp + fn else None,
        equal_cost=(fp + fn) / int(keep.sum()) if keep.any() else None,
    )


def alert_rows(prefix, a, b, y, block):
    available = np.isfinite(a) & np.isfinite(b)
    for v in [15, 14]:
        k = v / 3
        ai, bi = [np.where(available, z, np.nan) for z in [a, b]]
        ax, bx = hit(ai, y, k), hit(bi, y, k)
        flags = lambda z: np.where(available, (z >= k).astype(float), np.nan)
        paired = compare(flags(ai), flags(bi), (y >= k).astype(float), block)
        delta_fp = ax["false_alarms"] - bx["false_alarms"]
        delta_fn = ax["misses"] - bx["misses"]
        yield {
            **prefix,
            "thirds": v,
            **{"a_" + n: t for n, t in ax.items()},
            **{"b_" + n: t for n, t in bx.items()},
            "delta_fp": delta_fp,
            "delta_fn": delta_fn,
            "cost_low": paired.get("low"),
            "cost_high": paired.get("high"),
            "break_even_miss_per_false": (
                -delta_fp / delta_fn if delta_fp * delta_fn < 0 else None
            ),
        }


def run(data, out, submission=None):
    check_files(data)
    analyze(data, out, DAYS, submission)


def analyze(data, out, days, submission=None):
    x, post, modified, clock, alias = forecasts(data, days)
    base, actual, used = policy(x, post, clock)
    modes = {"header": (base, actual, used)}
    if submission:
        px, pt = external(submission, days)
        modes["entry"] = policy(px, pt, clock)
    else:
        modes["hour_grace"] = policy(x, post, clock + H)
        modes["archive_stamp"] = policy(x, np.maximum(post, modified), clock)
        modes["archive_plus5min"] = policy(x, np.maximum(post, modified), clock + H // 12)
        modes["exact"] = policy(np.where((post == clock) & ~alias, x, np.nan), post, clock)
    y = observations(data, days)
    block = blocks(days)
    maximum = lambda a: np.max(a, axis=1, keepdims=True)
    cover, contrasts, alerts, stress, entry, controls, revision = [], [], [], [], [], [], []
    for mode, (direct, service, source) in modes.items():
        for j in range(4):
            bb = direct[:, :, j]
            ss = service[:, :, j]
            ids = source[:, :, j]
            good = np.isfinite(bb)
            z = dict(
                mode=mode,
                cycle=j,
                hours_to_day=SLOTS[j],
                slots=bb.size,
                issued=int(good.sum()),
                complete_days=int(good.all(axis=1).sum()),
                from_older=int(((ids >= 0) & (ids < j)).sum()),
                constant=int((ids < 0).sum()),
            )
            for name, a in [("direct", bb), ("service", ss)]:
                e = (a - y)[np.isfinite(a)]
                if len(e):
                    z[name + "_mae"] = np.abs(e).mean()
                    z[name + "_rmse"] = np.sqrt((e**2).mean())
            cover.append(z)
            if mode == "header":
                flat = np.full_like(ss, 2.0)
                for kind, a in [("paired", bb), ("complete", ss)]:
                    score = compare(a, flat, y, block)
                    good = np.isfinite(a)
                    for v in (15, 14):
                        aa, cc = [hit(np.where(good, w, np.nan), y, v / 3) for w in (a, flat)]
                        controls.append(
                            dict(
                                cycle=j,
                                comparison=kind,
                                thirds=v,
                                **score,
                                hits=aa["hits"],
                                false_alarms=aa["false_alarms"],
                                misses=aa["misses"],
                                constant_misses=cc["misses"],
                            )
                        )
            if mode == "entry":
                for kind, a, b in [
                    ("paired", bb, base[:, :, j]),
                    ("complete", ss, actual[:, :, j]),
                ]:
                    entry.append(dict(cycle=j, comparison=kind, **compare(a, b, y, block)))
        for j, i in EDGES:
            if mode != "header" and (j, i) != (3, 2):
                continue
            for kind, v in [("paired", direct), ("complete", service)]:
                a, b = v[:, :, j], v[:, :, i]
                prefix = dict(mode=mode, comparison=kind, new=j, old=i)
                cuts = [("all", None)]
                if mode == "header":
                    cuts += [
                        ("updated", a != b),
                        ("no_change", a == b),
                        ("up", a > b),
                        ("down", a < b),
                    ]
                    if 2024 in days.year:
                        cuts.append(
                            (
                                "without_May_2024",
                                ~((days.year == 2024) & (days.month == 5))[:, None],
                            )
                        )
                    if 2026 in days.year:
                        cuts.append(("from_Jan_3", np.asarray(days.dayofyear >= 3)[:, None]))
                    cuts += [
                        (str(year), np.asarray(days.year == year)[:, None])
                        for year in sorted(set(days.year))
                    ]
                for sub, mask in cuts:
                    contrasts.append(
                        dict(**prefix, subset=sub, unit="bin", **compare(a, b, y, block, mask))
                    )
                    use = np.isfinite(a) & np.isfinite(b)
                    if mask is not None:
                        use &= mask
                    if use.any():
                        step = (a - b)[use]
                        d2 = (step**2).mean()
                        cross = 2 * (step * (y - b)[use]).mean()
                        delta = (((a - y) ** 2 - (b - y) ** 2)[use]).mean()
                        require(abs(d2 - cross - delta) < 1.0e-9, "Revision identity")
                        revision.append(
                            dict(
                                **prefix,
                                subset=sub,
                                n=int(use.sum()),
                                step_sq=d2,
                                twice_cross=cross,
                                delta_mse=delta,
                            )
                        )
                for unit, arrays in [("bin", (a, b, y)), ("day", tuple(map(maximum, (a, b, y))))]:
                    if unit == "day":
                        contrasts.append(
                            dict(**prefix, subset="all", unit=unit, **compare(*arrays, block))
                        )
                    if mode == "header":
                        alerts.extend(alert_rows(dict(**prefix, unit=unit), *arrays, block))
        if mode == "header":
            for j, i in EDGES:
                # Only genuinely unretained values vary. An observed late bulletin
                # remains late. Unknown direct loss is in [0,max(y,9-y)].
                lo, hi = [], []
                for cycle in (j, i):
                    # An unretained earlier cycle can also replace a fallback
                    # when a later file is archived but late.
                    unknown = np.zeros(y.shape, dtype=bool)
                    for h in range(cycle + 1):
                        unknown |= ~np.isfinite(x[:, :, h]) & (h > source[:, :, cycle])
                    loss = np.abs(service[:, :, cycle] - y)
                    lo.append(np.where(unknown, 0.0, loss))
                    hi.append(np.where(unknown, np.maximum(y, 9 - y), loss))
                stress.append(
                    dict(
                        new=j,
                        old=i,
                        slots=y.size,
                        unknown_a=int(np.isnan(x[:, :, j]).sum()),
                        unknown_b=int(np.isnan(x[:, :, i]).sum()),
                        loose_lower=(lo[0] - hi[1]).mean(),
                        loose_upper=(hi[0] - lo[1]).mean(),
                    )
                )
    out.mkdir(parents=True, exist_ok=False)
    for name, rows in [
        ("coverage", cover),
        ("updates", contrasts),
        ("thresholds", alerts),
        ("sensitivity", stress),
        ("submission", entry),
        ("constant", controls),
        ("revisions", revision),
    ]:
        if rows:
            output(out / (name + ".csv"), rows)
    print("Scored", y.size, "target intervals across", len(days), "UTC days")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("data", type=Path)
    p.add_argument("out", type=Path)
    p.add_argument("--submission", type=Path)
    p.add_argument("--later", action="store_true", help="Use the disjoint 2026 target schedule")
    a = p.parse_args()
    if a.later:
        lock = json.loads(Path(__file__).with_name("later.json").read_bytes())
        for name, value in lock.items():
            require(digest(a.data / name) == value, "Changed " + name)
        analyze(a.data, a.out, pd.date_range("2026-01-01", "2026-09-30", tz="UTC"), a.submission)
    else:
        run(a.data, a.out, a.submission)
