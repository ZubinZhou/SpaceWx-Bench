"""Nominal, fixed-fit uncertainty on common target dates. No resampling of stress endpoints."""

import argparse
from itertools import combinations
from pathlib import Path

from common import PRIMARY, load, np, write
from metrics import alert_fields, outcomes, panel


def day_totals(d, q):
    v = d.p[:, 0]
    z = alert_fields(d, v, q)
    daily = lambda a: a.reshape(-1, 8, d.m).sum(1)
    misses = np.zeros((d.t, d.m))
    seen = np.zeros_like(misses)
    for j, g in enumerate(z.events):
        misses[g[0]] = (~z.hit[:, j, :]).sum(0)
        seen[g[0]] = z.hit[:, j, :].any(0)
    false = z.starts.sum(0)
    b = daily(((v - d.y[:, None]) ** 2).reshape(2, d.t, d.m).sum(0)) / 16
    return {
        "brier": 1000 * b,
        "cost_per_100_days": 100 * daily(3 * misses + false),
        "detected_per_100_days": 100 * daily(seen),
        "false_per_100_days": 100 * daily(false),
        "false_h_per_100_days": 300 * daily(z.false.sum(0)),
    }


def paired(d, q, draws=10000):
    metrics = day_totals(d, q)
    n = len(metrics["brier"])
    if n < 84:
        return []
    vs = list(combinations(range(d.m), 2))
    i, j = np.array(vs).T
    rows = []
    for days in (28, 56):
        starts = np.arange(0, n, days)
        size = np.diff(np.r_[starts, n])
        rng = np.random.default_rng(1729 + days + n)
        w = rng.multinomial(len(size), np.ones(len(size)) / len(size), size=draws)
        for metric, x in metrics.items():
            nominal = x.mean(0)
            blocks = np.add.reduceat(x, starts, axis=0)
            trial = (w @ blocks) / (w @ size)[:, None]
            center = nominal[i] - nominal[j]
            diff = trial[:, i] - trial[:, j]
            bounds = np.quantile(diff, [0.025, 0.975], axis=0)
            # Unstudentized simultaneous band, across all 15 pairs in this metric/panel.
            width = np.quantile(np.abs(diff - center).max(1), 0.95)
            for k, (a, b) in enumerate(vs):
                v = center[k]
                rows.append(
                    dict(
                        panel=d.name,
                        metric=metric,
                        first=d.models[a],
                        second=d.models[b],
                        block_days=days,
                        blocks=len(starts),
                        draws=draws,
                        delta=v,
                        low=bounds[0, k],
                        high=bounds[1, k],
                        simultaneous_low=v - width,
                        simultaneous_high=v + width,
                    )
                )
    return rows


def main(a):
    frozen = load(a.seal)
    rows = []
    for name in PRIMARY + ["fixed-year26-held", "fixed-year25-wmo", "fixed-year26-wmo"]:
        d = outcomes(panel(a.bank, name))
        q = np.array(frozen[name.split("-")[0]]["thresholds"]["5"])
        rows.extend(paired(d, q))
    write(a.output, rows)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("bank", type=Path)
    p.add_argument("seal", type=Path)
    p.add_argument("output", type=Path)
    main(p.parse_args())
