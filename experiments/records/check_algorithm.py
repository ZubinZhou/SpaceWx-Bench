"""Independent last-run decomposition, and small exact tests against raw actions."""

import numpy as np
from itertools import combinations
from fractions import Fraction
from math import comb


def expect(ok, context):
    if not ok:
        raise ValueError(str(context))


def reference(coefficients):
    """Split a binary string into its free prefix, a survivor, and one last run.

    For each length j<H price that run in isolation. A longer ending
    run has either just reached H or was at least H long one step ago.
    This stores no run-length-specific optimization states below H.
    """
    c = np.asarray(coefficients, dtype=np.int64)
    n, lim = c.shape
    w = max(1, int((np.where(np.any(c != 0, axis=0))[0] + 1).max(initial=0)))
    expect(w <= lim and n >= 1, "dimensions")
    cost = np.cumsum(c[:, :w], axis=1)
    # extra[t,j] is the direct cost of the last j releases ending at t, j<=w.
    extra = np.zeros((n + 1, w + 1), dtype=np.int64)
    for j in range(1, w + 1):
        extra[1:, j] = extra[:-1, j - 1] + cost[:, j - 1]
    result = np.zeros((n + 1, n + 1), dtype=np.int64)
    long = np.full(n + 1, -(1 << 59), dtype=np.int64)
    for t in range(1, n + 1):
        row = result[t]
        row[:] = result[t - 1]
        for j in range(1, min(t, w - 1) + 1):
            np.maximum(
                row[j:], result[max(0, t - j - 1), :-j] + extra[t, j], out=row[j:]
            )
        if t >= w:
            long[w:] = np.maximum(
                result[max(0, t - w - 1), :-w] + extra[t, w],
                long[w - 1 : -1] + cost[t - 1, w - 1],
            )
            np.maximum(row[w:], long[w:], out=row[w:])
    return result[-1].tolist()


def brute(items, budget):
    return [max(x for s, x in items.items() if len(s) <= k) for k in range(budget + 1)]


def powers(keys):
    for size in range(len(keys) + 1):
        yield from (frozenset(x) for x in combinations(keys, size))


def examples():
    from outages import (
        compile_choices,
        query,
        interval_rows,
        solve,
        one_run,
        iid_interval,
        direct_damage,
        additive,
        worst_association,
        iid_change,
    )

    rng = np.random.default_rng(938575)
    count = sets = 0
    for n in range(1, 10):
        for h in sorted({1, 2, 4, n, n + 1}):
            for trial in range(3):
                regs = []
                ids = tuple(range(n))
                for i in ids:
                    for sign in (-1, 1):
                        choices = [
                            (j, int(rng.integers(-9, 20)))
                            for j in range(i, max(-1, i - h), -1)
                        ]
                        if trial == 1:
                            choices.extend([(i, 999)])
                        regs.append((choices, int(rng.integers(-9, 20)), sign))
                if not trial:
                    regs = [(lst, stop, 0) for lst, stop, w in regs]
                raw = {
                    s: sum(
                        w * next((v for j, v in opts if j not in s), end)
                        for opts, end, w in regs
                    )
                    for s in powers(ids)
                }
                expected = {s: v - raw[frozenset()] for s, v in raw.items()}
                comp = compile_choices(regs)
                rows = interval_rows(ids, comp[1])
                for s, v in raw.items():
                    expect(
                        query(comp, s) == v and direct_damage(rows, s) == expected[s],
                        ("identity", n, h, s),
                    )
                best = brute(expected, n)
                env = solve(rows, trace=True)
                expect(reference(rows) == best == list(env.damage), ("maximum", n, h))
                expect(
                    list(solve(rows, n // 2).damage) == best[: n // 2 + 1],
                    ("limited", n, h),
                )
                for k, v in enumerate(best):
                    hit = env.witness(k)
                    expect(
                        len(hit) <= k and expected[frozenset(hit)] == v,
                        ("witness", n, h, k),
                    )
                single = brute(
                    {
                        s: v
                        for s, v in expected.items()
                        if not s or max(s) - min(s) + 1 == len(s)
                    },
                    n,
                )
                expect(one_run(rows) == single, ("run", n, h))
                p = Fraction(7, 100)
                value = sum(
                    v * p ** len(s) * (1 - p) ** (n - len(s))
                    for s, v in expected.items()
                )
                expect(
                    Fraction(*iid_interval(rows, 7)) == value == iid_change(comp[1], p),
                    "iid",
                )
                count += 1
                sets += len(raw)
                if h == 1:
                    expect(additive(row[0] for row in rows) == best, "additive")
    # In the presence of gaps, the dictionary still works, the run solver must refuse.
    choices = [([("C", 0), ("A", 3), ("C", 10), ("D", 1)], 10, 1)]
    base, terms = compile_choices(choices)
    expect(query((base, terms), ["C", "A"]) == 1, "gap")
    try:
        interval_rows("ABCD", terms)
    except ValueError:
        pass
    else:
        raise ValueError("gap should fail")
    # A pair is necessary, even if all named singleton queries are known.
    va = compile_choices([([("a", 0), ("b", 1), ("c", 2)], 12, 1)])
    vb = compile_choices([([("a", 0), ("b", 1), ("c", 9)], 12, 1)])
    expect(
        all(query(va, s) == query(vb, s) for s in powers("abc") if len(s) < 2), "single"
    )
    expect(query(va, "ab") != query(vb, "ab"), "joint")
    from itertools import permutations

    matrix = [[0, 3, 2], [3, -1, 4], [2, 0, -1]]
    ans = worst_association(matrix, [0] * 3)
    pos, one, two = zip(*matrix)
    possibilities = [
        additive(a + b + c for a, b, c in zip(pos, x, y))
        for x in permutations(one)
        for y in permutations(two)
    ]
    expect(
        ans in possibilities and ans == list(map(max, zip(*possibilities))),
        "permutation",
    )
    return dict(
        optimized_cases=count,
        all_subsets=sets,
        arrangements=len(possibilities),
        labelled_pair=[query(va, "ab"), query(vb, "ab")],
        subsets_3=sum(comb(3, k) for k in range(4)),
    )


if __name__ == "__main__":
    print(examples())
