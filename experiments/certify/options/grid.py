from support import *
from tasks import Problem, contrast
from guarantees import compile_scores, opt
from fractions import Fraction as F
from itertools import permutations
from functools import lru_cache


def grid(out):
    out.mkdir()
    table = []
    summary = []
    gates = []
    orig = read(cert / "shared/protocols.csv")
    for rate in (5, 1, 10):
        negatives = {t.period: scoring(t, True)[1] for t in kp(rate=rate)}
        for join, first in [(0, False), (0, True), (7, False), (7, True)]:
            for key in ("U", "Uplus"):
                common = None
                shrunk = True
                extra = True
                for t in kp(rate=rate, join=join, first=first):
                    units = objective(t.units, negatives[t.period], t, key)
                    rows = pairs(t, units, player(t, True), key, structured=True)
                    for r in rows:
                        r.update(rule=t.rule)
                    if t.rule == "continuous-any-5":
                        ref = [
                            x
                            for x in orig
                            if x["period"] == t.period
                            and x["chain"] == "1"
                            and x["key"] == key
                        ]

                        def fields(x):
                            return (
                                x["a"],
                                x["b"],
                                int(x["low"]),
                                int(x["high"]),
                                int(x["independent"]),
                            )

                        assert len(ref) == 15 and set(map(fields, ref)) == set(
                            map(fields, rows)
                        )
                    table += rows
                    ind, seg, exact = [
                        roster(t.names, rows, k)
                        for k in ("independent", "segment", "low")
                    ]
                    newly = {
                        (r["a"], r["b"])
                        for r in rows
                        if r["independent"] <= 0 and r["low"] >= 12
                    }
                    common = newly if common is None else common & newly
                    shrunk &= len(ind.split()) > len(exact.split())
                    extra &= len(seg.split()) > len(exact.split())
                    summary.append(
                        dict(
                            rule=t.rule,
                            key=key,
                            period=t.period,
                            ind=ind,
                            segment=seg,
                            shared=exact,
                            equal=sum(r["low"] == r["segment"] for r in rows),
                            added_strict=sum(
                                r["segment"] <= 0 < r["low"] for r in rows
                            ),
                        )
                    )
                gates.append(
                    dict(
                        rule=t.rule,
                        key=key,
                        shrink_both=int(shrunk),
                        pass_both=int(shrunk and bool(common)),
                        common=" ".join(sorted(a + ">" + b for a, b in common)),
                        extra_both=int(extra),
                    )
                )
            print(t.rule, flush=True)
    assert len(table) == 720
    save(out / "grid.csv", table)
    save(out / "summary.csv", summary)
    save(out / "gates.csv", gates)
    print(
        "Both windows / full gate / segment equality",
        sum(r["shrink_both"] for r in gates),
        sum(r["pass_both"] for r in gates),
        sum(r["equal"] for r in summary),
        flush=True,
    )


