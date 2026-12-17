"""Fixed-size public comparison of direct lookup, Brier screening and cheap proxies."""

from time import perf_counter
from statistics import median
from math import ceil, prod
import argparse
from pathlib import Path
from comparison import np, need, write, Study, fit, problem, compiled, panel, outcomes, BANK
from common import read, HERE


def calendar_lists(cal, k):
    # Pairs of runs separated by a survivor OR a break in nominal UTC slots.
    result = []
    cuts = np.zeros(cal.n, dtype=int)
    cuts[cal.cuts] = 1
    prefix = cuts.cumsum()

    def starts(size):
        ids = np.arange(cal.n - size + 1)
        return ids[prefix[ids + size - 1] == prefix[ids]]

    result.append(starts(k)[:, None] + np.arange(k))
    for i in range(1, k):
        a, b = starts(i), starts(k - i)
        x, y = np.nonzero(b[None, :] >= a[:, None] + i + 1 - cuts[b])
        result.append(np.column_stack([a[x, None] + np.arange(i), b[y, None] + np.arange(k - i)]))
    return np.concatenate(result)


def change(obj, ids):
    # Problem.value(ids) = gain - change. Sum only coefficients contained in ids.
    if not obj.terms:
        return np.zeros(len(ids), dtype=np.int64)
    w = obj.width
    lookup = np.zeros((obj.n, 1 << w), dtype=np.int64)
    for t, c in obj.terms.items():
        mask = sum(1 << (t[-1] - j - 1) for j in t[:-1])
        lookup[t[-1], mask] += c
    for i in range(w):
        z = lookup.reshape(obj.n, -1, 2, 1 << i)
        z[:, :, 1] += z[:, :, 0]
    v = np.zeros(len(ids), dtype=np.int64)
    for i in range(ids.shape[1]):
        code = np.zeros(len(ids), dtype=np.int64)
        for j in range(i):
            gap = ids[:, i] - ids[:, j]
            code += np.where(gap <= w, 1 << (gap - 1).clip(0, w), 0)
        v += lookup[ids[:, i], code]
    return v


def build(year, size):
    d = outcomes(panel(BANK, "fixed-year" + year))
    q = fit(outcomes(panel(BANK, "fixed-valid24")), 5, False)
    st = Study(d, q)
    ledger = compiled(d, q, combined=True)
    ids = calendar_lists(st.calendar, size)
    return st, ledger, ids


def run(dest, repeat):
    rows = []
    times = []
    for year, size in [("25", 2), ("26", 4)]:
        before = perf_counter()
        st, c, ids = build(year, size)
        setup = perf_counter() - before
        budget = ceil(len(ids) / 100)
        for j, name in enumerate(st.d.models[:5]):
            hits = st.obj[name]["hits"]
            brier = problem(st.d, c, "brier", j, None)
            for method in ["direct", "brier", "singles"]:
                cost = []
                for _ in range(repeat):
                    start = perf_counter()
                    if method == "direct":
                        selected = ids
                    else:
                        key = (
                            -change(brier, ids)
                            if method == "brier"
                            else np.array(hits.singles(), dtype=int)[ids].sum(axis=1)
                        )
                        selected = ids[np.argsort(-key, kind="stable")[:budget]]
                    reduction = change(hits, selected)
                    best = int(reduction.max())
                    witness = selected[reduction.argmax()].tolist()
                    cost.append(1000 * (perf_counter() - start))
                if method == "direct":
                    exact = best
                    ties = int((reduction == best).sum())
                    prob = (
                        1 - prod(1 - ties / (len(ids) - i) for i in range(budget))
                        if ties + budget <= len(ids)
                        else 1.0
                    )
                need(
                    best <= exact
                    and st.intact[name]["hits"] - st.read(witness)[name]["hits"] == best,
                    "short replay",
                )
                rows.append(
                    dict(
                        panel=st.d.name,
                        model=name,
                        length=size,
                        lists=len(ids),
                        method=method,
                        evaluated=len(selected),
                        first=int(reduction[0]),
                        best=best,
                        exact=exact,
                        optima=ties,
                        random_top_pct=round(prob, 9),
                        ids=" ".join(map(str, witness)),
                    )
                )
                times.append(
                    dict(
                        panel=st.d.name,
                        model=name,
                        method=method,
                        repeat=repeat,
                        shared_setup_ms=round(1000 * setup, 2),
                        query_ms=round(median(cost), 2),
                    )
                )
    write(dest / "screen.csv", rows)
    write(dest / "time.csv", times)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out", required=True, type=Path)
    p.add_argument("--repeat", type=int, default=5)
    a = p.parse_args()
    a.out.mkdir(parents=True, exist_ok=False)
    run(a.out, a.repeat)
