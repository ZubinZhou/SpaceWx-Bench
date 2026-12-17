"""Check enumeration, ranking, event boundaries, cost tradeoffs and count dominance by brute force."""

import argparse
from itertools import combinations
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace

from bounds import problem
from common import MODELS, need, np
from compile_scores import compiled, replay
from dp_adapter import bounds, negative
from metrics import SCALE, runs, services, weights
from scan import execute, summarize
from trade import TOL


def toy(rng, t):
    n = int(rng.integers(5, 12))
    l = int(rng.integers(10, 25))
    m = 6
    bins = rng.choice([0, 1], size=l, p=[0.6, 0.4])
    if t == 0:
        bins[:] = 0
    if t == 1:
        bins[:] = 1
    lead = np.repeat([24, 48], l)
    ids = np.full((l * 2, 4), -1, "i4")
    cuts = rng.integers(2, size=n)
    cuts[0] = 0
    p = rng.integers(6, size=(l * 2, 5, m)) / 5.0
    for i in range(len(ids)):
        z = int(rng.integers(0, 5))
        v = int(rng.integers(n - 3))
        ids[i, :z] = v + rng.choice(4, z, replace=False)
        ids[i, :z] = np.sort(ids[i, :z])[::-1]
        p[i, :, -1] = p[i, 0, -1]
        p[i, z:] = p[i, 0, -1]
    if t % 5 == 0:
        p[:, :, 1] = p[:, :, 0]
    if t == 2:
        p[:] = 0.5
    y = np.tile(bins, 2)
    d = SimpleNamespace(
        n=n,
        t=l,
        m=m,
        name="toy",
        models=MODELS,
        lead=lead,
        y=y,
        kp=y * 15,
        cap=int(rng.integers(2, n + 1)),
        files=np.array([str(i) for i in range(n)]),
        p=p,
        cuts=cuts,
        ids=ids,
        length=(ids >= 0).sum(1),
        legacy=False,
    )
    d.w, d.den = weights(d)
    return d


def independent(d, mask, q, advance, join, combined):
    # Per-row Python fallback walk, no compiled subset or event functions.
    r = [next((j for j, k in enumerate(row) if k < 0 or k not in mask), 4) for row in d.ids]
    v = d.p[np.arange(2 * d.t), r]
    b = np.rint((v - d.y[:, None]) ** 2 * SCALE).astype(np.int64).sum(0)
    yes = [i for i in range(d.t) if d.y[i]]
    groups = []
    for i in yes:
        if not groups or i > groups[-1][-1] + join + 1:
            groups.append([])
        groups[-1].append(i)
    x = np.zeros((4, d.m), dtype=np.int64)
    x[0] = b
    for rows0 in [[0, 1]] if combined else [[0], [1]]:
        for event in groups:
            if event[0] <= join or event[-1] >= d.t - 1 - join:
                continue
            anyhit = np.zeros(d.m, bool)
            for j in rows0:
                for i in event:
                    if 24 * (j + 1) - 3 * (i - event[0]) >= advance:
                        anyhit |= v[j * d.t + i] > q[j]
            x[1] += ~anyhit
        last = np.zeros(d.m, bool)
        for i in range(d.t):
            now = np.zeros(d.m, bool)
            if not d.y[i]:
                for j in rows0:
                    now |= v[j * d.t + i] > q[j]
            x[2] += now & ~last
            x[3] += now
            last = now
    return x


