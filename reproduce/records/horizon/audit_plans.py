"""Second implementation of pre-period validation and subsequent policy losses."""

from collections import Counter, defaultdict
from fractions import Fraction as R
from itertools import chain
from datetime import date
import numpy as np
from alternate import US, Power, gb_source
from audit_grids import eq, near, vec, tuples
from protocol import (
    US_NAMES,
    GB_NAMES,
    FULL,
    HOURS,
    DAY,
    RATES,
    CLOCKS,
    us_source,
    sha,
    require,
)

KEY = ("clock", "source", "contract", "period", "percent")
STATS = Counter()


def stamp(used):
    return sha("".join(f"{t},{y},{s}\n" for t, (y, s) in sorted(used.items())).encode())


def plan_rows(folder):
    return tuples(folder, "validation", KEY), tuples(folder, "picks", KEY)


def rank(meta, logs, choices, tags, menu, leads, boards, used, limit):
    """Independently maximize exact signed differences, resolving ties by rank."""
    clock, source, mode, period = meta
    main = boards[menu[0]]
    n = len(main.dates)
    count = main.counts
    memo = {}
    history = (
        {name: [b.path(v) for v in b.by_lead()] for name, b in boards.items()}
        if mode == "T"
        else None
    )
    latest = max((s for v, s in used.values()), default="")
    require(latest < limit and all(str(d) < limit[:10] for d in used), "release gate")
    for rate in RATES:
        k = n * rate // 100
        head = (*meta, str(rate))
        val = {}
        data = logs.pop(head)
        for r, name in zip(data, menu, strict=True):
            o = boards[name]
            if history is None:
                values = o.values(k, memo)
            else:
                values = [q[k] for q in history[name]]
            a = int(o.gain.sum())
            eq(
                r,
                method=name,
                at=limit,
                last=latest,
                feedback=stamp(used),
                reports=n,
                k=k,
                ordinary=a,
                pooled=values[0],
            )
            require(
                vec(r["counts"]) == list(count) and vec(r["leads"]) == values[1:],
                "validation margins",
            )
            rates = [R(v, h or 1) for v, h in zip(values[1:], count, strict=True)]
            val[name] = [
                R(a, sum(count) or 1),
                R(values[0], sum(count) or 1),
                min(rates),
                *rates,
            ]
            STATS["candidate validations"] += 1
        best = {}
        specs = ["ordinary", "pooled", "uniform", *("h" + str(h) for h in leads)]
        submitted = choices.pop(head)
        for j, (r, method) in enumerate(zip(submitted[:-1], specs, strict=True)):
            order = sorted(menu, key=lambda key: val[key][j], reverse=True)
            winner = order[0]
            tied = [x for x in order if val[x][j] == val[winner][j]]
            best[method] = (winner,) * len(leads)
            eq(
                r,
                goal=method,
                tied="/".join(tied),
                pick="/".join(best[method]),
                objective=val[winner][j],
                at=limit,
                last=latest,
                feedback=stamp(used),
                reports=n,
                k=k,
            )
        best["portfolio"] = tuple(best[goal][0] for goal in specs[3:])
        eq(
            submitted[-1],
            goal="portfolio",
            pick="/".join(best["portfolio"]),
            at=limit,
            last=latest,
            feedback=stamp(used),
            reports=n,
            k=k,
        )
        STATS["sealed selections"] += len(best)
        best.update({"fixed-" + v: (v,) * len(leads) for v in menu})
        tags[clock, source, mode, period, rate] = best


def later_rows(root):
    return tuples(root, "test", KEY), tuples(root, "leads", (*KEY, "selector"))


