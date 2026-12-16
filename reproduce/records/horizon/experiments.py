"""Additional finite-record evidence. Reuse sealed predictions without refitting."""

from collections import defaultdict
from protocol import (
    RATES,
    CLOCKS,
    FIRST,
    STOP,
    FULL,
    HOURS,
    SCOPES,
    RIDGE,
    US_STEP,
    csv_out,
    write,
    old_grid,
    old_tables,
    us_source,
    require,
)
from issued import gb_records, frame, verify_us, us_table
from radio import COMPARISONS, all_panels
from margins import assess, compare, explain, tag, first
from sealed import check_plans


def save(folder, tables):
    return {
        k: write(folder / (k + ".csv"), csv_out(rows)) for k, rows in tables.items()
    }


def solar(tables):
    previous = {
        (r["panel"], r["scope"], r["lead_h"], int(r["percent"])): r for r in old_grid()
    }
    for panel, entry in all_panels().items():
        for scope in SCOPES:
            for pair in COMPARISONS:
                a, b = pair
                tr, per = entry.boards(scope, a, b)
                both = []
                for model, table in (("T", tr), ("P", per)):
                    meta = tag("solar", panel, scope, a, b, model)
                    rows = assess(table, meta, tables)
                    both.append(rows)
                    tables["mechanism"].extend(compare(table, rows, meta))
                    if pair == COMPARISONS[0]:
                        for h, row, n in zip(
                            ("pooled", *table.leads),
                            rows,
                            (table.uses, *table.counts),
                            strict=True,
                        ):
                            for pct in RATES:
                                r = previous[panel, scope, str(h), pct]
                                k = table.n * pct // 100
                                require(
                                    (
                                        int(r["reports"]),
                                        int(r["verified_uses"]),
                                        int(r["max_losses"]),
                                        int(r[model + "_total_half_sfu"]),
                                        int(r["first_nonpositive_" + model]),
                                    )
                                    == (table.n, n, k, row[k], first(row)),
                                    (
                                        "previous grid mismatch",
                                        panel,
                                        scope,
                                        h,
                                        pct,
                                        model,
                                    ),
                                )
                                if model == "P":
                                    previous.pop((panel, scope, str(h), pct))
                tables["allocation"].extend(
                    explain(
                        tr,
                        *both,
                        dict(
                            domain="solar",
                            panel=panel,
                            scope=scope,
                            rule=a,
                            reference=b,
                        ),
                    )
                )
            print("solar", panel, scope, flush=True)
    require(not previous, "reference grid")


def fitted(tables):
    docs, labels = verify_us(us_source())
    for c in CLOCKS:
        truth = {t: v for (s, m, t), v in labels.items() if s == c and m == "DSD"}
        for scope in SCOPES:
            rows = {
                d: r
                for d, r in docs[c].items()
                if scope == "calendar"
                or set(r) == set(HOURS)
                and all(v["pair"] == "1" and v["target"] in truth for v in r.values())
            }
            for a, b in [
                *((v, "x") for v in RIDGE),
                *((v + "_plus", v) for v in US_STEP),
            ]:
                tab = us_table(rows, truth, a, b)
                meta = tag("fitted", c, scope, a, b, "T")
                lines = assess(tab, meta, tables)
                tables["mechanism"].extend(compare(tab, lines, meta))
            print("fitted", c, scope, flush=True)


ELECTRIC = (("full", FULL, 0), ("sparse", (2, 7, 13), 0), ("cap2", FULL[:-1], 2))


def missing(offers, peaks, f, model, rule, cap, meta):
    """Response-independent bound on each unverified gain, in half MW."""
    available = {str(d) for d in peaks}
    roster = set(f.ids)
    miss = defaultdict(list)
    for u in offers:
        if u.lead not in f.leads or u.day not in roster or u.target in available:
            continue
        miss[u.target].append(u)
    for t, records in sorted(miss.items()):
        for u in records:
            v = (*u.prices(), u.fallback_mw)
            d = min(f.ids.index(u.day) + 1, cap or len(v) - 1) if model == "P" else 1
            mult = 1 if rule == "50" else 2
            maxsep = mult * max(abs(u.lagged_mw - now) for now in v[: d + 1])
            yield dict(
                **meta,
                unknown=t,
                decision=u.day,
                lead=u.lead,
                range2=maxsep,
                nominal_range2=mult * abs(u.lagged_mw - v[0]),
            )


def gb(tables):
    offered, peaks = gb_records()
    base = {
        (r["panel"], r["contract"], int(r["percent"])): r
        for r in next(old_tables(["primary/grid"]))
        if r["scope"] == "main"
    }
    for scope, leads, cap in ELECTRIC:
        f = frame(offered, peaks, FIRST, STOP, leads=leads)
        for a in ("13", "50"):
            for m in ("T", "P"):
                meta = tag("demand", "GB", scope, a, "0", m)
                t = f.board(m, a, cap=cap)
                rows = assess(t, meta, tables)
                tables["mechanism"].extend(compare(t, rows, meta))
                lost = list(missing(offered, peaks, f, m, a, cap, meta))
                require(
                    len(lost) == t.n * t.m - t.uses
                    and len(set(r["unknown"] for r in lost)) == 4,
                    "missing peaks",
                )
                tables["peaks"].extend(lost)
                if not cap and a == "13":
                    for p in RATES:
                        r = base["GB" + str(len(leads)), m, p]
                        k = t.n * p // 100
                        require(
                            int(r["k"]) == k and int(r["remaining2"]) == rows[0][k],
                            ("previous GB", scope, m, p),
                        )
                print("GB", scope, a, m, flush=True)


def execute(folder, dest, section):
    check_plans(folder)
    tables = defaultdict(list)
    {"solar": solar, "fitted": fitted, "demand": gb}[section](tables)
    return save(dest, tables)