def parametric(t, proof):
    # x=c/(1+c) in [0,1]. For each direction both endpoint constraints
    # and the interior must be feasible. Cut at exact rational ties.
    hits, neg = scoring(t, True)
    h = compile_scores(t, hits)
    f = compile_scores(t, neg)
    play = player(t, True)

    @lru_cache(None)
    def problem(a, x):
        p, q = x.numerator, x.denominator - x.numerator
        keys = h[a].terms.keys() | f[a].terms.keys()
        return Problem(
            t.files,
            p * h[a].gain + q * f[a].gain,
            {k: p * h[a].terms.get(k, 0) + q * f[a].terms.get(k, 0) for k in keys},
        )

    @lru_cache(None)
    def solo(a, x, hi):
        return opt(t, problem(a, x), hi)

    @lru_cache(None)
    def oracle(mode, a, b, x):
        if mode == "shared":
            val, ia = opt(t, contrast(problem(a, x), problem(b, x)))
            ib = ia
        else:
            va, ia = solo(a, x, False)
            vb, ib = solo(b, x, True)
            val = va - vb
        dh, _, df = map(
            int, play(ia)[:, t.names.index(a)] - play(ib)[:, t.names.index(b)]
        )
        assert val == dh * x.numerator - df * (x.denominator - x.numerator)
        proof.append(
            dict(
                period=t.period,
                mode=mode,
                a=a,
                b=b,
                x=str(x),
                deltaH=dh,
                deltaF=df,
                scaled_value=val,
                ids_a=" ".join(map(str, ia)),
                ids_b=" ".join(map(str, ib)),
            )
        )
        return val, dh, df

    def interval(mode, a, b):
        lo, hi = F(0), F(1)
        for _ in range(200):
            if lo >= hi:
                return None
            for x in (lo, hi):
                val, dh, df = oracle(mode, a, b, x)
                if val < 0:
                    slope = dh + df
                    if slope == 0:
                        return None
                    cut = F(df, slope)
                    if slope > 0:
                        assert cut > lo
                        lo = cut
                    else:
                        assert cut < hi
                        hi = cut
                    break
            else:
                # A line touching zero in the open interval must be identically zero.
                if oracle(mode, a, b, (lo + hi) / 2)[0] <= 0:
                    return None
                return lo, hi
        raise RuntimeError("cut limit")

    result = {}
    for m in ["independent", "shared"]:
        for a, b in permutations(t.names, 2):
            result[t.period, m, a, b] = interval(m, a, b)
    return result


def hours(x):
    return "inf" if x == 1 else str(x / (1 - x))


def costs(out):
    proof = []
    intervals = {}
    for t in kp():
        intervals.update(parametric(t, proof))
    save(out / "constraints.csv", proof)
    save(
        out / "regions.csv",
        [
            dict(
                period=y,
                mode=m,
                a=a,
                b=b,
                lower=hours(v[0]) if v else "",
                upper=hours(v[1]) if v else "",
            )
            for (y, m, a, b), v in intervals.items()
        ],
    )
    points = sorted({x for v in intervals.values() if v for x in v} | {F(0), F(1)})

    def roster_at(x):
        return tuple(
            " ".join(
                sorted(
                    set(t.names)
                    - {
                        b
                        for (yy, mm, a, b), v in intervals.items()
                        if y == yy and m == mm and v and v[0] < x < v[1]
                    }
                )
            )
            for y in ("2025", "2026")
            for m in ("independent", "shared")
        )

    sections = []
    for l, r in zip(points, points[1:]):
        if l:
            sections.append((l, l, roster_at(l)))
        sections.append((l, r, roster_at((l + r) / 2)))

    def describe(names):
        return dict(zip(["ind25", "shared25", "ind26", "shared26"], names))

    save(
        out / "rosters.csv",
        [dict(left=hours(l), right=hours(r), **describe(x)) for l, r, x in sections],
    )
    save(
        out / "cost_grid.csv",
        [
            dict(c=c, **describe(roster_at(F(c, c + 1))))
            for c in [24, 36, 42, 48, 54, 72, 96]
        ],
    )
    target = roster_at(F(48, 49))
    (i,) = [
        i
        for i, (l, r, x) in enumerate(sections)
        if l < F(48, 49) < r or l == r == F(48, 49)
    ]
    j = i
    while i and sections[i - 1][2] == target:
        i -= 1
    while j + 1 < len(sections) and sections[j + 1][2] == target:
        j += 1
    print(
        "constant names",
        [(hours(a), hours(b)) for a, b, _ in (sections[i], sections[j])],
        target,
    )
    for y, (a, b) in zip(["2025", "2026"], [target[:2], target[2:]]):
        (row,) = [
            r
            for r in read(out / "summary.csv")
            if r["period"] == y and r["rule"] == "continuous-any-5" and r["key"] == "U"
        ]
        assert (a, b) == (row["ind"], row["shared"])
    assert all(
        x["scaled_value"]
        == x["deltaH"] * F(x["x"]).numerator
        - x["deltaF"] * (F(x["x"]).denominator - F(x["x"]).numerator)
        for x in proof
    )


if __name__ == "__main__":
    out = Path(sys.argv[1])
    grid(out)
    costs(out)