def combined(
    r,
    details,
    selector,
    hs,
    counts,
    scale,
    asked,
    budget,
    base,
    path,
    rivals,
    nom,
    mins,
    other0,
    othermin,
    lo,
    hi,
):
    pathlen = len(path)
    eq(
        r,
        selector=selector,
        periods=pathlen,
        changed=sum(i != j for i, j in zip(path, rivals, strict=True)),
        changed_leads=sum(
            i != j
            for i, j in zip(
                chain.from_iterable(path), chain.from_iterable(rivals), strict=True
            )
        ),
        path="|".join("/".join(p) for p in path),
        reference_cost=base,
        reports=asked,
        k=budget,
        uses=sum(counts),
        scale=scale,
        nominal=nom[0],
        pooled=mins[0],
        same_low=lo[0],
        same_high=hi[0],
    )
    for name, values in (
        ("counts", counts),
        ("nominal_leads", nom[1:]),
        ("individual", mins[1:]),
        ("same_leads_low", lo[1:]),
        ("same_leads_high", hi[1:]),
    ):
        require(vec(r[name]) == list(values), ("policy row", name))
    den = scale * sum(counts)
    a = min(R(int(v), int(n) * scale) for v, n in zip(mins[1:], counts, strict=True))
    b = min(
        R(int(v), int(n) * scale) for v, n in zip(othermin[1:], counts, strict=True)
    )
    for name, value in (
        ("nominal_mean", nom[0] / den),
        ("pooled_mean", mins[0] / den),
        ("weakest", a),
        ("ordinary_delta", (nom[0] - other0[0]) / den),
        ("pooled_delta", (mins[0] - othermin[0]) / den),
        ("weakest_delta", a - b),
        ("same_min", lo[0] / den),
        ("same_max", hi[0] / den),
    ):
        near(r[name], value)
    STATS["scored paths"] += 1
    for j, (v, h, n) in enumerate(zip(details, hs, counts, strict=True), 1):
        diff = mins[j] - othermin[j]
        eq(
            v,
            lead=h,
            stated=int(selector in ("portfolio", "h" + str(h))),
            uses=n,
            scale=scale,
            minimum=mins[j],
            comparator=othermin[j],
            change=diff,
            lower=lo[j],
            upper=hi[j],
        )
        near(v["delta"], diff / (scale * n))
        STATS["lead contrasts"] += 1


def us_bounds(obj, k):
    """Partition lost advantages without sorting the entire path."""
    gain = obj.gain
    v = np.column_stack((gain.sum(1), gain))
    total = v.sum(0)
    penalty = np.zeros(v.shape[1], dtype=np.int64)
    if k:
        penalty = np.maximum(0, np.partition(v, -k, axis=0)[-k:]).sum(0)
    return total, total - penalty


def us_checks(root, logs, picks, tags):
    records, details = later_rows(root)
    raw = us_source()
    for c in CLOCKS:
        us = US(raw, c)
        ys = sorted({int(r["target"][:4]) for g in us.by_day.values() for r in g})
        for src in ("RSGA", "DSD"):
            for y in ys:
                cutoff = f"{y - 1}-12-05T00:00:00Z"
                past = us.validation(src, cutoff)
                rank(
                    (c, src, "T", str(y)),
                    logs,
                    picks,
                    tags,
                    US_NAMES,
                    HOURS,
                    {a: past.build(a) for a in US_NAMES},
                    past.used,
                    cutoff,
                )
        for period, included in [
            ("all", ys),
            ("after_first", ys[1:]),
            *((str(y), [y]) for y in ys),
        ]:
            selected = us.test(include=included)
            n = len(selected.dates)
            for src in ("DSD", "RSGA"):
                for rate in RATES:
                    choices = [tags[c, src, "T", str(y), rate] for y in included]
                    by_method = {
                        a: {y: row[a] for y, row in zip(included, choices, strict=True)}
                        for a in choices[0]
                    }
                    comp = by_method["pooled"]
                    key = c, src, "T", period, str(rate)
                    k = n * rate // 100
                    nom0, low0 = us_bounds(selected.build(comp), k)
                    for row, a in zip(records.pop(key), by_method, strict=True):
                        path = by_method[a]
                        b = selected.build(path)
                        nom, lo = us_bounds(b, k)
                        _, min_pair = us_bounds(selected.build(path, comp), k)
                        _, neg = us_bounds(selected.build(comp, path), k)
                        combined(
                            row,
                            details.pop((*key, a)),
                            a,
                            HOURS,
                            b.counts,
                            b.scale,
                            n,
                            k,
                            selected.ref,
                            list(path.values()),
                            list(comp.values()),
                            nom,
                            lo,
                            nom0,
                            low0,
                            min_pair,
                            -neg,
                        )
        print("checked US policies", c, flush=True)
    require(not records and not details, "extra US paths")


