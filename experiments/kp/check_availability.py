"""Exhaust all missing status assignments and all allowed Kp thirds on small date chains."""

from itertools import product
import json
import numpy as np
from availability import chain, solve, EDGES, H


def check(seed):
    gen = np.random.default_rng(seed)
    n = 2 + seed % 4
    hours = 12 * H * np.arange(2 * n + 2, dtype="int64")
    unknown = np.sort(gen.choice(len(hours), 2, replace=False))
    lateness = gen.choice([0, 0, 0, 1, 8, 13], len(hours))
    # Every third case forces a single missing publication to affect both dates.
    if seed % 3 == 0:
        unknown = np.array([2, 3])
        lateness[4] = 8
    actual = hours + lateness * H
    target = gen.integers(0, 28, (n, 2))
    forecasts = gen.integers(0, 28, (n, 2, 4)).astype(float)
    keys = 2 * np.arange(n)[:, None] + np.arange(4)[None, :]
    scheduled = np.repeat(hours[keys][:, None, :], 2, axis=1)
    posted = np.repeat(actual[keys][:, None, :], 2, axis=1)
    forecasts[np.isin(scheduled, hours[unknown])] = np.nan
    radius = [9, 2, 1][(seed // 3) % 3]
    delay = bool(seed % 2)
    arrival, lower, upper = chain(forecasts / 3, posted, scheduled, target / 3, radius)
    observed = solve(arrival, lower, upper, delay)
    budget = np.full((3, 4, 2), 10**8, dtype=int)
    budget[:, :, 1] *= -1
    choices = [None, 0, 12, 24, 36] if delay else [None, 0]
    for trial in product(choices, repeat=len(unknown)):
        count = sum(v is not None for v in trial)
        lookup = dict(zip(unknown, trial))
        result = np.zeros((4, 2), dtype=int)
        for t in range(n):
            for j in range(2):
                series = forecasts[t, j]
                options = []
                stamps = []
                for f, k in enumerate(keys[t]):
                    if k in lookup and lookup[k] is not None:
                        base = 6
                        for u in range(f):
                            if np.isfinite(series[u]) and posted[t, j, u] <= scheduled[t, j, f]:
                                base = int(series[u])
                        options.append(
                            range(max(base - 3 * radius, 0), min(base + 3 * radius, 27) + 1)
                        )
                        stamps.append(hours[k] + lookup[k] * H)
                    elif k in lookup:
                        options.append([0])
                        stamps.append(int(hours[-1] + 10 * H))
                    else:
                        options.append([int(series[f])])
                        stamps.append(actual[k])
                losses = []
                for preds in product(*options):
                    row = []
                    for cycle in range(4):
                        value = 6
                        for k in range(cycle + 1):
                            if stamps[k] <= scheduled[t, j, cycle]:
                                value = preds[k]
                        row.append(abs(int(target[t, j]) - value))
                    losses.append([row[a] - row[b] for a, b in EDGES])
                result[:, 0] += np.min(losses, axis=0)
                result[:, 1] += np.max(losses, axis=0)
        for i in range(count, 3):
            budget[i, :, 0] = np.minimum(budget[i, :, 0], result[:, 0])
            budget[i, :, 1] = np.maximum(budget[i, :, 1], result[:, 1])
    if not np.array_equal(observed, budget):
        raise ValueError((seed, radius, delay, observed, budget))
    return budget.size


if __name__ == "__main__":
    n = 72
    total = sum(check(i) for i in range(n))
    print(
        json.dumps(
            dict(
                status="passed",
                small_panels=n,
                checked_endpoints=total,
                scheduling=["on_time", "delayed"],
                radii=[1, 2, 9],
            )
        )
    )
