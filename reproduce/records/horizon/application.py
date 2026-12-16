"""Test sealed selectors against fixed services and against each other."""

from collections import defaultdict
import numpy as np
from issued import verify_us, us_table, gb_records, frame
from optimize import gap, runs
from protocol import (
    HOURS,
    US_NAMES,
    US_SCALE,
    CLOCKS,
    RATES,
    GB_NAMES,
    FULL,
    years,
    us_source,
    quarters,
    number,
    require,
    old_tables,
)
from select_rules import objectives
from margins import fmt
from experiments import save
from sealed import check_plans


def selectors(plans, leads, menu):
    available = {r["goal"]: tuple(r["pick"].split("/")) for r in plans}
    require(tuple(available) == (*objectives(leads), "portfolio"), "missing selector")
    return {**available, **{"fixed-" + a: (a,) * len(leads) for a in menu}}


def ordered(rows, pcts):
    groups = defaultdict(list)
    for r in rows:
        groups[
            r["clock"], r["source"], r["contract"], r["period"], int(r["percent"])
        ].append(r)
    require({k[-1] for k in groups} == set(pcts), "selection budget")
    return groups


def metrics(u, counts, scale, totals, pooled):
    """Four rows: no stress, worst, then both ends of the same-set contrast.

    The first element of each row is pooled. The rest are individual leads.
    """
    un, worst, lo, hi = totals.tolist()
    other, pref = pooled[:2].tolist()
    require(sum(un[1:]) == un[0] and len(un) == len(counts) + 1, "objective axes")
    for w, v, cheap, expensive, m, n in zip(
        worst, pref, lo, hi, un, other, strict=True
    ):
        require(
            cheap <= w - v <= expensive and cheap <= m - n <= expensive,
            "shared-mask inclusion",
        )
    n = sum(counts)
    m, a, least = gap(worst, counts)
    m0, a0, least0 = gap(pref, counts)
    row = dict(
        **u,
        uses=n,
        counts=fmt(counts),
        scale=scale,
        nominal=un[0],
        nominal_leads=fmt(un[1:]),
        pooled=worst[0],
        individual=fmt(worst[1:]),
        same_low=lo[0],
        same_high=hi[0],
        same_leads_low=fmt(lo[1:]),
        same_leads_high=fmt(hi[1:]),
        nominal_mean=number(un[0], scale * n),
        pooled_mean=number(m, scale),
        weakest=number(least, scale),
        ordinary_delta=number(un[0] - other[0], scale * n),
        pooled_delta=number(m - m0, scale),
        weakest_delta=number(least - least0, scale),
        same_min=number(lo[0], scale * n),
        same_max=number(hi[0], scale * n),
    )
    return row


def contrasts(meta, method, leads, counts, scale, totals, pooled):
    # Do not silently replace a pre-stated lead by the best retrospectively.
    for j, (h, n) in enumerate(zip(leads, counts, strict=True), 1):
        a = totals[1, j].item()
        b = pooled[1, j].item()
        lo, hi = totals[2:, j].tolist()
        yield dict(
            **meta,
            selector=method,
            lead=h,
            stated=int(method == "h" + str(h) or method == "portfolio"),
            uses=n,
            scale=scale,
            minimum=a,
            comparator=b,
            change=a - b,
            lower=lo,
            upper=hi,
            delta=number(a - b, n * scale),
        )


def matrix(lead):
    return np.column_stack((lead.sum(axis=1), lead))


def instant(x, k):
    q = matrix(x)
    return q.sum(axis=0) - np.sort(np.maximum(q, 0), axis=0)[::-1][:k].sum(axis=0)


def test_us(rows, store):
    docs, labels = verify_us(us_source())
    groups = ordered(rows, RATES)
    for c in CLOCKS:
        truth = {t: v for (s, m, t), v in labels.items() if s == c and m == "DSD"}
        ys = tuple(years(c))
        for period, include in (
            ("all", ys),
            ("after_first", ys[1:]),
            *((str(y), (y,)) for y in ys),
        ):
            sub = {
                d: {h: r for h, r in group.items() if int(r["target"][:4]) in include}
                for d, group in docs[c].items()
            }
            sub = {d: group for d, group in sub.items() if group}
            tab = us_table(sub, truth, "x")
            values = {a: us_table(sub, truth, a).g for a in US_NAMES}
            year = np.zeros(tab.g.shape, dtype=int)
            for i, d in enumerate(tab.ids):
                for h, r in sub[d].items():
                    year[i, HOURS.index(h)] = int(r["target"][:4])
            require(
                int(np.max([np.abs(g).max() for g in values.values()])) * tab.n * 6
                < 2**60,
                "US differences",
            )
            ref = sum(
                abs(int(r["x"]) - truth[r["target"]][0] * US_SCALE)
                for g in sub.values()
                for r in g.values()
            )
            cache = {}

            def make(path):
                if path not in cache:
                    g = np.zeros_like(tab.g)
                    for y, pick in zip(include, path, strict=True):
                        for j, a in enumerate(pick):
                            ix = year[:, j] == y
                            g[ix, j] = values[a][ix, j]
                    cache[path] = g
                return cache[path]

            for src in ("RSGA", "DSD"):
                for pct in RATES:
                    k = tab.n * pct // 100
                    choices = [
                        selectors(groups[c, src, "T", str(y), pct], HOURS, US_NAMES)
                        for y in include
                    ]
                    paths = {key: tuple(t[key] for t in choices) for key in choices[0]}
                    comp = paths["pooled"]
                    base = make(comp)
                    all_scores = {}
                    for path in dict.fromkeys(paths.values()):
                        g = make(path)
                        delta = g - base
                        all_scores[path] = np.stack(
                            (
                                matrix(g).sum(axis=0),
                                instant(g, k),
                                instant(delta, k),
                                -instant(-delta, k),
                            )
                        )
                    meta = dict(
                        clock=c,
                        source=src,
                        contract="T",
                        period=period,
                        percent=pct,
                        reports=tab.n,
                        k=k,
                    )
                    for method, path in paths.items():
                        u = dict(
                            **meta,
                            selector=method,
                            periods=len(include),
                            changed=sum(
                                p != b for p, b in zip(path, comp, strict=True)
                            ),
                            changed_leads=sum(
                                x != y
                                for p, b in zip(path, comp, strict=True)
                                for x, y in zip(p, b, strict=True)
                            ),
                            path="|".join(fmt(p) for p in path),
                            reference_cost=ref,
                        )
                        store["test"].append(
                            metrics(
                                u,
                                tab.counts,
                                US_SCALE,
                                all_scores[path],
                                all_scores[comp],
                            )
                        )
                        store["leads"].extend(
                            contrasts(
                                meta,
                                method,
                                HOURS,
                                tab.counts,
                                US_SCALE,
                                all_scores[path],
                                all_scores[comp],
                            )
                        )
        print("later years", c, flush=True)


