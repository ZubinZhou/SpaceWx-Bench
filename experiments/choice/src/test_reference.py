"""Exhaustive small calendars for the numerical benchmark and its run limits."""

from itertools import combinations

from challenge import test as run_tests
from common import need, np
from metrics import runs
from operating import evaluate, flagged
from small import toy


def outcomes(d, q, base, mask):
    flags = []
    for i, row in enumerate(d.ids):
        k = next((j for j, x in enumerate(row) if x < 0 or x not in mask), 4)
        h = i // d.t
        if k == 4 or row[k] < 0:
            f = [base is not None and d.p[i, k, -1] > base[h]] * 6
        else:
            f = [d.p[i, k, j] > q[h, j] for j in range(5)] + [d.raw[i, k]]
        flags.append(f)
    flags = np.asarray(flags).reshape(2, d.t, 6)
    false = flags.any(0) & (d.y[: d.t, None] == 0)
    starts = false & ~np.vstack([np.zeros((1, 6), bool), false[:-1]])
    hits = []
    for i in range(1, d.t):
        if not d.y[i] or d.y[i - 1]:
            continue
        j = i
        yes = np.zeros(6, bool)
        while j < d.t and d.y[j]:
            for h in [0, 1]:
                if 24 * (h + 1) - 3 * (j - i) >= 12:
                    yes |= flags[h, j]
            j += 1
        if j < d.t:
            hits.append(yes)
    hits = np.asarray(hits, bool).reshape(-1, 6)
    n = hits.sum(0)
    s = starts.sum(0)
    f = 3 * false.sum(0)
    return np.stack((n, n - n[-1], f - f[-1], s - s[-1], (~hits & hits[:, [-1]]).sum(0)), axis=1)


def check(index):
    rng = np.random.default_rng(4440 + index)
    d = toy(rng, index)
    q = rng.integers(1, 5, (2, 5)) / 5
    base = np.array([0.4, 0.6]) if index % 2 else None
    d.cover = np.column_stack([d.ids >= 0, np.zeros(2 * d.t, bool)])
    d.linear = d.p[:, :, 0]
    d.raw = (rng.random(d.cover.shape) < 0.25) & d.cover
    reference = evaluate(flagged(d, q, base))
    run_break = []
    rows = list(run_tests(d, q[:, 0], base, "primary", {}, "header", run_break))
    values = []
    count = []
    for k in range(d.n + 1):
        for z in combinations(range(d.n), k):
            count.append((k, runs(d, set(z))))
            values.append(outcomes(d, q, base, z))
    data = np.asarray(values)
    k, r = np.asarray(count).T
    for scope, row in zip(["strict", "free", "any"], rows, strict=True):
        use = (k <= d.cap if scope != "any" else k <= d.n) & (
            (r <= 2) if scope == "strict" else True
        )
        v = data[use]
        if scope == "strict":
            for j, entry in enumerate(reference):
                need(
                    v[:, j, 0].min() == entry["minimum"]
                    and v[:, j, 4].max() == entry["max_bulletin_only"],
                    "count or identity",
                )
                for col, key in enumerate(["hit_diff", "hour_diff", "start_diff"], 1):
                    need(
                        v[:, j, col].max() == entry["max_" + key]
                        and v[:, j, col].min() == entry["min_" + key],
                        "paired DP",
                    )
        for col, key in enumerate(["hit_diff", "hour_diff", "start_diff", "direct_only"], 1):
            need(
                row["scope"] == scope and row["max_" + key] == v[:, 0, col].max(), "direct maximum"
            )
            if col < 4:
                need(row["min_" + key] == v[:, 0, col].min(), "direct minimum")
    for row in run_break:
        col = 2 if row["metric"] == "hour_diff" else 3
        active = (k <= d.cap) & (r <= row["runs"])
        need(row["upper"] == data[active, 0, col].max(), "run maximum")
        for key, lim in [("tie", 0), ("extra", 1)]:
            count0 = k[active & (data[:, 0, col] >= lim)]
            need(row[key + "_k"] == (count0.min() if len(count0) else ""), "break threshold")
    return len(data)


if __name__ == "__main__":
    print(
        "Verified numerical warning rules on",
        sum(check(i) for i in range(16)),
        "small lists from 16 calendars",
    )
