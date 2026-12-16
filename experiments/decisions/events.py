"""Event comparisons. No labels or forecasts are required for public replay."""

from pathlib import Path
import sys
import csv
import numpy as np

M = "tree linear attention grud carry tcn itrans".split()
P = ("1993-1996", "2022-2025")
GROUPS = "old_clear old_gap old_storm_clear old_storm_gap fresh_clear fresh_gap fresh_storm_clear fresh_storm_gap none ongoing entry".split()
here = Path(__file__).resolve().parent


def save(file, header, rows):
    file.parent.mkdir(exist_ok=True, parents=True)
    with file.open("x", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(header.split())
        w.writerows(rows)


def reduce(file, out):
    # Publish only loss contrasts and group sizes. Pool outcome counts over four years.
    x = np.load(file, allow_pickle=False).reshape(2, 56, 11, 63)
    a = x[..., 7:].reshape(2, 56, 11, 7, 4, 2)
    delta = (a[..., 1:3, :] - a[..., 3:, :]).reshape(2, 56, 11, 28)
    save(
        out / "groups.csv",
        "period group n entries presence",
        (
            [p, g, *x[i, :, j, 4:7].sum(0).astype(int)]
            for i, p in enumerate(P)
            for j, g in enumerate(GROUPS)
        ),
    )
    save(
        out / "blocks.csv",
        "period block group n "
        + " ".join(m + "_" + v + "_" + e for m in M for v in "DW" for e in "EP"),
        (
            [p, b, g, int(x[i, b, j, 4]), *delta[i, b, j]]
            for i, p in enumerate(P)
            for b in range(56)
            for j, g in enumerate(GROUPS[:8])
        ),
    )
    save(
        out / "composition.csv",
        "period group service single entry_sum presence_sum",
        (
            [p, g, m, v, *delta[i, :, j + 8].sum(0).reshape(7, 2, 2)[k, view_idx]]
            for i, p in enumerate(P)
            for j, g in enumerate(GROUPS[8:])
            for k, m in enumerate(M)
            for view_idx, v in enumerate("DW")
        ),
    )


def inputs():
    raw = np.zeros((2, 56, 7, 4, 2))
    n = np.zeros((2, 56))
    with (here.parent / "models/data/scores.csv").open() as f:
        for y, b, m, k, v, c, *_, e, p in list(csv.reader(f))[1:]:
            if k != "service" or v not in "ODWB":
                continue
            i = int(y) > 2000
            j = (int(y) - (2022 if i else 1993)) * 14 + int(b)
            n[int(i), j] = int(c)
            raw[int(i), j, M.index(m), "ODWB".index(v)] = [float(e), float(p)]
    diff = raw[:, :, :, 1:3] - raw[:, :, :, 3:4]
    data = here / "data"
    with (data / "blocks.csv").open() as f:
        vals = np.array([r[3:] for r in list(csv.reader(f))[1:]], float).reshape(
            2, 56, 8, 29
        )
    counts = vals[..., 0]
    gaps = vals[..., 1:].reshape(2, 56, 8, 7, 2, 2)
    with (data / "groups.csv").open() as f:
        groups = {(r[0], r[1]): list(map(int, r[2:])) for r in list(csv.reader(f))[1:]}
    for j in [0, 4]:
        np.testing.assert_allclose(gaps[:, :, j : j + 4].sum(2), diff, atol=2e-10)
        np.testing.assert_array_equal(counts[:, :, j : j + 4].sum(2), n)
    pieces = np.zeros((2, 3, 7, 2, 2))
    with (data / "composition.csv").open() as f:
        for p, g, m, v, e, r in list(csv.reader(f))[1:]:
            pieces[P.index(p), GROUPS.index(g) - 8, M.index(m), "DW".index(v)] = [e, r]
    np.testing.assert_allclose(pieces.sum(1), diff.sum(1), atol=2e-10)
    return n, diff, raw[:, :, :, 0:1], counts, gaps, groups, pieces


def draws(span):
    rng = np.random.default_rng(19932025 + span)
    k = 392 // span
    ids = rng.integers(k, size=(10000, 4, k))
    mult = (ids[..., None] == np.arange(k)).sum(2)
    boot = np.repeat(mult, span // 28, 2).reshape(10000, 56)
    return np.vstack([np.ones(56), np.repeat(1 - np.eye(4), 14, 1), boot])


def families(w, n, diff, old, cnt, gaps):
    # Same block draws per endpoint, independent pairing across disjoint eras.
    perm = np.r_[np.arange(5), 5 + np.random.default_rng(731).permutation(10000)]

    def sumw(x):
        return np.stack(
            [
                (w @ u.reshape(56, -1)).reshape((len(w), *u.shape[1:]))[ix]
                for u, ix in zip(x, (slice(None), perm))
            ],
            axis=1,
        )

    value = sumw(diff)
    den = sumw(n)[:, :, None, None, None]
    gain = 1000 * value / den
    relative = 100 * value / sumw(old)
    nc = sumw(cnt)
    strat = 1000 * sumw(gaps) / np.maximum(nc[..., None, None, None], 1)
    return dict(absolute=gain, relative=relative, stratum=strat), nc


def band(x, ok):
    a = x[..., 1] - x[..., 0]
    se = a[5:].std(axis=0, ddof=1)
    assert (se[ok] > 0).all()
    critical = np.quantile(np.max(abs((a[5:, ok] - a[0, ok]) / se[ok]), axis=1), 0.95)
    half = se * critical
    return a[0] - half, a[0] + half


def main(out):
    n, diff, old, cnt, gaps, groups, pieces = inputs()
    v, u = families(draws(28), n, diff, old, cnt, gaps)
    t, w = families(draws(56), n, diff, old, cnt, gaps)
    rows = []
    for kind, x in v.items():
        ok = np.ones(x.shape[1:-1], bool)
        if kind == "stratum":
            ok &= ((cnt > 0).sum(1) >= 20)[..., None, None]
            ok &= ((u.min(0) > 0) & (w.min(0) > 0))[..., None, None]
        intervals = band(x, ok) + band(t[kind], ok)
        for idx in np.ndindex(ok.shape):
            i, j, k = idx[0], idx[-2], idx[-1]
            g = GROUPS[idx[1]] if kind == "stratum" else "all"
            a = x[(slice(0, 5), *idx)]
            point = a[:, 1] - a[:, 0]
            lim = [s[idx] for s in intervals] if ok[idx] else [None] * 4
            count, entry, pres = (
                groups[P[i], g]
                if g != "all"
                else np.sum([groups[P[i], gg] for gg in GROUPS[8:]], axis=0)
            )
            occupied = (cnt[i, :, idx[1]] > 0).sum() if g != "all" else 56
            rows.append(
                [
                    kind,
                    P[i],
                    g,
                    M[j],
                    "DW"[k],
                    count,
                    entry,
                    pres,
                    occupied,
                    *a[0],
                    point[0],
                    *lim,
                    point[1:].min(),
                    point[1:].max(),
                ]
            )

    def fmt(rows):
        return (
            [
                ""
                if r is None
                else f"{r:.8f}"
                if isinstance(r, (float, np.floating))
                else r
                for r in row
            ]
            for row in rows
        )

    save(
        out / "contrast.csv",
        "family period group service single n entries presence blocks entry_gain presence_gain difference lo28 hi28 lo56 hi56 delete_min delete_max",
        fmt(rows),
    )
    a = v["absolute"][0].min(2)
    save(
        out / "better.csv",
        "period service entry_gain presence_gain difference",
        fmt(
            [p, m, *a[i, j], a[i, j, 1] - a[i, j, 0]]
            for i, p in enumerate(P)
            for j, m in enumerate(M)
        ),
    )
    c = 1000 * (pieces[..., 1] - pieces[..., 0]) / n.sum(1)[:, None, None, None]
    save(
        out / "parts.csv",
        "period service single none presence_without_entry entry total",
        fmt(
            [p, m, v, *c[i, :, j, k], c[i, :, j, k].sum()]
            for i, p in enumerate(P)
            for j, m in enumerate(M)
            for k, v in enumerate("DW")
        ),
    )
    print(len(rows), "paired differences")


if __name__ == "__main__":
    if sys.argv[1] == "reduce":
        reduce(Path(sys.argv[2]), here / "data")
    else:
        main(Path(sys.argv[1]))
