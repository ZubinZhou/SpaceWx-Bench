"""How restrictive must a product change be to preserve the 2026 ordering?

Diagnostic of extremal losses, not constructed predictions. Output numerators
are in integer thirds. Divide by 3*2184 for the Kp MAE difference.
"""

import argparse
import itertools
from pathlib import Path
import numpy as np
import pandas as pd

from evaluate import H, digest, forecasts, observations, output, policy, require
from products import HERE, files

SEAL = "d8e3ddbf0c2720af07bca2b166db81a54086a23c003f6a878d20c2e95283bb56"


def profile(d, days):
    """Largest signed loss total for each restriction on the alternate product."""
    g, h = d
    b = int(g.sum())
    delta = (h - g).sum(axis=1)
    prefix = np.r_[0, np.cumsum(delta)]
    sub = prefix - np.minimum.accumulate(prefix)
    choices = b + np.cumsum(np.sort(delta)[::-1])
    k = np.flatnonzero(choices > 0)
    limits = dict(
        gfz=b,
        dgd=int(h.sum()),
        panel=max(b, int(h.sum())),
        once=b + int(max(prefix.max(), delta.sum() - prefix.min())),
        contiguous=b + int(sub.max()),
        daily=b + int(delta.clip(min=0).sum()),
        bin=b + int((h - g).clip(min=0).sum()),
    )
    for name, labels in [
        ("quarter", days.quarter),
        ("month", days.month),
        ("block", (days.dayofyear - 1) // 28),
    ]:
        limits[name] = b + sum(max(0, int(delta[labels == j].sum())) for j in set(labels))
    return limits, 0 if b > 0 else (int(k[0] + 1) if len(k) else None)


def run(folder):
    files()
    require(digest(HERE / "joint_stress.md") == SEAL, "Changed analysis")
    output_rows = []
    summary = []
    data = HERE / "data-2026"
    days = pd.date_range("2026-01-01", "2026-09-30", tz="UTC")
    x, post, _, sched, _ = forecasts(data, days)
    y = observations(data, days)
    labels = pd.read_csv(HERE / "estimated.csv")
    est = (
        labels[labels.target_utc.str.startswith("2026")]
        .estimated_thirds.to_numpy()
        .reshape(y.shape)
    )
    truth = np.stack((np.rint(y * 3).astype(int), est))
    absent = np.isnan(x)
    times = np.unique(sched[absent])
    require(len(times) == 2 and absent.sum() == 32, "Missing file IDs")
    default = policy(x, post, sched)[1]
    single = np.rint(default * 3).astype(int)
    factual = np.rint(np.where(absent, 0, x) * 3).astype(int)
    all_states = list(itertools.product(range(5), repeat=2))
    entry = dict(
        file0=pd.Timestamp(int(times[0]), tz="UTC").isoformat(),
        file1=pd.Timestamp(int(times[1]), tz="UTC").isoformat(),
    )
    for radius in [9, 2, 1]:
        lb = np.where(absent, np.maximum(0, single - radius * 3), factual)
        ub = np.where(absent, np.minimum(27, single + radius * 3), factual)
        results = []
        for s, t in all_states:
            arrival = post.copy()
            for i, slot in enumerate((s, t)):
                arrival[sched == times[i]] = times[i] + slot * 12 * H
            # Use only the selected source index. No guessed value enters a service score.
            choice = policy(np.zeros_like(x), arrival, sched)[2]

            def limits(c):
                k = choice[:, :, c]
                pick = lambda b: np.where(
                    k == -1, 6, np.take_along_axis(b, k[:, :, None], axis=2)[:, :, 0]
                )
                return pick(lb), pick(ub)

            a, b = limits(3)
            c, d = limits(2)
            high = np.maximum(abs(truth - a), abs(truth - b))
            low = abs(truth - np.clip(truth, c, d))
            change = np.where(choice[:, :, 3] != choice[:, :, 2], high - low, 0)
            caps, min_days = profile(change, days)
            row = dict(
                radius=radius,
                lag0=s,
                lag1=t,
                files=int(s < 4) + int(t < 4),
                **entry,
                **caps,
                min_days=min_days,
            )
            output_rows.append(row)
            results.append(row)
        for budget in range(3):
            valid = [r for r in results if r["files"] <= budget]
            best = {key: max(r[key] for r in valid) for key in caps}
            n = [r["min_days"] for r in valid if r["min_days"] is not None]
            summary.append(
                dict(
                    radius=radius,
                    budget=budget,
                    configurations=len(valid),
                    n=y.size,
                    denominator=3 * y.size,
                    **best,
                    min_days=min(n) if n else None,
                )
            )
    out = pd.read_csv(folder / "envelopes.csv")
    given = out[(out.phase == "kp-2026") & (out.new == 3) & (out.old == 2)].set_index("budget")
    for rec in summary:
        if rec["radius"] == 9:
            for key in ("gfz", "dgd", "daily", "bin"):
                require(
                    rec[key] == int(round(given.loc[rec["budget"], key + "_upper"] * 3 * y.size)),
                    "Cross-check DP",
                )
    output(folder / "scenarios.csv", output_rows)
    output(folder / "stress.csv", summary)
    print(len(output_rows), "arrival and radius configurations verified")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("products", type=Path)
    run(p.parse_args().products)
