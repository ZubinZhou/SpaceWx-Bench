"""Independently recover the chronology, all objective values and paired costs."""

from collections import Counter, defaultdict
from datetime import date, timedelta
from fractions import Fraction
from itertools import product
from check_data import seconds
from independent import (
    A,
    GRID,
    OPTIONS,
    columns,
    loss_arrays,
    reference,
    erode,
    independent,
    unlinked,
    compare,
    ok,
    benefits,
)

LABELS = ("ordinary", "month", "T", "P")


def windows():
    for year in range(2023, 2026):
        for q in range(4):
            start = date(year, 3 * q + 1, 1)
            end = date(year, 3 * q + 4, 1) if q < 3 else date(year + 1, 1, 1)
            yield f"{year}Q{q + 1}", start, end


def training(data, root, checks):
    traces = columns(root, "training", "quarter rule percent")
    chosen = columns(root, "choices", "quarter percent")
    ok(
        len(traces) == 12 * len(GRID) * len(OPTIONS) and len(chosen) == 12 * len(GRID),
        "choice count",
    )
    frozen = {}
    for q, begin, _ in windows():
        cut = begin - timedelta(days=21)
        at = str(begin) + "T00:00:00Z"
        ids, cases = data.part(A, cut + timedelta(days=1), feedback=seconds(at))
        last = max(t for d, t, h, v, e, y in cases)
        ok(last < begin and max(ids) == cut, "feedback")
        objective = defaultdict(dict)
        for rule in OPTIONS:
            n, ref, val, t, c = loss_arrays(ids, cases, rule)
            exact = reference(c)
            immediate = erode(t.sum(1))
            month = unlinked(t, [s.replace(day=1) for s in ids])
            for pct in GRID:
                k = len(ids) * pct // 100
                obj = (val, val + month[k], val + immediate[k], val + exact[k])
                compare(
                    traces[q, str(rule), str(pct)],
                    start=A,
                    end=cut,
                    latest_target=last,
                    at=at,
                    batches=len(ids),
                    scored=n,
                    k=k,
                    **dict(zip(LABELS, obj)),
                )
                for tag, number in zip(LABELS, obj):
                    objective[pct, tag][rule] = number
                    checks["validation_costs"] += 1
        for pct in GRID:
            options = {}
            for tag in LABELS:
                losses = objective[pct, tag]
                options[tag] = min(OPTIONS, key=losses.get)
                checks["frozen_choices"] += 1
            compare(chosen[q, str(pct)], **options)
            options.update({"fixed" + str(z): z for z in OPTIONS})
            frozen[q, pct] = options
    return frozen


