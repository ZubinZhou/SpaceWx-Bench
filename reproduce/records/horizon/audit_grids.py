"""Independently verify every single-lead and pooled curve, and certify every threshold."""

from collections import Counter, defaultdict
import calendar
import math
from fractions import Fraction as R
import numpy as np
from protocol import (
    CLOCKS,
    FULL,
    D,
    SCOPES,
    PANELS,
    RATES,
    number,
    csv_in,
    us_source,
    sha,
    dump,
    require,
)
from alternate import Power, US, gb_source, solar_files

FIELDS = ("domain", "panel", "scope", "rule", "reference", "contract")
ANNUAL = ("panel", "year", "full", "scheduled", "annual_triples", "subset", "contract")
PAIR = (
    ("direction", "x"),
    ("raw", "x"),
    ("mid", "x"),
    ("trend", "x"),
    ("capped", "x"),
    ("direction", "mid"),
    ("direction", "trend"),
)
COUNT = Counter()


def table(root, name):
    return csv_in((root / (name + ".csv")).read_bytes())


def vec(s):
    return list(map(int, s.split("/"))) if s else []


def near(x, v):
    require(abs(float(x) - float(v)) <= 5.1e-10, ("rounded mean", x, v))


def eq(row, **kwargs):
    for k, v in kwargs.items():
        expected = "" if v is None else str(v)
        require(row[k] == expected, ("entry", k, row[k], expected))


def tuples(root, name, fields):
    groups = defaultdict(list)
    for r in table(root, name):
        groups[tuple(r[k] for k in fields)].append(r)
    return groups


def assess(root, annual=False):
    fields = ANNUAL if annual else FIELDS
    names = ["grid", "crossings", "witnesses"] + (
        ["years"] if annual else ["mechanism"]
    )
    if root.name == "solar":
        names += ["allocation"]
    return {
        k: tuples(root, k, fields[:-1] if k == "allocation" else fields) for k in names
    }


