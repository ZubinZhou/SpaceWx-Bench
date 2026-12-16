"""Complete grids, named witnesses, breakpoints and the short-lead diagnostic."""

from bisect import bisect_left
from itertools import accumulate
from fractions import Fraction as F
import hashlib
from protocol import RATES, number, require, dump
from optimize import gap, thresholds


def fmt(xs):
    return "/".join(map(str, xs))


def tag(domain, panel, scope, pick, ref, model):
    return dict(
        domain=domain,
        panel=panel,
        scope=scope,
        rule=pick,
        reference=ref,
        contract=model,
    )


def solve_all(t):
    return tuple(t.solve(q)[0] for q in t.objectives())


def first(row):
    return next((i for i, x in enumerate(row) if x <= 0), None)


def index_of(row, budget):
    # row: signed total that remains. budget: absolute damage allowance.
    return next((i for i, x in enumerate(row) if row[0] - x >= budget), None)


def curves(t, meta, rows):
    if not rows:
        rows = solve_all(t)
    counts = (t.uses, *t.counts)
    overall = rows[0][0]
    ok = min(t.initial) > 0
    for j, (lead, row, n) in enumerate(
        zip(("pool", *t.leads), rows, counts, strict=True)
    ):
        cross = first(row)
        equal = index_of(row, F(n * overall, t.uses)) if ok else None
        yield dict(
            **meta,
            lead=lead,
            reports=t.n,
            uses=n,
            scale=t.scale,
            total=row[0],
            initial=number(row[0], t.scale * n),
            first=cross,
            at_first=row[cross] if cross is not None else None,
            before=row[cross - 1] if cross else None,
            initial_all=int(ok),
            equal_budget=equal,
            curve_sha256=hashlib.sha256(dump(row)).hexdigest(),
        )


def details(t, values, k, meta):
    m, a, u = gap(values, t.counts)
    mixed = m > 0 >= u
    status = "mixed" if mixed else "all" if u > 0 else "fails"
    floor = m / (m - u) if mixed else None
    data = []
    for j, (h, n) in enumerate(zip(t.leads, t.counts, strict=True)):
        mj = F(values[j + 1], n)
        if not mixed or mj > 0:
            continue
        f, removed, nom, it = thresholds(t, k, j, values[j + 1])
        average = F(sum(nom), t.uses)
        single = F(nom[j], n)
        bound = m / (m - mj)
        share = F(n, t.uses) + (1 - F(n, t.uses)) * f
        require(
            average * (1 - f) + f * single == 0 and floor <= bound <= f <= share <= 1,
            "preference threshold",
        )
        data.append(
            (
                f,
                dict(
                    **meta,
                    lead=h,
                    exact=str(f),
                    fraction=number(f),
                    final_exact=str(share),
                    final_weight=number(share),
                    lower_exact=str(bound),
                    lower=number(bound),
                    calls=it,
                    lost=len(removed),
                    witness_total=sum(nom),
                    witness_leads=fmt(nom),
                    witness_mean=number(average, t.scale),
                    witness_at_lead=number(single, t.scale),
                    dates="|".join(t.ids[i] for i in removed),
                ),
            )
        )
    fstar = min((f for f, r in data), default=None)
    ids = [r["lead"] for f, r in data if f == fstar]
    require(bool(ids) == mixed, "mixed lead")
    summary = dict(
        **meta,
        reports=t.n,
        uses=t.uses,
        scale=t.scale,
        leads=fmt(t.leads),
        counts=fmt(t.counts),
        total=values[0],
        individual=fmt(values[1:]),
        status=status,
        pooled=number(m, t.scale),
        separate=number(a, t.scale),
        least=number(u, t.scale),
        coupling=number(m - a, t.scale),
        dispersion=number(a - u, t.scale),
        floor=str(floor) if mixed else "",
        bound=number(floor) if mixed else "",
        exact=str(fstar) if mixed else "",
        fraction=number(fstar) if mixed else "",
        critical=fmt(ids),
    )
    return summary, [dict(**r, critical=int(f == fstar)) for f, r in data]


def assess(t, meta, store, rows=None):
    if rows is None:
        rows = solve_all(t)
    store["crossings"].extend(curves(t, meta, rows))
    for p in RATES:
        k = t.n * p // 100
        values = tuple(row[k] for row in rows)
        report, witnesses = details(t, values, k, dict(**meta, percent=p, k=k))
        store["grid"].append(report)
        store["witnesses"].extend(witnesses)
    return rows


def order(a, b):
    if a is None and b is None:
        return "both_unreached"
    if a is None:
        return "short_unreached"
    if b is None:
        return "long_unreached"
    return "short_first" if a < b else "long_first" if b < a else "tie"


def compare(t, rows, meta):
    """Damage at the shortest crossing. Per-use headroom is changed separately."""
    base = F(sum(t.initial), t.uses)
    ok = min(t.initial) > 0
    i = first(rows[1])
    for j, h in enumerate(t.leads[1:], 2):
        k = first(rows[j])
        n0, n1 = t.counts[0], t.counts[j - 1]
        x, y = F(rows[1][0], n0), F(rows[j][0], n1)
        a = b = None
        if ok:
            a = index_of(rows[1], base * n0)
            b = index_of(rows[j], base * n1)
        harm = None
        if i is not None and ok:
            harm = F(rows[1][0] - rows[1][i], n0) - F(rows[j][0] - rows[j][i], n1)
        yield dict(
            **meta,
            short=t.leads[0],
            long=h,
            reports=t.n,
            all_start_positive=int(ok),
            initial_gap=number(x - y, t.scale),
            short_first=i,
            long_first=k,
            actual=order(i, k) if ok else "not_positive",
            damage_gap=number(harm, t.scale) if harm is not None else "",
            common=number(base, t.scale),
            equal_short=a,
            equal_long=b,
            equalized=order(a, b) if ok else "not_positive",
        )


def surplus(g):
    pos = sorted((int(v) for v in g if v > 0), reverse=True)
    total = sum(pos)
    target = F(int(g.sum()), total)
    require(0 < target <= 1, "positive headroom")
    path = list(accumulate(pos))

    def hit(f):
        return 1 + bisect_left(path, f * total)

    return target, hit, total


def explain(t, tr, per, meta):
    if min(t.initial) <= 0:
        return
    a, short, credit = surplus(t.g[:, 0])
    i = short(a)
    for j, h in enumerate(t.leads[1:], 1):
        b, long, other = surplus(t.g[:, j])
        k = long(b)
        require(
            i == first(tr[1]) and k == first(tr[1 + j]), "positive-share representation"
        )
        left = F((short(b) - i) + (k - long(a)), 2)
        right = F((long(a) - i) + (k - short(b)), 2)
        p, q = first(per[1]), first(per[1 + j])
        require(
            left + right == k - i and p is not None and q is not None,
            "count decomposition",
        )
        third = (q - p) - (k - i)
        yield dict(
            **meta,
            short=t.leads[0],
            long=h,
            short_credit=credit,
            long_credit=other,
            rho_short=str(a),
            rho_long=str(b),
            short_T=i,
            long_T=k,
            short_curve_long_fraction=short(b),
            long_curve_short_fraction=long(a),
            surplus_effect=number(left, 1, 1),
            shape_effect=number(right, 1, 1),
            T_gap=k - i,
            history_effect=third,
            P_gap=q - p,
        )