def evaluate(a, folder, k):
    rng = np.random.default_rng(7654 + k)
    d = toy(rng, k)
    q = rng.integers(6, size=(2, d.m)) / 5
    combined = bool(k % 2)
    join = k % 3
    advance = (12, 24)[(k // 2) % 2]
    c = compiled(d, q, join=join, advance=advance, combined=combined)
    good = []
    allvalues = []
    for v in range(d.cap + 1):
        for mask in combinations(range(d.n), v):
            if sum(i - 1 not in mask for i in mask) > 2:
                continue
            z = independent(d, mask, q, advance, join, combined)
            need(np.array_equal(replay(c.terms, mask), z), "polynomial")
            allvalues.append(z)
            if runs(d, set(mask)) <= 2:
                good.append(z)

    def check(board, zs, metric):
        scores0 = np.stack([services(z)[metric] for z in zs])
        lead = scores0.min(1)
        for r in board:
            j = d.models.index(r["model"])
            v = scores0[:, j]
            g = np.delete(scores0, j, axis=1).min(1) - v
            unit = d.den if metric == "brier" else 1
            need(np.sum(g > 0) == r["wins"] and np.sum(g == 0) == r["tied"], "ties")
            for f, goal in [("margin", g.max()), ("regret", (v - lead).max()), ("worst", v.max())]:
                need(abs(goal / unit - r[f]) < 1.0e-12, f)
            if metric == "brier":
                for f, tol in [("gt01", 100), ("gt10", 10), ("gt25", 4)]:
                    need(r[f] == np.sum(g > d.den // tol), "margin counts")
            if d.cap and r["clock_rule"] == "strict":
                p = problem(d, c, metric, j, None)
                val, mask = bounds(
                    negative(p), [d.cap], [2], list(map(int, np.flatnonzero(d.cuts)))
                )[d.cap, 2]
                need(-val == v.max(), "suffix DP")

    raw, seconds = execute(c, d, a.exe, folder, "finite")
    summary = summarize(raw, d, c)
    for key, zs, metric in [
        ("strict", good, "brier"),
        ("strict", good, "cost3"),
        ("eligible", allvalues, "brier"),
    ]:
        check([r for r in summary if r["clock_rule"] == key and r["score"] == metric], zs, metric)
    mat = np.array(good)
    b = mat[:, 0]
    gap = b - b.min(1)[:, None]
    cost = 3 * mat[:, 1] + mat[:, 2]
    cr = cost - cost.min(1)[:, None]
    raw, _ = execute(c, d, a.trade, folder, "trade")
    for j, tol in enumerate(TOL):
        delta = np.where(gap <= round(d.den * tol), cr, 10**9).min(1)
        row = raw[j]
        need(
            int(row["zero"]) == np.sum(delta == 0)
            and int(row["min"]) == min(delta)
            and int(row["max"]) == max(delta),
            "tradeoff",
        )
    raw, _ = execute(c, d, a.pareto, folder, "dom")
    pos = gap.argmin(1)
    unique = (gap == 0).sum(1) == 1
    x = mat[:, 1:]
    dom = x - x[np.arange(len(x)), :, pos][:, :, None]
    dominated = ((dom <= 0).all(1) & (dom < 0).any(1)).any(1)
    need(int(raw[0]["dominated"]) == np.sum(unique & dominated), "dominance")
    need(int(raw[0]["tied"]) == np.sum(~unique), "ties")
    old = pos[0]
    change = mat[:, 1, old] - mat[0, 1, old]
    for r in raw:
        j = int(r["model"])
        sel = unique & (True if j == -1 else pos != old if j == -2 else pos == j)
        need(
            np.sum(sel & (change > 0)) == int(r["old_harmed"])
            and np.sum(sel & (change < 0)) == int(r["old_helped"]),
            "harm counts",
        )
        if sel.any():
            need(max(change[sel]) == int(r["old_miss_delta"]), "conditional misses")
    return len(good), len(allvalues)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for name in ["exe", "trade", "pareto"]:
        p.add_argument(name, type=Path)
    p.add_argument("--count", type=int, default=48)
    a = p.parse_args()
    with TemporaryDirectory() as td:
        records = [evaluate(a, Path(td) / str(i), i) for i in range(a.count)]
    print("Small problems, strict lists, eligible lists:", len(records), *map(sum, zip(*records)))