def gb_checks(root, logs, picks, tags):
    records, details = later_rows(root)
    raw = gb_source()
    parts = defaultdict(dict)
    ledgers = {}
    for y in range(2023, 2026):
        for j in range(4):
            q = f"{y}Q{j + 1}"
            begin = date(y, 1 + 3 * j, 1)
            end = date(y + 1, 1, 1) if j == 3 else date(y, 4 + 3 * j, 1)
            at = str(begin) + "T00:00:00Z"
            past = Power(raw, end=begin - 20 * DAY, limit=at)
            test = Power(raw, begin, end)
            ledgers[q] = test
            for mode in ("T", "P"):
                rank(
                    ("18UTC", "INDO", mode, q),
                    logs,
                    picks,
                    tags,
                    GB_NAMES,
                    FULL,
                    {name: past.build(name, mode) for name in GB_NAMES},
                    past.used,
                    at,
                )
                memo = {}
                for rate in RATES:
                    menu = tags["18UTC", "INDO", mode, q, rate]
                    budget = len(test.dates) * rate // 100
                    for name, pick in menu.items():
                        base = menu["pooled"]
                        a = test.build(pick, mode)
                        b = test.build(pick, mode, base)
                        c = test.build(base, mode, pick)
                        nominal = [int(a.gain.sum()), *a.gain.sum(0).tolist()]
                        parts[mode, rate, name][q] = np.array(
                            [
                                nominal,
                                a.values(budget, memo),
                                b.values(budget, memo),
                                [-x for x in c.values(budget, memo)],
                            ]
                        )
            print("checked GB policies", q, flush=True)

    qs = list(ledgers)
    for period, which in [
        ("all", qs),
        *((q, [q]) for q in qs),
        *((f"omit{y}", [q for q in qs if int(q[:4]) != y]) for y in (2023, 2024, 2025)),
    ]:
        sizes = [len(ledgers[q].dates) for q in which]
        counts = tuple(
            sum(z) for z in zip(*(ledgers[q].counts for q in which), strict=True)
        )
        base = sum(ledgers[q].ref for q in which)
        for mode in ("T", "P"):
            for rate in RATES:
                choices = [tags["18UTC", "INDO", mode, q, rate] for q in which]
                k = sum(v * rate // 100 for v in sizes)
                key = "18UTC", "INDO", mode, period, str(rate)

                def add(name):
                    return np.stack([parts[mode, rate, name][q] for q in which]).sum(0)

                v0 = add("pooled")
                for r, name in zip(records.pop(key), choices[0], strict=True):
                    v = add(name)
                    combined(
                        r,
                        details.pop((*key, name)),
                        name,
                        FULL,
                        counts,
                        2,
                        sum(sizes),
                        k,
                        base,
                        [c[name] for c in choices],
                        [c["pooled"] for c in choices],
                        v[0],
                        v[1],
                        v0[0],
                        v0[1],
                        v[2],
                        v[3],
                    )
    require(not records and not details, "extra GB paths")


def audit(plans, root):
    STATS.clear()
    todo = (*plan_rows(plans), {})
    us_checks(root / "US", *todo)
    gb_checks(root / "GB", *todo)
    require(not todo[0] and not todo[1], "extra validation")
    return dict(STATS)
