"""Time reweighting on a fixed shared-file calendar."""

from protocol import np, ex, read, tasks, raw, gaps, solve, pairs
from panels3 import all_tasks, flare
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from copy import copy
import csv
import ctypes as ct
import os
import time

weighted = ct.CDLL(str(Path("weighted.dll").resolve())).weighted
weighted.argtypes = [ct.c_int] * 6 + [ct.c_void_p] * 4
weighted.restype = None
B = 999
blocks = [27, 7, 54]
workers = min(8, os.cpu_count() or 1)
out = Path("out")
out.mkdir(exist_ok=True)
scope = ex / "unified/scope/out"


def write(name, rows):
    with (out / (name + ".csv")).open("w", encoding="utf8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=rows[0], lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


def day(s):
    return date.fromisoformat(str(s)[:10])


def design(first, last):
    n = (day(last) - day(first)).days + 1
    W = [np.ones(n, dtype="i4")]
    for k in blocks:
        rng = np.random.default_rng(20261218 + k + n * 100)
        starts = rng.integers(n, size=(B, (n + k - 1) // k))
        ids = ((starts[:, :, None] + np.arange(k)) % n).reshape(B, -1)[:, :n]
        W.extend(np.bincount(x, minlength=n) for x in ids)
    assert np.all(np.sum(W, axis=1) == n)
    for a in range(0, n, 27):
        v = np.ones(n, dtype="i4")
        v[a : a + 27] = 0
        W.append(v)
    return np.ascontiguousarray(W, dtype="i4")


def daily(u, days, n, m):
    # Add each unit's changes in ascending file order. Future files are still present.
    S = 1 << max([1] + [a.keys[-1] - a.keys[0] for a in u if a.keys])
    assert S <= 16
    base = np.zeros((n, m), dtype="i8")
    ix = []
    change = []
    cache = {}
    for a, dt in zip(u, days, strict=True):
        assert 0 <= dt < n
        base[dt] += a.v[0, :m]
        for k, i in enumerate(a.keys):
            offsets = tuple(i - j - 1 for j in a.keys[:k])
            if offsets not in cache:
                cache[offsets] = sum(
                    (((np.arange(S) >> j) & 1) << r for r, j in enumerate(offsets)),
                    np.zeros(S, dtype=int),
                )
            z = cache[offsets]
            v = a.v[z + (1 << k), :m] - a.v[z, :m]
            if np.any(v):
                ix.append(np.column_stack((np.full(S, dt), np.arange(S) + i * S)))
                change.append(v)
    if not ix:
        return S, base, np.zeros((0, 2), dtype="i8"), np.zeros((0, m), dtype="i8")
    return S, base, np.concatenate(ix), np.concatenate(change)


def optimizer(t, u, days, W, m):
    n = W.shape[1]
    S, base, ix, change = daily(u, days, n, m)
    given = W @ base
    cut = gaps(t)
    assert t.cap == t.n // 20

    def interval(pair):
        i, j = pair
        v = change[:, i] - change[:, j]
        keep = v != 0
        terms = np.ascontiguousarray(np.column_stack((ix[keep], v[keep])), dtype="i8")
        assert abs(terms[:, 2]).sum() * n < 2**60
        ans = np.zeros(len(W), dtype="i8")
        if len(terms):
            weighted(
                t.n,
                S,
                t.cap,
                n,
                len(W),
                len(terms),
                *[x.ctypes.data for x in (cut, W, terms, ans)],
            )
        assert max(ans) <= 0
        return ans + given[:, i] - given[:, j]

    return given, interval


def verify(t, u, days, W, m, sol, idx):
    # Independent forward solver on one nonconstant weight vector.
    obj = copy(t)
    obj.names = t.names[:m]
    units = [
        tasks.unit(a.keys, a.v[:, :m] * int(W[idx, d]), a.label)
        for a, d in zip(u, days, strict=True)
    ]
    D, b = raw(obj, units, m)
    for (i, j), v in sol.items():
        x, mask = solve(t, D[:, :, i] - D[:, :, j], t.cap, 2)
        assert x + b[i] - b[j] == v[idx], (i, j, idx, x, b[i], b[j], v[idx])
        lost = set(mask)
        score = sum(
            a.v[sum(1 << k for k, id in enumerate(a.keys) if id in lost)] for a in units
        )
        assert score[i] - score[j] == v[idx]


def slices():
    for i, k in enumerate(blocks):
        yield k, slice(1 + B * i, 1 + B * (i + 1))


def qtile(v):
    return dict(
        zip(
            ["p025", "median", "p975"],
            np.quantile(v, [0.025, 0.5, 0.975], method="inverted_cdf").tolist(),
        )
    )


def stats(t, tag, units, den, first, last, dates, prior):
    start = time.time()
    m = t.core
    W = design(first, last)
    days = np.array([(day(x) - day(first)).days for x in dates])
    G, run = optimizer(t, units, days, W, m)
    assert np.array_equal(G[0], t.calc(())[tag][:m])
    norm = np.ones(len(W), dtype="i8")
    if den > 1:
        assert den % len(units) == 0
        norm = W @ np.bincount(days, minlength=W.shape[1]) * (den // len(units))
        assert norm[0] == den and min(norm) > 0
    info = dict(task=t.code, period=t.period, metric=tag)
    original = []
    for i, j in pairs(range(m), 2):
        a, b = t.names[i], t.names[j]
        r = prior[t.code, t.period, tag, a, b]
        assert int(r["den"]) == den and G[0, i] - G[0, j] == int(r["intact"])
        if r["state"] == "b":
            i, j = j, i
        original.append((i, j, r))
    jobs = [(i, j) for i in range(m) for j in range(m) if i != j]
    with ThreadPoolExecutor(workers) as pool:
        sol = dict(zip(jobs, pool.map(run, jobs)))
    verify(t, units, days, W, m, sol, 1)
    if tag == "U48" and t.period == "2025":
        L = np.zeros((len(W), m, m), dtype="i8")
        for (i, j), v in sol.items():
            L[:, i, j] = v
        np.savez("selection.npz", G=G, L=L, names=t.names[:m])
    rr = []
    drops = []
    for i, j, r in original:
        eligible = r["state"] in ("a", "b")
        low = int(r["low"]) if r["state"] != "b" else -int(r["high"])
        v = G[:, i] - G[:, j]
        assert (low > 0) == eligible
        if (i, j) in sol:
            assert sol[i, j][0] == low
        if (j, i) in sol:
            assert sol[j, i][0] == (
                -int(r["high"]) if r["state"] != "b" else int(r["low"])
            )
        meta = dict(
            **info,
            a=t.names[i],
            b=t.names[j],
            kind=("separate" if r["separate"] in ("a", "b") else "added")
            if eligible
            else "ambiguous",
            intact=v[0] / den,
            lower=low / den,
        )
        for k, z in slices():
            x = sol[i, j][z]
            y = sol[j, i][z]
            assert np.all(x <= -y)
            rr.append(
                dict(
                    **meta,
                    days=W.shape[1],
                    length=k,
                    draws=B,
                    intact_a=(v[z] > 0).sum(),
                    intact_tied=(v[z] == 0).sum(),
                    strict_a=(x > 0).sum(),
                    strict_b=(y > 0).sum(),
                    touch=(x == 0).sum(),
                    **qtile(x / norm[z]),
                )
            )
        for h, a in enumerate(range(0, W.shape[1], 27)):
            idx = 1 + B * 3 + h
            drops.append(
                dict(
                    **meta,
                    omit_start=day(first) + timedelta(days=a),
                    omit_days=min(27, W.shape[1] - a),
                    new_lower=sol[i, j][idx] / norm[idx],
                    new_upper=-sol[j, i][idx] / norm[idx],
                )
            )
    print(info, "jobs", len(jobs), "seconds", round(time.time() - start, 1), flush=True)
    return rr, drops


def main():
    prior = {
        (r["task"], r["period"], r["metric"], r["a"], r["b"]): r
        for r in read(scope / "pairs.csv")
        if r["pct"] == "5" and r["runs"] == "2"
    }
    rows = []
    deletes = []
    for t in all_tasks():
        if t.code == "T1":
            calendar = t.events.st.d.target
        elif t.code == "T2":
            calendar = sorted(flare.source()["panels"][t.period])
        else:
            calendar = [x for x, _ in t.rules["files"]]
        for tag in dict(T1=["H", "Brier", "U48"], T2=["H", "Brier"], T3=["MAE", "MSE"])[
            t.code
        ]:
            u, _, den = t.metrics[tag]
            dates = [
                calendar[int(a.label)] if tag == "Brier" and t.code == "T1" else a.label
                for a in u
            ]
            r, d = stats(t, tag, u, den, min(calendar), max(calendar), dates, prior)
            rows.extend(r)
            deletes.extend(d)
    write("blocks", rows)
    write("delete", deletes)


if __name__ == "__main__":
    main()