def assess(data, root, selected, checks, annual=False):
    indiv = columns(
        root, "annual" if annual else "quarters", "quarter percent selection"
    )
    pooled = columns(
        root, "annual_choice" if annual else "selection", "percent selection"
    )
    example = columns(
        root, "annual_sets" if annual else "quarter_sets", "quarter k rule ordinary"
    )
    summary = defaultdict(list)
    size = 3 if annual else 12
    ok(len(pooled) == 66 and len(indiv) == size * 66, "test count")
    for q, date0, date1 in windows():
        if annual:
            if date0.month != 1:
                continue
            date1 = date(date0.year + 1, 1, 1)
        ids, facts = data.part(date0, date1)
        decisions = {}
        for rule in OPTIONS:
            n, old, m, t, c = loss_arrays(ids, facts, rule)
            decisions[rule] = (m, erode(t.sum(1)), c, reference(c))
        matched = {}
        seen = set()
        for pct in GRID:
            k = len(ids) * pct // 100
            pick = selected[q, pct]
            control = pick["ordinary"]
            x, t0, c0, adv0 = decisions[control]
            for label, rule in pick.items():
                key = (rule, control)
                m, tr, c, worst = decisions[rule]
                if key not in matched:
                    matched[key] = (reference(c - c0), reference(c0 - c))
                high, low = matched[key]
                p = m + worst[k]
                delta = p - (x + adv0[k])
                up = m - x + high[k]
                down = m - x - low[k]
                iid = m + independent(c, pct)
                r = indiv[q, str(pct), label]
                compare(
                    r,
                    k=k,
                    batches=len(ids),
                    uses=n,
                    rule=rule,
                    ordinary=control,
                    nominal2=m,
                    T2=m + tr[k],
                    P2=p,
                    delta_P2=delta,
                    paired_low2=down,
                    paired_high2=up,
                    iid_mw=iid / (2 * n),
                )
                ok(
                    Fraction(int(r["iid_num2"]), int(r["iid_den"])) == iid,
                    "iid precision",
                )
                summary[pct, label].append(
                    (q, n, k, rule != control, m, m + tr[k], p, iid, delta, down, up)
                )
                checks["annual_test_rows" if annual else "quarter_test_rows"] += 1
                if (rule, control, k) in seen:
                    continue
                seen.add((rule, control, k))
                w = example[q, str(k), str(rule), str(control)]
                for f, value in [
                    ("maximum", p),
                    ("paired_low", down),
                    ("paired_high", up),
                ]:
                    mask = {date.fromisoformat(s) for s in w[f].split("/") if s}
                    ok(len(mask) <= k and mask <= set(ids), "selector exposure")
                    a = benefits(facts, mask, rule)[1]
                    against = (
                        old if f == "maximum" else benefits(facts, mask, control)[1]
                    )
                    ok(against - a == value, "selector scenario")
                    checks["decision_sets"] += 1
    for (pct, label), values in summary.items():
        ok(len(values) == size, "period count")
        sums = [sum(v) for v in list(zip(*values))[1:]]
        n, k, changes = sums[:3]
        names = (
            "nominal",
            "T",
            "P",
            "iid",
            "delta_P",
            "paired_low" if annual else "paired_min",
            "paired_high" if annual else "paired_max",
        )
        compare(
            pooled[str(pct), label],
            uses=n,
            budget=k,
            changed=changes,
            **{
                label_key: Fraction(z, 2 * n)
                for label_key, z in zip(names, sums[3:], strict=True)
            },
        )
    return summary


def stability(root, bins):
    values = {
        p: [(q, n, delta) for q, n, k, c, a, b, d, e, delta, low, h in bins[p, "P"]]
        for p in GRID
    }

    def avg(v):
        return Fraction(sum(d for q, n, d in v), 2 * sum(n for q, n, d in v))

    center = {p: avg(v) for p, v in values.items()}
    parts = {p: [d - 2 * n * center[p] for q, n, d in v] for p, v in values.items()}
    n = sum(n for q, n, d in values[0])
    # Antithetic sign vectors give equal absolute deviations, fix the first sign.
    maxima = sorted(
        max(abs(sum(a * j for a, j in zip(g, (1,) + b))) for g in parts.values())
        / (2 * n)
        for b in product([1, -1], repeat=11)
    )
    r = maxima[1945]
    checks = columns(root, "sensitivity", "percent")
    for p in GRID:
        result = checks[(str(p),)]
        compare(
            result, radius=r, change=center[p], low=center[p] - r, high=center[p] + r
        )
        for tag, length in [("year", 4), ("quarter", 6)]:
            vals = values[p]
            leave = [
                avg([x for x in vals if x[0][:length] != id0])
                for id0 in {q[:length] for q, n, d in vals}
            ]
            compare(
                result,
                **{
                    tag + "_low": min(leave),
                    tag + "_high": max(leave),
                    tag + "_lower": sum(d < 0 for d in leave),
                    tag + "_higher": sum(d > 0 for d in leave),
                    tag + "_same": leave.count(0),
                },
            )
    return len(maxima) * 2


def choices(data, chosen, first, extra):
    totals = Counter()
    selected = training(data, chosen, totals)
    full = assess(data, first, selected, totals)
    totals["sign_patterns"] = stability(first, full)
    assess(data, extra, selected, totals, True)
    return totals
