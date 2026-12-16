"""What if a solar release also disappears from later input histories?"""

from collections import defaultdict
from dataclasses import dataclass
import numpy as np
from records import PANELS, RATES, ISO, DAY, check, parse, source_data, write, rounded
from fields import threshold
from outages import additive


@dataclass(frozen=True)
class Input:
    issue: str
    prior: str
    x: int
    f: int
    old: int | None
    midpoint: int
    now: int
    truth: int | None

    def advantage(self, missing):
        if self.truth is None or self.issue in missing:
            return 0
        estimate = self.midpoint if self.prior in missing else self.now
        return abs(self.x - self.truth) - abs(estimate - self.truth)


def ledger(panel, raw, truth):
    uses = []
    dates = {}
    for r in parse(raw):
        if r["active"] == "0":
            check(r["direction"] == r["x"], "common rule")
            continue
        d = ISO(r["day"])
        key = r["forecast"]
        old = r["history"]
        check(
            r["observation"] == key != "" and dates.setdefault(key, d) == d,
            "issue identity",
        )
        n = int(r["step"])
        if old:
            prev = d - DAY * n
            check(dates.setdefault(old, prev) == prev, "prior issue")
        oldval = 2 * int(r["prior"]) if r["prior"] else None
        check(bool(old) == (oldval is not None), "earlier reading")
        x, f = int(r["x"]), int(r["raw"])
        sign = (x - oldval) * (f - x) if old else 0
        value = f if sign > 0 else x if sign < 0 else (x + f) // 2
        check(value == int(r["direction"]) and x + f == int(r["mid"]) * 2, "direction")
        uses.append(
            Input(key, old, x, f, oldval, int(r["mid"]), value, truth.get(r["target"]))
        )
    check(len(dates) == len(set(dates.values())), "one issue per date")
    return uses, dates


def segments(uses, dates):
    groups = defaultdict(list)
    for r in uses:
        if r.truth is not None:
            groups[r.issue].append(r)
    ids = sorted((k for k, v in groups.items() if len(v) == 3), key=dates.get)
    yield "triples", ids, [v for k in ids for v in groups[k]]
    yield (
        "calendar",
        sorted(dates, key=dates.get),
        [v for v in uses if v.truth is not None],
    )


def coefficients(ids, uses):
    lookup = {key: i for i, key in enumerate(ids)}
    point = np.zeros(len(ids), dtype=np.int64)
    future = np.zeros_like(point)
    pair = np.zeros((len(ids), 3), dtype=np.int64)
    for r in uses:
        end = lookup[r.issue]
        g = r.advantage(())
        point[end] += g
        if r.prior in lookup:
            start = lookup[r.prior]
            change = g - r.advantage((r.prior,))
            future[start] += change
            check(1 <= end - start <= 3, "lag bound")
            pair[end, end - start - 1] -= change
    return point, point + future, pair


def quadratic(singles, pairs, trace=True):
    """At most k. A mask encodes the three latest suppressions, low bit newest."""
    n = len(singles)
    check(
        pairs.shape == (n, 3) and not any(pairs[i, i:].any() for i in range(min(n, 3))),
        "distances",
    )
    bad = -(1 << 55)
    old = np.full((8, n + 1), bad, dtype=np.int64)
    old[0] = 0
    new = np.empty_like(old)
    if trace:
        path = np.empty((n, n + 1), dtype=np.uint8)
        selected = np.zeros((8, n + 1), bool)
    states = np.array([[j & 1, (j >> 1) & 1, j >> 2] for j in range(8)], dtype=np.int64)
    increments = pairs @ states.T + singles[:, None]
    for i, v in enumerate(increments):
        a, b = old[:4], old[4:]
        np.maximum(a, b, out=new[::2])
        low = a[:, :-1] + v[:4, None]
        high = b[:, :-1] + v[4:, None]
        new[1::2, 0] = bad
        np.maximum(low, high, out=new[1::2, 1:])
        if trace:
            selected[::2] = a < b
            selected[1::2, 1:] = low < high
            path[i] = np.packbits(selected, axis=0, bitorder="little")[0]
        old, new = new, old
    best = old.max(0).tolist()

    def hit(k):
        check(trace and 0 <= k <= n, "trace range")
        state = int(old[:, k].argmax())
        lost = []
        for j in range(n - 1, -1, -1):
            msb = (int(path[j, k]) >> state) & 1
            if state & 1:
                lost.append(j)
                k -= 1
            state = (state >> 1) | (msb << 2)
        check(k >= 0 and state == 0, "trace")
        return tuple(reversed(lost))

    return best, hit


