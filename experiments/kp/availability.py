"""Exact bounded sensitivity of MAE differences to missing files shared across dates."""

import argparse
import itertools
import json
from pathlib import Path
import numpy as np
import pandas as pd

from evaluate import DAYS, H, EDGES, forecasts, observations, check_files, digest, require, output

NEVER = 4
BIG = 100000000


def states(arrival, delayed):
    """Each state fixes the arrival of the entire midnight/noon pair on one issue date."""
    unknown = arrival < 0
    choices = list(range(5)) if delayed else [0, NEVER]
    allowed = [choices if gap else [i] for gap, i in zip(unknown, arrival)]
    a = np.array(list(itertools.product(*allowed)), dtype=int)
    return a, ((a != NEVER) & unknown).sum(axis=1)


def edges(left, right, lo, hi):
    """Return lower and upper integer losses per new/old edge for each state pair."""
    lag = np.concatenate(
        [np.repeat(left, len(right), axis=0), np.tile(right, (len(left), 1))], axis=1
    )
    cycles = np.arange(4)
    selected = np.where(lag[:, None, :] + cycles <= cycles[:, None], cycles, -1).max(axis=2)
    # Index -1 refers to the always-available Kp=2 default.
    a = selected[:, [j for j, i in EDGES]]
    b = selected[:, [i for j, i in EDGES]]
    low = np.where(a == b, 0, lo[a] - hi[b])
    high = np.where(a == b, 0, hi[a] - lo[b])
    return np.stack([low, -high], axis=2).reshape(len(left), len(right), len(EDGES), 2)


def solve(arrival, losses, maximum, delayed):
    """Index -1 in arrival means a missing file. Costs count sources only once."""
    require(len(arrival) == len(losses) + 1 == len(maximum) + 1, "Time chain")
    n = int((arrival < 0).sum())
    left, w = states(arrival[0], delayed)
    history = np.full((len(left), int(w.max()) + 1, len(EDGES), 2), BIG, dtype=np.int32)
    history[np.arange(len(w)), w] = 0
    for statuses, loss, cap in zip(arrival[1:], losses, maximum):
        right, cost = states(statuses, delayed)
        delta = edges(left, right, loss, cap).astype(np.int32)
        length = history.shape[1]
        # A transition depends on the two selected vintages only. Reduce redundant
        # row pairs before propagating the whole restoration budget.
        nex = np.full((len(right), length + int(cost.max()), len(EDGES), 2), BIG, dtype=np.int32)
        for j, k in enumerate(cost):
            nex[j, k : k + length] = np.min(history + delta[:, j, None, :, :], axis=0)
        history, left = nex, right
    extrema = history.min(axis=0)
    extrema = np.minimum.accumulate(extrema, axis=0)
    extrema[:, :, 1] *= -1
    require(len(extrema) == n + 1 and np.all(extrema[0, :, 0] == extrema[0, :, 1]), "Zero budget")
    return extrema


def chain(x, post, clock, y, radius=9):
    """Condense each day to exact integer losses in thirds, respecting file boundaries."""
    require(
        np.all(np.isnan(x) == np.isnan(x[:, 0:1])) and np.all(post == post[:, 0:1]),
        "Inconsistent copy",
    )
    step = 12 * H
    available = np.isfinite(x[:, 0])
    delta = (np.where(available, post[:, 0], clock[:, 0]) - clock[:, 0] + step - 1) // step
    delays = np.where(available, np.clip(delta, 0, NEVER), -1)
    require(
        np.array_equal(delays[1:, :2], delays[:-1, 2:])
        and np.array_equal(clock[1:, 0, :2], clock[:-1, 0, 2:]),
        "Shared publication status",
    )
    arrival = np.vstack([delays[:, :2], delays[-1:, 2:]])
    obs = np.rint(3 * y).astype(int)
    values = np.rint(3 * x)
    # Anchor each unretained candidate to the factual service at its own deadline,
    # regardless of what other unknown files are varied in the counterfactual.
    low, high = [], []
    for j in range(4):
        anchor = np.full_like(y, 6.0)
        for i in range(j + 1):
            ok = available[:, i] & (post[:, 0, i] <= clock[:, 0, j])
            anchor[ok] = values[ok, :, i]
        start = np.where(available[:, j, None], values[:, :, j], np.maximum(0, anchor - 3 * radius))
        end = np.where(available[:, j, None], values[:, :, j], np.minimum(27, anchor + 3 * radius))
        low.append(np.abs(obs - np.clip(obs, start, end)).sum(axis=1))
        high.append(np.maximum(end - obs, obs - start).sum(axis=1))
    base = np.abs(obs - 6).sum(axis=1)
    return (
        arrival,
        np.column_stack(low + [base]).astype(int),
        np.column_stack(high + [base]).astype(int),
    )


def run(folder, results, out, later):
    if later:
        days = pd.date_range("2026-01-01", "2026-09-30", tz="UTC")
        for n, value in json.loads(Path(__file__).with_name("later.json").read_bytes()).items():
            require(digest(folder / n) == value, "Changed panel")
    else:
        days = DAYS
        check_files(folder)
    x, t, _, s, _ = forecasts(folder, days)
    y = observations(folder, days)
    constraints = [(r, chain(x, t, s, y, r)) for r in (9, 2, 1)]
    actual = pd.read_csv(results / "updates.csv")
    actual = actual[
        (actual["mode"] == "header")
        & (actual.comparison == "complete")
        & (actual.subset == "all")
        & (actual.unit == "bin")
    ]
    loose = pd.read_csv(results / "sensitivity.csv")
    rows = []
    for (r, inputs), delayed in itertools.product(constraints, (False, True)):
        bounds = solve(*inputs, delayed) / (3 * y.size)
        for j, (new, old) in enumerate(EDGES):
            point = actual[(actual.new == new) & (actual.old == old)].delta.item()
            base = loose[(loose.new == new) & (loose.old == old)].iloc[0]
            lo, hi = bounds[:, j, :].T
            require(
                abs(lo[0] - point) < 1.0e-9
                and lo[-1] >= base.loose_lower - 1.0e-9
                and hi[-1] <= base.loose_upper + 1.0e-9,
                "Bound or zero budget",
            )
            reverse = np.flatnonzero(hi > 0 if point < 0 else lo < 0) if point != 0 else []
            for b in range(len(lo)):
                rows.append(
                    dict(
                        model="delayed" if delayed else "on_time",
                        new=new,
                        old=old,
                        radius=r,
                        missing_files=len(lo) - 1,
                        budget=b,
                        baseline=point,
                        lower=lo[b],
                        upper=hi[b],
                        min_strict_reversal=int(reverse[0]) if len(reverse) else None,
                    )
                )
    output(out, rows)
    print("Verified zero-budget points, containment and", len(rows), "individual bounds.")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for key in ("panel", "scores", "out"):
        p.add_argument(key, type=Path)
    p.add_argument("--later", action="store_true")
    a = p.parse_args()
    run(a.panel, a.scores, a.out, a.later)
