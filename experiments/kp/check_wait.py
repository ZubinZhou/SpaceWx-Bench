"""Construct a first-available minute per cycle from the flat file, then check all 61 clocks."""

import argparse
from datetime import timedelta
import json

import numpy as np

from check_wire import Path, need, read_wire, table, time, check


def column(items, keys):
    out = {tuple(x[k] for k in keys): x for x in items}
    need(len(out) == len(items), "Duplicate result")
    return out


def match(record, **values):
    for name, x in values.items():
        need(np.isclose(float(record[name]), x, rtol=0, atol=1e-10), f"{record} {name} {x}")


def run(folder, local, phase, first):
    labels = table(folder / "observations.csv")
    keys = [time(r["target_utc"]) for r in labels]
    n = len(keys)
    candidates = np.full((n, 4), -1)
    arrivals = np.full((n, 4), 99)
    for i, key in enumerate(keys):
        for j in range(4):
            target = key.replace(hour=0)
            t = target - timedelta(days=2 - j // 2) + timedelta(hours=(j % 2) * 12, minutes=30)
            if t not in first:
                continue
            stamp, head, x = first[t]
            lag = int((max(stamp, head) - t).total_seconds() / 60)
            need(lag < 720, "Latency")
            arrivals[i, j] = lag
            candidates[i, j] = x[(8 if j < 2 else 0) + key.hour // 3]
    y = np.array([int(r["kp_thirds"]) for r in labels])
    cycles = column(check(local / "cycles.csv", phase), ["subset", "minutes", "cycle"])
    edges = column(check(local / "complete.csv", phase), ["subset", "minutes", "new", "old"])
    shifts = column(check(local / "effects.csv", phase), ["subset", "minutes", "new", "old"])
    filters = {"all": np.ones(n, bool)}
    if phase == "kp-2026":
        filters["without_Jan_20"] = np.array([k.date().isoformat() != "2026-01-20" for k in keys])
    ids = np.array([(q.year - keys[0].year) * 14 + (q.timetuple().tm_yday - 1) // 28 for q in keys])
    rng = np.random.default_rng(140326)
    counts = [14, 14, 14] if phase == "kp" else [10]
    nb = sum(counts)
    need(ids.max() + 1 == nb, "Calendar blocks")
    draws = np.hstack([rng.multinomial(m, np.ones(m) / m, 10000) for m in counts])
    for g in range(61):
        direct = (arrivals <= g) & (candidates >= 0)
        src = np.full_like(candidates, -1)
        pred = np.full_like(candidates, 6)
        for j in range(4):
            # A message late at its own slot can still arrive before the next slot.
            # Read back in reverse chronological order until each target is filled.
            for k in range(j, -1, -1):
                use = (
                    (src[:, j] < 0)
                    & (candidates[:, k] >= 0)
                    & (arrivals[:, k] <= g + 720 * (j - k))
                )
                src[use, j] = k
                pred[use, j] = candidates[use, k]
        if not g:
            orig, initial = pred, src
        for name, mask in filters.items():
            truth = y[mask, None]
            x = pred[mask]
            s = src[mask]
            initial_x = orig[mask]
            errors = np.abs(truth - x)
            diff = errors - np.abs(truth - initial_x)

            sizes = np.bincount(ids[mask], minlength=nb)
            den = 3 * np.sum(draws * sizes[None, :], axis=1)

            def verify_interval(row, v):
                cost = np.bincount(ids[mask], weights=v, minlength=nb)
                changes = int(np.count_nonzero(cost))
                match(row, net_loss_blocks=changes)
                if changes < 2:
                    need(not row["low"] and not row["high"], "Degenerate interval")
                else:
                    scores = np.sum(draws * cost[None, :], axis=1) / den
                    lo, hi = np.quantile(scores, [0.025, 0.975])
                    match(row, low=lo, high=hi)

            def avg(v):
                return v.sum() / (3 * len(v))

            for j in range(4):
                r = cycles.pop((name, str(g), str(j)))
                verify_interval(r, diff[:, j])
                new = s[:, j] != initial[mask, j]
                match(
                    r,
                    n=mask.sum(),
                    direct=direct[mask, j].sum(),
                    delta=avg(diff[:, j]),
                    mae=avg(errors[:, j]),
                    fallback=(s[:, j] < 0).sum(),
                    new_source=new.sum(),
                    replace_default=(new & (initial[mask, j] < 0)).sum(),
                    changed=(x[:, j] != initial_x[:, j]).sum(),
                    hits=((truth[:, 0] >= 15) & (x[:, j] >= 15)).sum(),
                    misses=((truth[:, 0] >= 15) & (x[:, j] < 15)).sum(),
                    false_alarms=((truth[:, 0] < 15) & (x[:, j] >= 15)).sum(),
                )
            for j, i in [(1, 0), (2, 1), (3, 2), (3, 0)]:
                k = (name, str(g), str(j), str(i))
                gap = errors[:, j] - errors[:, i]
                adj = diff[:, j] - diff[:, i]
                r = edges.pop(k)
                t = shifts.pop(k)
                match(
                    r,
                    delta=avg(gap),
                    paired=(direct[mask, j] & direct[mask, i]).sum(),
                    n=len(gap),
                    changed=(x[:, j] != x[:, i]).sum(),
                )
                match(t, delta=avg(adj), wait_new=avg(diff[:, j]), wait_old=avg(diff[:, i]))
                verify_interval(r, gap)
                verify_interval(t, adj)
    need(not cycles and not shifts and not edges, "Unexpected cases")
    return len(filters) * 61 * 4


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for name in ["data", "later", "out"]:
        p.add_argument(name, type=Path)
    a = p.parse_args()
    f, _ = read_wire(None)
    total = run(a.data, a.out, "kp", f) + run(a.later, a.out, "kp-2026", f)
    print(
        json.dumps(
            dict(
                status="passed",
                cycle_rows=total,
                gap_rows=total,
                shift_rows=total,
                intervals="all 61 deadlines, all cycles and comparisons, including Jan 20 deletion",
            ),
            indent=2,
        )
    )
