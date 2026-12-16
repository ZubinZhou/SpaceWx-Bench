"""Explanatory diagnostics fixed after seeing the main GB analysis."""

from dataclasses import replace
from datetime import date
from collections import Counter
import numpy as np
from records import FIRST, STOP, RATES, check, parse, write, rounded
from ledger import boards, frame
from outages import prices, solve
from fields import threshold
from test_choices import quarter, fmt
from fractions import Fraction
from collections import defaultdict


def capped(rows, b):
    """Disallow any further loss when a run has length b."""
    pay = prices(rows)
    n, h = pay.shape
    check(1 <= b <= 13, "run bound")
    price = pay[:, np.minimum(np.arange(b), h - 1)]
    bad = -(1 << 58)
    old = np.full((b + 1, n + 1), bad, dtype=np.int64)
    old[0] = 0
    new = old.copy()
    for fee in price:
        new[0] = old.max(axis=0)
        new[1:, 1:] = old[:b, :-1] + fee[:, None]
        old, new = new, old
    return list(map(int, old.max(axis=0)))


def closures(uses):
    base = boards(uses, (13,))[13]
    inside = [replace(u, em=u.old) for u in uses]
    insured = boards(inside, (13,))[13]
    check((insured.transient == base.transient).all(), "reference intact")
    t = base.transient.sum(1)[:, None]
    for cap in range(1, 14):
        for label, c in (
            ("T", t),
            ("P", base.permanent),
            ("insured", insured.permanent),
        ):
            p = capped(c, cap) if cap < 13 else solve(c).damage
            yield summary("cap", 13, cap if cap < 13 else "none", label, base, p)
    for h in range(2, 14):
        panel = [r for r in uses if r.h <= h]
        cap = 14 - h
        check(all(len(r.candidates) > cap for r in panel), "no seasonal exit")
        view = boards(panel, (13,))[13]
        for label, c in [("T", view.transient.sum(1)[:, None]), ("P", view.permanent)]:
            yield summary("insured_depth", h, cap, label, view, capped(c, cap))


def summary(test, h, b, label, base, p):
    n = len(base.ids)
    return dict(
        test=test,
        last_lead=h,
        max_run=b,
        contract=label,
        uses=base.count,
        nominal2=base.gain,
        first=threshold(base.gain, p),
        **{"p" + str(q): base.gain - p[q * n // 100] for q in RATES},
    )


def decomposition(main, uses):
    for line in parse((main / "sets.csv").read_bytes()):
        if (line["panel"], line["scope"], line["contract"]) != ("GB12", "main", "P"):
            continue
        lost = {date.fromisoformat(x) for x in line["lost"].split("/") if x}
        longest = run = 0
        for day in sorted({r.day for r in uses}):
            run = run + 1 if day in lost else 0
            longest = max(longest, run)
        data = Counter()
        for r in uses:
            if r.y is None:
                continue
            nxt = next(((d, x) for d, x in r.candidates if d not in lost), None)
            if r.day in lost:
                source = "earlier" if nxt else "emergency"
                replacement = nxt[1] if nxt else r.em
                data[source] += 1
                data[source + "_damage"] += abs(replacement - r.y) - abs(r.first - r.y)
            data["nominal"] += abs(r.old - r.y) - abs(r.first - r.y)
        rem = data["nominal"] - data["emergency_damage"] - data["earlier_damage"]
        check(rem * 2 == int(line["gain2"]), "attribution")
        yield dict(
            k=line["k"],
            used=len(lost),
            max_run=longest,
            remaining=rem,
            archive=data["earlier"],
            archive_damage=data["earlier_damage"],
            emergency=data["emergency"],
            emergency_damage=data["emergency_damage"],
        )


def run(rows, y, choices, main, out):
    uses = frame(rows, y, FIRST, STOP)
    write(out / "mechanisms.csv", closures(uses))
    write(out / "path.csv", decomposition(main, uses))
    sel = {
        (r["quarter"], int(r["percent"])): r
        for r in parse((choices / "choices.csv").read_bytes())
    }
    annual = []
    examples = []
    for year in (2023, 2024, 2025):
        hold = frame(rows, y, date(year, 1, 1), date(year + 1, 1, 1))
        result, sets = quarter(str(year) + "Q1", hold, sel)
        annual += result
        examples += sets
    write(out / "annual.csv", annual)
    write(out / "annual_sets.csv", examples)
    total = pooled_years(annual)
    write(out / "annual_choice.csv", total)


def pooled_years(annual):
    by = defaultdict(list)
    for row in annual:
        by[row["percent"], row["selection"]].append(row)
    for (q, c), g in by.items():
        check(len(g) == 3, "annual blocks")
        n = sum(row["uses"] for row in g)
        expected = sum(Fraction(r["iid_num2"], r["iid_den"]) for r in g)
        metrics = {
            k: rounded(sum(r[k + "2"] for r in g), 2 * n)
            for k in ("nominal", "T", "P", "delta_P", "paired_low", "paired_high")
        }
        yield dict(
            percent=q,
            selection=c,
            uses=n,
            budget=sum(r["k"] for r in g),
            changed=sum(r["ordinary"] != r["rule"] for r in g),
            iid=fmt(expected / (2 * n)),
            **metrics,
        )