def run_values(table, cache, k):
    """Column reuse is local to one test quarter and contract."""
    if table.kind == "T":
        return instant(table.g, k)
    results = []
    for j in range(-1, table.m):
        col = table.states.sum(axis=2) if j == -1 else table.states[:, :, j]
        sig = col.tobytes()
        if sig not in cache:
            cache[sig] = (
                runs(col, table.n, False, 0)[0] if col.any() else [0] * (table.n + 1)
            )
        results.append(cache[sig][k])
    return np.array(results, dtype=np.int64)


def test_gb(rows, store):
    offers, peaks = gb_records()
    groups = ordered(rows, RATES)
    periods = list(quarters())
    history = defaultdict(dict)
    ftab = {}
    for q, start, end in periods:
        f = frame(offers, peaks, start, end)
        ftab[q] = f
        for mode in ("T", "P"):
            cache = {}
            for pct in RATES:
                k = len(f.ids) * pct // 100
                chosen = selectors(
                    groups["18UTC", "INDO", mode, q, pct], FULL, GB_NAMES
                )
                ref = chosen["pooled"]
                results = {}
                for method, pick in chosen.items():
                    if pick not in results:
                        t = f.board(mode, pick)
                        values = np.array((sum(t.initial), *t.initial), dtype=np.int64)
                        results[pick] = np.stack(
                            (
                                values,
                                run_values(t, cache, k),
                                run_values(f.board(mode, pick, ref), cache, k),
                                -run_values(f.board(mode, ref, pick), cache, k),
                            )
                        )
                    history[mode, pct, method][q] = (pick, results[pick])
        print("later quarter", q, flush=True)
    allq = [q for q, _, _ in periods]
    previous = {
        (int(r["percent"]), r["selection"]): r
        for r in next(old_tables(["primary/selection"]))
    }
    for period, sample in [
        ("all", allq),
        *((q, [q]) for q in allq),
        *(
            (f"omit{y}", [q for q in allq if not q.startswith(str(y))])
            for y in (2023, 2024, 2025)
        ),
    ]:
        counts = tuple(sum(ftab[q].counts[j] for q in sample) for j in range(len(FULL)))
        cost = sum(ftab[q].ref for q in sample)
        for (mode, pct, method), quarters_by_rule in history.items():
            total = sum(quarters_by_rule[q][1] for q in sample)
            rival = history[mode, pct, "pooled"]
            comp = sum(rival[q][1] for q in sample)
            path = [quarters_by_rule[q][0] for q in sample]
            base = [rival[q][0] for q in sample]
            k = sum(len(ftab[q].ids) * pct // 100 for q in sample)
            n = sum(len(ftab[q].ids) for q in sample)
            meta = dict(
                clock="18UTC",
                source="INDO",
                contract=mode,
                period=period,
                percent=pct,
                reports=n,
                k=k,
            )
            u = dict(
                **meta,
                selector=method,
                periods=len(sample),
                changed=sum(p != b for p, b in zip(path, base, strict=True)),
                changed_leads=sum(
                    x != y
                    for p, b in zip(path, base, strict=True)
                    for x, y in zip(p, b, strict=True)
                ),
                path="|".join(fmt(p) for p in path),
                reference_cost=cost,
            )
            result = metrics(u, counts, 2, total, comp)
            store["test"].append(result)
            store["leads"].extend(contrasts(meta, method, FULL, counts, 2, total, comp))
            if period == "all" and method in ("ordinary", "pooled"):
                orig = previous[pct, mode if method == "pooled" else "ordinary"]
                require(
                    int(orig["budget"]) == k
                    and int(orig["uses"]) == sum(counts)
                    and number(cost - result["pooled"], 2 * sum(counts), 8)
                    == orig[mode],
                    "GB later costs",
                )


def outcome(folder, dest, domain):
    plans = [r for r in check_plans(folder) if r["domain"] == domain]
    store = defaultdict(list)
    (test_us if domain == "US" else test_gb)(plans, store)
    return save(dest, store)
