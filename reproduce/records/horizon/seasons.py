"""Decision-year and initial-margin diagnostics, with no claims of future coverage."""

import calendar
from collections import defaultdict
import numpy as np
from protocol import D, SCOPES, RATES, number, require
from sealed import check_plans
from experiments import save
from margins import solve_all, assess, first, fmt
from radio import all_panels


def block_date(d, unit):
    return int(d[:4]) if unit == "year" else (D(d) - D("1970-01-01")).days // int(unit)


def intervals(frames, unit):
    keys = sorted({block_date(d, unit) for frame in frames.values() for d in frame.ids})
    idx = {k: j for j, k in enumerate(keys)}
    count = np.zeros((len(keys), 10), dtype=np.int64)
    total = np.zeros_like(count)
    tags = []
    for name, t in frames.items():
        for h in (1, 2):
            col = len(tags)
            tags.append((name, t.leads[0], t.leads[h]))
            for d, row in zip(t.ids, t.g, strict=True):
                i = idx[block_date(d, unit)]
                count[i, col] += 1
                total[i, col] += row[0] - row[h]
    # No bootstrap estimate for the extrema themselves. Block identities
    # match across archives. Each decision gets the weight of its own block.
    draws = 10000
    rng = np.random.default_rng(20261216)
    gaps = total.sum(axis=0) / (2 * count.sum(axis=0))
    trials = []
    for _ in range(draws // 250):
        w = rng.standard_exponential((250, len(keys)))
        trials.append((w @ total) / (2 * (w @ count)))
    err = np.concatenate(trials) - gaps
    sd = err.std(axis=0, ddof=1)
    require((sd > 0).all() and np.isfinite(err).all(), "nonzero variability")
    z = np.max(np.abs(err) / sd, axis=1)
    radius = np.quantile(z, 0.95, method="higher")
    for j, (name, a, b) in enumerate(tags):
        share = count[:, j] / count[:, j].sum()
        yield dict(
            unit=unit,
            draws=draws,
            panel=name,
            short=a,
            long=b,
            reports=int(count[:, j].sum()),
            blocks=int((count[:, j] != 0).sum()),
            effective=number(1 / np.square(share).sum(), 1, 3),
            gap=number(gaps[j]),
            sd=number(sd[j]),
            factor=number(radius),
            lower=number(gaps[j] - sd[j] * radius),
            upper=number(gaps[j] + sd[j] * radius),
        )


def illustrate(t, meta, tables):
    require(len(set(t.counts)) == 1 and t.m == 3, "weights illustration")
    for mult in (2, 3):
        # Calculate all rates together. The 100-percent endpoint is still optimized.
        q = (mult, 1, 1)
        curve = t.solve(q)[0]
        for pct in RATES:
            b = t.n * pct // 100
            den = t.counts[0] * sum(q) * t.scale
            tables["use"].append(
                dict(
                    **meta,
                    multiple=mult,
                    percent=pct,
                    k=b,
                    integer=curve[b],
                    denominator=den,
                    guarantee=int(curve[b] > 0),
                    mean=number(curve[b], den),
                )
            )


def one(s, year, filter_name, keep, tables):
    full = int(s.scheduled[year] == 3 * (365 + calendar.isleap(int(year))))
    dates = s.keys("triples")
    n = sum(keep(d) for d in dates)
    held = sum(d.startswith(year) for d in dates)
    interval = dict(
        panel=s.panel,
        year=year,
        full=full,
        scheduled=s.scheduled[year],
        annual_triples=held,
        subset=filter_name,
    )
    args = s.boards("triples", retain=keep) if n else (None, None)
    for mode, t in zip(("T", "P"), args, strict=True):
        meta = dict(**interval, contract=mode)
        status = "empty"
        strictly = ""
        firsts = ()
        nom = ()
        if n:
            r = solve_all(t)
            assess(t, meta, tables, r)
            illustrate(
                t,
                dict(
                    panel=s.panel,
                    scope="triples",
                    subset=filter_name,
                    year=year,
                    full=full,
                    contract=mode,
                ),
                tables,
            )
            firsts = tuple(first(v) for v in r[1:])
            nom = t.initial
            require(None not in firsts, "all reports lost")
            strictly = int(nom[0] < min(nom[1:]))
            if min(nom) <= 0:
                status = "not_positive"
            elif firsts[0] < min(firsts[1:]):
                status = "short_first"
            elif firsts[0] == min(firsts[1:]):
                status = "tie"
            else:
                status = "earlier_elsewhere"
        tables["years"].append(
            dict(
                **meta,
                reports=n,
                nominal=fmt(nom),
                short_smallest=strictly,
                crossings=fmt(firsts),
                order=status,
            )
        )


def trends(folder, dest):
    check_plans(folder)
    tables = defaultdict(list)
    whole = {}
    for name, s in all_panels().items():
        for scope in SCOPES:
            for mode, t in zip(("T", "P"), s.boards(scope), strict=True):
                if scope == "triples" and mode == "T":
                    whole[name] = t
                illustrate(
                    t,
                    dict(
                        panel=name,
                        scope=scope,
                        subset="all",
                        year="",
                        full="",
                        contract=mode,
                    ),
                    tables,
                )
        for y in sorted(s.scheduled):
            one(s, y, "only", lambda d, y=y: d.startswith(y), tables)
            one(s, y, "omit", lambda d, y=y: not d.startswith(y), tables)
        print("years", name, flush=True)
    for unit in ("28", "56", "year"):
        tables["bands"].extend(intervals(whole, unit))
    return save(dest, tables)
