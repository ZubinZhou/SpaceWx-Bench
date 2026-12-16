"""Exhaustive small cases, algebraic counterexamples and cutoff perturbations."""

from collections import Counter
from fractions import Fraction as F
from itertools import combinations
import numpy as np
from protocol import (
    HERE,
    CLOCKS,
    DAY,
    FIRST,
    require,
    csv_out,
    us_source,
    years,
    quarters,
)
from issued import verify_us, cut, prior, frame, gb_records
from optimize import Table, thresholds, gap
from weights import ledger, score, normalize
from examples.attach import adapt, generate
from regions import compile_cell, dot


def deny(f):
    try:
        f()
    except (ValueError, OverflowError, KeyError):
        return
    raise ValueError("expected rejection")


def identical():
    """Same per-ID pooled gains, sorted marginal gains and all budget minima."""
    one, two = [
        ledger((HERE / "examples" / (k + ".csv")).read_bytes(), "T")
        for k in ("one", "two")
    ]
    for a, b in ((one, two), (two, one)):
        require(
            a.g.sum(1).tolist() == b.g.sum(1).tolist()
            and np.array_equal(np.sort(a.g, 0), np.sort(b.g, 0)),
            "named sums and lead histograms",
        )
        require(all(a.solve(q) == b.solve(q) for q in a.objectives()), "all budgets")
    example = []
    for t, den, sign in ((one, 2, 1), (two, 1, -1)):
        x = score(t, 1)
        y = score(t, 1, (3, 1))
        require(
            x["redistribution"] == str(F(den, 3))
            and y["center_worst"]["exact"] == str(F(sign, 12)),
            "different decisions",
        )
        example.append(
            dict(
                curves=[t.solve(q)[0] for q in t.objectives()], half=x, three_quarters=y
            )
        )
    # Integer-scaled construction for the limiting argument in THEORY.md.
    for d in (2, 3, 5, 10, 20, 100, 1000, 10**6):
        m = d * d
        c = F(1 - d, 2)
        v = [[-m, m + c], [m - d, m + d + c], [m, d - m + c]]
        u = [[m - d, d - m + c], [m, m + c], [-m, m + d + c]]
        pair = []
        for g, r in [(v, (m + c) / (m + c + d)), (u, F(1, 1 + 2 * d))]:
            t = Table(
                ("a", "b", "c"),
                (1, 2),
                (3, 3),
                2,
                np.array([[int(2 * z) for z in row] for row in g], np.int64),
            )
            require(
                F(score(t, 1)["redistribution"]) == r, "arbitrarily large discrepancy"
            )
            pair.append(t)
        left, right = pair
        require(
            all(left.solve(q) == right.solve(q) for q in left.objectives())
            and np.array_equal(left.g.sum(1), right.g.sum(1)),
            "family of summaries",
        )
    return example


def tiny(stats):
    rng = np.random.default_rng(620261216)
    for kind in ("T", "memory", "runs", "capped"):
        for trial in range(28):
            n = trial % 7 + 2
            ids = tuple(str(i) for i in range(n))
            g = rng.integers(-6, 10, (n, 3), dtype=np.int64)
            if trial % 7 == 2:
                g[:] = rng.integers(0, 3, (n, 3))
            size = (n, 8 if kind == "memory" else 3 if kind == "capped" else 5, 3)
            states = rng.integers(-6, 10, size, dtype=np.int64)
            states[:, 0] = g
            count = tuple(n + j for j in range(3)) if trial % 2 else (n, n, n)
            t = Table(
                ids,
                (1, 2, 3),
                count,
                2,
                g,
                "runs" if kind == "capped" else kind,
                states if kind != "T" else None,
                2 if kind == "capped" else 0,
            )
            options = []
            for k in range(n + 1):
                for x in combinations(range(n), k):
                    if t.cap and any(set(range(i - 2, i + 1)) <= set(x) for i in x):
                        continue
                    result = np.zeros(3, np.int64)
                    for i in range(n):
                        if kind == "T":
                            if i not in x:
                                result += g[i]
                        elif kind == "memory":
                            if i not in x:
                                flags = sum(1 << j for j in range(3) if i - j - 1 in x)
                                result += states[i, flags]
                        else:
                            r = 0
                            while i - r in x:
                                r += 1
                            result += states[i, min(r, size[1] - 1)]
                    require(t.replay(x) == tuple(result), "direct error")
                    options.append(tuple(result.tolist()))
                    stats["explicit masks"] += 1
                worst = [min(sum(v) for v in options)] + [
                    min(col) for col in zip(*options, strict=True)
                ]
                for q, target in zip(t.objectives(), worst, strict=True):
                    curve, _ = t.solve(q, k, True)
                    require(curve[-1] == target, "enumerated value")
                    stats["exhaustive objectives"] += 1
                m, a, u = gap(worst, count)
                if m > 0 >= u:
                    for j in range(3):
                        if worst[j + 1] > 0:
                            continue
                        p = thresholds(t, k, j, worst[j + 1])[0]
                        ref = min(
                            F(sum(r) * count[j], sum(r) * count[j] - r[j] * sum(count))
                            for r in options
                            if r[j] <= 0
                        )
                        require(p == ref and p >= m / (m - u), "enumerated fraction")
                        stats["exhaustive radii"] += 1
                if k == n // 2:
                    for w, floor in (
                        ((1, 2, 3), F(0)),
                        ((4, 1, 2), F(1, 8)),
                        ((0, 2, 1), F(1, 3)),
                    ):
                        center = normalize(w)
                        out = score(t, k, w, floor)
                        v = [
                            [F(a, 2 * b) for a, b in zip(x, count, strict=True)]
                            for x in options
                        ]
                        means = [
                            sum(a * b for a, b in zip(z, center, strict=True))
                            for z in v
                        ]
                        require(
                            F(out["center_worst"]["exact"]) == min(means),
                            "custom weights",
                        )
                        if min(means) <= floor:
                            require(out["status"] == "fails", "inclusive fail")
                        elif min(map(min, v)) > floor:
                            require(out["status"] == "all", "simplex")
                        else:
                            r = min(
                                (q - floor) / (q - y)
                                for q, z in zip(means, v, strict=True)
                                for y in z
                                if y <= floor
                            )
                            require(r == F(out["redistribution"]), "custom radius")
                        stats["arbitrary weight queries"] += 1
                    if not t.cap and len(set(t.counts)) == 1:
                        region = compile_cell(t, k)
                        for i in range(7):
                            for j in range(7 - i):
                                q = (i, j, 6 - i - j)
                                ok = all(dot(q, g) > 0 for g in options)
                                certificate = all(
                                    dot(q, v["totals"]) > 0 for v in region["cuts"]
                                )
                                require(ok == certificate, "region vs enumeration")
                                stats["exhaustive region queries"] += 1