def threshold(obj, lines, w, k, m, u):
    """Verify locations, physical losses and zero global lower envelope at equality."""
    j = obj.leads.index(int(w["lead"]))
    nu = sum(obj.counts)
    nh = obj.counts[j]
    d = w["dates"].split("|") if w["dates"] else []
    vals = obj.tot(d)
    p = sum(vals)
    h = vals[j]
    require(len(d) <= k and h <= 0 < p and m > 0 >= u, "admissible witness")
    lower = R(lines[j + 1][k], nh)
    f = R(w["exact"])
    share = f + R(nh, nu) * (1 - f)
    eq(w, lost=len(d), witness_total=p, lower_exact=m / (m - lower), final_exact=share)
    require(vec(w["witness_leads"]) == vals and int(w["calls"]) >= 1, "joint gains")
    near(w["witness_mean"], R(p, nu * obj.scale))
    near(w["witness_at_lead"], R(h, nh * obj.scale))
    near(w["final_weight"], share)
    near(w["lower"], m / (m - lower))
    near(w["fraction"], f)
    require(p * nh * (1 - f) + f * h * nu == 0 and m / (m - lower) <= f <= 1, "ratio")
    z = [
        (f.denominator - f.numerator) * nh + int(i == j) * f.numerator * nu
        for i in range(len(obj.leads))
    ]
    q = [a // math.gcd(*z) for a in z]
    require(obj.path(q, k)[-1] == 0, "fails independent lower-envelope test")
    COUNT["exact boundary masks"] += 1
    COUNT["omissions in boundary masks"] += len(d)
    return f


def check_paths(data, key, obj):
    curves = data["crossings"].pop(key)
    lines = [obj.path(v) for v in obj.by_lead()]
    initial = lines[0][0]
    ok = min(row[0] for row in lines[1:]) > 0
    count = sum(obj.counts)
    reports = len(obj.dates)
    firsts = []
    equals = []
    for r, line, n, h in zip(
        curves, lines, (count, *obj.counts), ("pool", *obj.leads), strict=True
    ):
        x = next((k for k, c in enumerate(line) if c <= 0), None)
        a = (
            next(
                (k for k, c in enumerate(line) if (line[0] - c) * count >= initial * n),
                None,
            )
            if ok
            else None
        )
        eq(
            r,
            lead=h,
            reports=reports,
            uses=n,
            scale=obj.scale,
            total=line[0],
            first=x,
            at_first=None if x is None else line[x],
            before=line[x - 1] if x else None,
            initial_all=int(ok),
            equal_budget=a,
            curve_sha256=sha(dump(line)),
        )
        near(r["initial"], R(line[0], n * obj.scale))
        firsts.append(x)
        equals.append(a)
        COUNT["objective curves"] += 1
        COUNT["integer budgets"] += len(line)
    extras = defaultdict(list)
    for row in data["witnesses"].pop(key, []):
        extras[int(row["percent"])].append(row)
    for rate, r in zip(RATES, data["grid"].pop(key), strict=True):
        k = reports * rate // 100
        vals = [a[k] for a in lines]
        m = R(vals[0], count)
        a = R(sum(vals[1:]), count)
        u = min(R(x, n) for x, n in zip(vals[1:], obj.counts, strict=True))
        status = "fails" if m <= 0 else "all" if u > 0 else "mixed"
        eq(
            r,
            percent=rate,
            k=k,
            status=status,
            reports=reports,
            uses=count,
            scale=obj.scale,
            total=vals[0],
        )
        require(
            vec(r["leads"]) == list(obj.leads)
            and vec(r["counts"]) == list(obj.counts)
            and vec(r["individual"]) == vals[1:],
            "grid vectors",
        )
        for name, val in (
            ("pooled", m),
            ("least", u),
            ("separate", a),
            ("coupling", m - a),
            ("dispersion", a - u),
        ):
            near(r[name], val / obj.scale)
        bad = extras.pop(rate, [])
        require(
            [int(row["lead"]) for row in bad]
            == [
                h
                for h, v in zip(obj.leads, vals[1:], strict=True)
                if status == "mixed" and v <= 0
            ],
            "witness list",
        )
        if status == "mixed":
            need = [threshold(obj, lines, w, k, m, u) for w in bad]
            crit = []
            for w, f in zip(bad, need, strict=True):
                eq(w, critical=int(f == min(need)), k=k)
                if f == min(need):
                    crit.append(int(w["lead"]))
            eq(r, exact=min(need), floor=m / (m - u))
            near(r["fraction"], min(need))
            near(r["bound"], m / (m - u))
            require(vec(r["critical"]) == crit, "critical lead")
        else:
            eq(r, exact="", floor="", bound="", fraction="", critical="")
        COUNT["rate cells"] += 1
    require(not extras, "extra weights")
    if "years" in data:
        (r,) = data["years"].pop(key)
        status = (
            "not_positive"
            if not ok
            else "earlier_elsewhere"
            if firsts[1] > min(firsts[2:])
            else "tie"
            if firsts[1] in firsts[2:]
            else "short_first"
        )
        nom = [v[0] for v in lines[1:]]
        eq(r, reports=reports, order=status, short_smallest=int(nom[0] < min(nom[1:])))
        require(
            vec(r["nominal"]) == nom and vec(r["crossings"]) == firsts[1:],
            "annual order",
        )
    else:

        def label(i, j):
            if not ok:
                return "not_positive"
            if i is None and j is None:
                return "both_unreached"
            if i is None:
                return "short_unreached"
            if j is None:
                return "long_unreached"
            return "tie" if i == j else "long_first" if j < i else "short_first"

        for j, r in enumerate(data["mechanism"].pop(key), 2):
            eq(
                r,
                short=obj.leads[0],
                long=obj.leads[j - 1],
                reports=reports,
                all_start_positive=int(ok),
                short_first=firsts[1],
                long_first=firsts[j],
                actual=label(firsts[1], firsts[j]),
                equal_short=equals[1],
                equal_long=equals[j],
                equalized=label(equals[1], equals[j]),
            )
            near(
                r["initial_gap"],
                (R(lines[1][0], obj.counts[0]) - R(lines[j][0], obj.counts[j - 1]))
                / obj.scale,
            )
            near(r["common"], R(initial, count * obj.scale))
            i = firsts[1]
            if ok and i is not None:
                near(
                    r["damage_gap"],
                    (
                        R(lines[1][0] - lines[1][i], obj.counts[0])
                        - R(lines[j][0] - lines[j][i], obj.counts[j - 1])
                    )
                    / obj.scale,
                )
            else:
                eq(r, damage_gap="")
    return firsts


def replacement(obj, rows, early, late):
    if min(obj.tot([])) <= 0:
        require(not rows, "allocation without strict advantage")
        return
    cols = [np.cumsum(np.maximum(0, np.sort(a)[::-1])).tolist() for a in obj.gain.T]
    nom = obj.tot([])

    def swap(i, j):
        return next(
            k + 1
            for k, s in enumerate(cols[i])
            if s * cols[j][-1] >= nom[j] * cols[i][-1]
        )

    for j, r in enumerate(rows, 1):
        b, d = swap(0, j), swap(j, 0)
        total = early[j + 1] - early[1]
        change = late[j + 1] - late[1]
        eq(
            r,
            short=obj.leads[0],
            long=obj.leads[j],
            short_T=early[1],
            long_T=early[j + 1],
            T_gap=total,
            P_gap=change,
            history_effect=change - total,
            short_credit=cols[0][-1],
            long_credit=cols[j][-1],
            rho_short=R(nom[0], cols[0][-1]),
            rho_long=R(nom[j], cols[j][-1]),
            short_curve_long_fraction=b,
            long_curve_short_fraction=d,
        )
        near(r["surplus_effect"], (total + b - d) / 2)
        near(r["shape_effect"], (total + d - b) / 2)
        COUNT["decompositions"] += 1
    require(len(rows) == len(obj.leads) - 1, "allocations")


def audit_solar(root, sources):
    data = assess(root)
    for p in PANELS:
        for scope in SCOPES:
            for a, b in PAIR:
                group = ("solar", p, scope, a, b)
                left = sources[p].build(scope, a, b, "T")
                right = sources[p].build(scope, a, b, "P")
                tr = check_paths(data, (*group, "T"), left)
                per = check_paths(data, (*group, "P"), right)
                replacement(left, data["allocation"].pop(group, []), tr, per)
        print("checked fixed rules", p, flush=True)
    require(not any(data.values()), "extra comparisons")


def audit_fitted(root):
    data = assess(root)
    raw = us_source()
    for c in CLOCKS:
        us = US(raw, c)
        for scope in SCOPES:
            series = us.test(scope)
            for pred in ("H", "P", "G", "Q"):
                for a, b in (
                    (pred, "x"),
                    (pred + "_plus", "x"),
                    (pred + "_plus", pred),
                ):
                    check_paths(
                        data, ("fitted", c, scope, a, b, "T"), series.build(a, b)
                    )
    require(not any(data.values()), "fitted comparisons")


def audit_demand(root):
    data = assess(root)
    raw = gb_source()
    missing = tuples(root, "peaks", FIELDS)
    for scope, leads, cap in (
        ("full", FULL, 0),
        ("sparse", (2, 7, 13), 0),
        ("cap2", FULL[:-1], 2),
    ):
        site = Power(raw, leads=leads)
        for choice in ("13", "50"):
            for mode in ("T", "P"):
                key = "demand", "GB", scope, choice, "0", mode
                obj = site.build(choice, mode, cap=cap)
                check_paths(data, key, obj)
                uncovered = site.missing.copy()
                for r in missing.pop(key):
                    t, seq = uncovered.pop((r["decision"], int(r["lead"])))
                    first = abs(seq[0] - seq[1])
                    horizon = (cap or 13) if mode == "P" else 1
                    sep = max(abs(v - seq[1]) for v in seq[: horizon + 1])
                    mult = 1 if choice == "50" else 2
                    eq(r, unknown=t, range2=mult * sep, nominal_range2=mult * first)
                    COUNT["unscored use bounds"] += 1
                require(not uncovered, "missing ledger")
    require(not missing and not any(data.values()), "external comparisons")


def bands(root, sources):
    grouped = tuples(root, "bands", ("unit",))
    frames = {p: o.build(contract="T") for p, o in sources.items()}
    for name in ("28", "56", "year"):

        def k(d):
            return (
                int(d[:4])
                if name == "year"
                else (D(d).toordinal() - 719163) // int(name)
            )

        domain = sorted(set(k(d) for o in frames.values() for d in o.dates))
        ptr = {v: i for i, v in enumerate(domain)}
        weights = np.random.default_rng(20261216).exponential(size=(10000, len(domain)))
        diffs = []
        expected = []
        for p, obj in frames.items():
            ids = np.array([ptr[k(d)] for d in obj.dates])
            counts = np.bincount(ids, minlength=len(domain))
            sel = counts > 0
            denom = (weights[:, sel] * counts[sel]).sum(axis=1)
            for j in (1, 2):
                delta = (obj.gain[:, 0] - obj.gain[:, j]) / 2
                sums = np.bincount(ids, weights=delta, minlength=len(domain))
                obs = float(delta.mean())
                sim = (weights[:, sel] * sums[sel]).sum(axis=1) / denom
                diffs.append(sim - obs)
                expected.append(
                    (
                        p,
                        obj.leads[0],
                        obj.leads[j],
                        int(counts.sum()),
                        int(sel.sum()),
                        obs,
                        counts.sum() ** 2 / (counts @ counts),
                    )
                )
        a = np.array(diffs)
        dev = np.sqrt(((a - a.mean(axis=1, keepdims=True)) ** 2).sum(axis=1) / 9999)
        level = sorted(np.abs(a / dev[:, None]).max(axis=0))[9500]
        for r, (p, h, b, n, z, x, e), sd in zip(
            grouped.pop((name,)), expected, dev, strict=True
        ):
            eq(
                r,
                draws=10000,
                panel=p,
                short=h,
                long=b,
                reports=n,
                blocks=z,
                effective=number(e, 1, 3),
            )
            for field, val in (
                ("gap", x),
                ("sd", sd),
                ("factor", level),
                ("lower", x - level * sd),
                ("upper", x + level * sd),
            ):
                near(r[field], val)
            COUNT["time bands"] += 1
    require(not grouped, "extra band")


def audit_time(root, sources):
    data = assess(root, True)
    use = tuples(root, "use", ("panel", "scope", "subset", "year", "full", "contract"))

    def example(key, obj):
        rows = use.pop(key)
        for mult in (2, 3):
            curve = obj.path((mult, 1, 1))
            denominator = sum(obj.counts) // 3 * (mult + 2) * 2
            for rate in RATES:
                i = len(obj.dates) * rate // 100
                r = rows.pop(0)
                eq(
                    r,
                    multiple=mult,
                    percent=rate,
                    k=i,
                    integer=curve[i],
                    denominator=denominator,
                    guarantee=int(curve[i] > 0),
                )
                near(r["mean"], R(curve[i], denominator))
                COUNT["illustration cells"] += 1
        require(not rows, "unexpected illustration")

    for p, s in sources.items():
        for scope in SCOPES:
            for m in ("T", "P"):
                example((p, scope, "all", "", "", m), s.build(scope, contract=m))
        for y, n in s.sched.items():
            full = str(int(n == 3 * (365 + calendar.isleap(int(y)))))
            k = sum(s.docs[t].startswith(y) for t in s.full)
            for sub in ("only", "omit"):
                for m in ("T", "P"):
                    key = (p, y, full, str(n), str(k), sub, m)
                    if sub == "only" and k == 0:
                        (r,) = data["years"].pop(key)
                        eq(r, order="empty", reports=0)
                        continue
                    obj = s.build(
                        contract=m,
                        keep=lambda d, y=y, sub=sub: (d[:4] == y) == (sub == "only"),
                    )
                    check_paths(data, key, obj)
                    example((p, "triples", sub, y, full, m), obj)
        print("checked year splits", p, flush=True)
    require(not use and not any(data.values()), "extra year")
    bands(root, sources)


def audit(root):
    COUNT.clear()
    sources = solar_files()
    audit_fitted(root / "fitted")
    audit_demand(root / "demand")
    audit_solar(root / "solar", sources)
    audit_time(root / "chronology", sources)
    return dict(COUNT)
