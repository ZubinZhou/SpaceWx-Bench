"""Recreate all comparison tables on the frozen services."""

import sys
from pathlib import Path
from itertools import combinations
from collections import defaultdict
from time import perf_counter
from tasks import load, kp, write, need, total, contrast, curve
from guarantees import opt, solve, shortlist
from greedy import greedy
from summarize import summarize, crossings, flare_changes
from tradeoff import scale


def utilities(t, bonus):
    ev = t.events
    for a, b in combinations(t.names, 2):
        h, s, f = [
            contrast(ev.obj[a][k], ev.obj[b][k]) for k in ["all", "strong", "false"]
        ]
        p = contrast(scale(total(t, [h, scale(s, bonus)]), 48), f)
        if p.gain < 0:
            a, b = b, a
            h, s, f, p = [scale(x, -1) for x in [h, s, f, p]]
        bound = 48 * (opt(t, h)[0] + bonus * opt(t, s)[0]) - opt(t, f, True)[0]
        (lo, ids), (hi, other) = [opt(t, p, k) for k in (False, True)]
        need(bound <= lo <= p.gain <= hi, "utility")
        row = dict(
            period=t.period,
            rule=f"utility-{bonus}",
            a=a,
            b=b,
            den=48,
            intact=p.gain,
            separate=bound,
            best=bound,
            low=lo,
            high=hi,
        )
        for tag, wit, v in [
            ("full", (), p.gain),
            ("low", ids, lo),
            ("high", other, hi),
        ]:
            r = ev.replay(wit)
            row[tag + "_ids"] = " ".join(map(str, wit))
            for key in ["all", "strong", "false"]:
                for label, name in zip("ab", [a, b]):
                    row[tag + "_" + key + "_" + label] = r[name][key]

            def score(n):
                return (r[n]["all"] + bonus * r[n]["strong"]) * 48 - r[n]["false"]

            need(v == score(a) - score(b), "utility replay")
        yield row


def omit(t):
    e = t.events
    groups = []
    for i, g in enumerate(e.groups):
        if not i or g[0] - e.groups[i - 1][-1] > 8:
            groups.append([])
        groups[-1].append(i)
    for a, b in [("residual", "tree"), ("residual", "linear")]:
        ref = opt(t, contrast(e.obj[a]["all"], e.obj[b]["all"]))[0]
        for skip in groups:
            banned = {e.names[i] for i in skip}
            p = total(
                t,
                [contrast(x[a], x[b]) for i, x in enumerate(e.terms) if i not in skip],
            )
            low, ids = opt(t, p)
            actual = t.direct(ids)
            need(
                low == len(actual[a][2] - banned) - len(actual[b][2] - banned),
                "omit replay",
            )
            yield dict(
                period=t.period,
                a=a,
                b=b,
                start=e.names[skip[0]],
                omit=" ".join(sorted(banned)),
                reference=ref,
                intact=p.gain,
                low=low,
                ids=" ".join(map(str, ids)),
            )


def trace(t, rows, out):
    e = t.events
    for r in rows:
        a, b = r["a"], r["b"]
        p = contrast(e.obj[a]["all"], e.obj[b]["all"])
        for k, (v, wit) in curve(t, p).items():
            g, ids = greedy(t, p, k)
            u = t.direct(ids)
            need(v <= g == u[a][0] - u[b][0], "greedy")
            out["budgets"].append(
                dict(
                    period=t.period,
                    a=a,
                    b=b,
                    cap=k,
                    exact=v,
                    greedy=g,
                    exact_ids=" ".join(map(str, wit)),
                    greedy_ids=" ".join(map(str, ids)),
                )
            )
        # Smallest budget achieving the full-budget minimum.
        ids = next(w for v, w in curve(t, p).values() if v == r["low"])
        for name in (a, b):
            h = e.replay(())[name]["leads"]
            z = e.replay(ids)[name]["leads"]
            for j, label in enumerate(e.names):
                if e.peak[j] >= 21 or h.get(label) != z.get(label):
                    out["events"].append(
                        dict(
                            period=t.period,
                            a=a,
                            b=b,
                            model=name,
                            start=label,
                            peak_thirds=e.peak[j],
                            full_lead=h.get(label),
                            low_lead=z.get(label),
                            ids=" ".join(map(str, ids)),
                        )
                    )


def run(path):
    path.mkdir(parents=True)
    tables = defaultdict(list)
    timings = []
    for name, fn in load.items():
        start = perf_counter()
        for t in fn():
            dt = dict(task=name, period=t.period, input=perf_counter() - start)
            rows = solve(t, times=dt)
            tables["pairs"].extend(rows)
            tables["candidates"].extend(shortlist(t, rows))
            timings.append(dt)
            if name == "D5":
                tables["daily"] = list(tables["daily"]) + list(flare_changes(t, rows))
            if name == "KP":
                trace(t, rows, tables)
                tables["omissions"].extend(omit(t))
                for b in (0, 1):
                    u = list(utilities(t, b))
                    tables["utility"].extend(u)
                    tables["candidates"].extend(shortlist(t, u))
            print(
                name,
                t.period,
                len(rows),
                sum(x["best"] > 0 for x in rows),
                sum(x["low"] > 0 for x in rows),
                flush=True,
            )
            start = perf_counter()
    for rate, join, first in [
        (5, 0, True),
        (5, 7, False),
        (5, 7, True),
        (1, 0, False),
        (10, 0, False),
    ]:
        for t in kp(rate=rate, join=join, first=first):
            rows = solve(t, verify=False)
            tables["sensitivity"].extend(rows)
            tables["candidates"].extend(shortlist(t, rows))
    tables["overview"] = list(summarize(tables))
    tables["crossings"] = list(crossings(tables["budgets"]))
    for k, rows in tables.items():
        write(path / (k + ".csv"), rows)
    write(path / "timing.csv", timings)


if __name__ == "__main__":
    run(Path(sys.argv[1]))