def adapters(stats):
    submitted = list(generate())
    rows, extra = adapt(submitted)
    t = ledger(csv_out(rows), "P", 2, extra)
    require(
        t.n == 1001 and extra == [21] * 3 and t.counts == (1004,) * 3,
        "calendar adapter",
    )
    out = score(t, 100)
    require(
        out["redistribution"] == "31/103"
        and out["individual"]["21"]["boundary"]["final_share"] == "55/103",
        "independent N24",
    )
    for data in (
        submitted[:-1],
        submitted + [submitted[0]],
        [dict(submitted[0], asof="2025-01-01T23:00:00Z"), *submitted[1:]],
    ):
        deny(lambda: adapt(data))
        stats["rejected forecast edits"] += 1
    for data in (
        rows[1:],
        rows + [rows[0]],
        [dict(rows[0], verified=0, gains="1"), *rows[1:]],
        [dict(rows[0], history=rows[-1]["release"], gains="1|2"), *rows[1:]],
    ):
        deny(lambda: ledger(csv_out(data), "P", 2, extra))
        stats["rejected ledger edits"] += 1
    for q in ((-1, 0, 2), (1, 2), (0, 0, 0)):
        deny(lambda: score(t, 0, q))
        stats["rejected weight edits"] += 1
    deny(lambda: score(t, t.n + 1))
    # Saturating run and cap interfaces.
    sample = b"release,lead,verified,gains,history\n2001-01-01,1,1,3|0|-2,\n2001-01-02,1,1,1|0|-3,\n"
    require(
        score(ledger(sample, "runs"), 2)["center_worst"]["exact"] == "-3/2", "suffix"
    )
    require(
        score(ledger(sample, "runs", cap=1), 2)["center_worst"]["exact"] == "1/2",
        "run constraint",
    )
    require(
        not score(ledger(sample, "runs", cap=1), 2, floor=F(1, 2))["strict"],
        "strict equality",
    )
    stats["external calendar points"] = len(submitted)
    stats["external exposure rows"] = len(rows)


def clock_checks(stats):
    docs, y = verify_us(us_source())
    for c in CLOCKS:
        for yr in years(c):
            when = cut(yr)
            for src in ("DSD", "RSGA"):
                seen, earlier = prior(docs[c], y, c, src, yr)
                altered = {
                    k: (-v, s) if s >= when or k[2] >= when[:10] else (v, s)
                    for k, (v, s) in y.items()
                }
                require(
                    (seen, earlier) == prior(docs[c], altered, c, src, yr),
                    "future label leak",
                )
                if seen:
                    key = next(iter(seen))
                    t = seen[key][21]["target"]
                    altered[c, src, t] = (earlier[t][0], when)
                    require(
                        key not in prior(docs[c], altered, c, src, yr)[0],
                        "strict cutoff",
                    )
                    stats["exact US cutoff tests"] += 1
                stats["US feedback shifts"] += 1
    offers, peaks = gb_records()
    for q, b, _ in quarters():
        when = str(b) + "T00:00:00Z"
        stop = b - 20 * DAY
        alt = {d: (-v, s) if s > when else (v, s) for d, (v, s) in peaks.items()}
        a = frame(offers, peaks, FIRST, stop, when)
        z = frame(offers, alt, FIRST, stop, when)
        require(
            a.fingerprint == z.fingerprint
            and np.array_equal(a.raw, z.raw)
            and np.array_equal(a.mix, z.mix),
            "future peak affected training",
        )
        deny(lambda: frame(offers, peaks, FIRST, stop + DAY, when))
        stats["GB feedback shifts"] += 1
        stats["rejected embargo violations"] += 1


def run():
    stats = Counter()
    examples = identical()
    tiny(stats)
    adapters(stats)
    clock_checks(stats)
    return dict(tests=dict(stats), counterexample=examples)