def replay(uses, removed):
    total = 0
    for u in uses:
        if u.issue in removed:
            continue
        trend = 0 if not u.prior or u.prior in removed else u.x - u.old
        delta = u.f - u.x
        yhat = (
            u.f if trend * delta > 0 else u.x if trend * delta < 0 else (u.f + u.x) // 2
        )
        total += abs(u.x - u.truth) - abs(yhat - u.truth)
    return total


def run(main, out):
    data = source_data(["target.csv", *(p + "-base.csv" for p in PANELS)])
    y = {z["day"]: int(z["flux"]) * 2 for z in parse(data["target.csv"]) if z["flux"]}
    ref = defaultdict(list)
    for row in parse((main / "field_curves.csv").read_bytes()):
        ref[row["panel"]].append(int(row["release"]))
    results = defaultdict(list)
    for panel in PANELS:
        uses, dates = ledger(panel, data[panel + "-base.csv"], y)
        raw = list(parse(data[panel + "-base.csv"]))
        score_count = sum(r["target"] in y for r in raw)
        for scope, ids, scored in segments(uses, dates):
            count = len(scored) if scope == "triples" else score_count
            point, sing, pairs = coefficients(ids, scored)
            n = len(ids)
            g = int(point.sum())
            cov = dict(panel=panel, scope=scope)
            prior = additive(point)
            if scope == "triples":
                check([g - v for v in prior] == ref[panel], "earlier envelope")
            first = additive(sing)
            full, hit = quadratic(sing, pairs)
            check(
                g == int(sing.sum() + pairs.sum()) == replay(scored, set()),
                "all removed or none",
            )
            for i, key in enumerate(ids):
                results["solar_terms"].append(
                    dict(
                        **cov,
                        batch=dates[key],
                        id=key,
                        transient2=point[i],
                        single2=sing[i],
                        lag1=pairs[i, 0],
                        lag2=pairs[i, 1],
                        lag3=pairs[i, 2],
                    )
                )
            k0, k1, k2 = [threshold(g, v) for v in (prior, first, full)]
            results["solar"].append(
                dict(
                    **cov,
                    batches=n,
                    active_scored=len(scored),
                    scored=count,
                    initial2=g,
                    nominal=rounded(g, count * 2),
                    transient=k0,
                    singles=k1,
                    persistent=k2,
                    altered_singles=int(np.count_nonzero(point - sing)),
                    pair_terms=int(np.count_nonzero(pairs)),
                    decision_TP=sum((v < g) != (w < g) for v, w in zip(prior, full)),
                    decision_firstP=sum(
                        (v < g) != (w < g) for v, w in zip(first, full)
                    ),
                    coarse_TP=sum(
                        (prior[p * n // 100] < g) != (full[p * n // 100] < g)
                        for p in RATES
                    ),
                    coarse_firstP=sum(
                        (first[p * n // 100] < g) != (full[p * n // 100] < g)
                        for p in RATES
                    ),
                )
            )
            for k in range(n + 1):
                results["solar_curves"].append(
                    dict(
                        **cov,
                        k=k,
                        T2=g - prior[k],
                        singles2=g - first[k],
                        P2=g - full[k],
                    )
                )
            for p in RATES:
                k = n * p // 100
                expected = (
                    g * 10000 - int(sing.sum()) * 100 * p - int(pairs.sum()) * p * p
                )
                results["solar_grid"].append(
                    dict(
                        **cov,
                        percent=p,
                        k=k,
                        transient=rounded(g - prior[k], 2 * count),
                        singles=rounded(g - first[k], 2 * count),
                        persistent=rounded(g - full[k], 2 * count),
                        iid_T=rounded(g * (100 - p), 200 * count),
                        iid_P=rounded(expected, 20000 * count),
                    )
                )
            budgets = {n * p // 100 for p in RATES}
            budgets.update(
                k for k in [k0, k1, k2, k2 - 1 if k2 else None] if k is not None
            )
            for k in sorted(budgets):
                removed = [ids[j] for j in hit(k)]
                score = replay(scored, set(removed))
                check(len(removed) <= k and score == g - full[k], "solar witness")
                results["solar_sets"].append(
                    dict(
                        **cov,
                        k=k,
                        lost=len(removed),
                        remaining2=score,
                        dates="/".join(str(dates[z]) for z in removed),
                    )
                )
    for label, rows in results.items():
        write(out / (label + ".csv"), rows)
