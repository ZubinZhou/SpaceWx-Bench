"""Derived tables. A zero margin never removes a candidate."""

from itertools import groupby
from tasks import contrast, curve
from guarantees import compile_scores


def summarize(tables):
    for key in ("pairs", "sensitivity", "utility"):
        for (_, period, rule), rs in groupby(
            tables[key], lambda r: (r.get("task", "KP"), r["period"], r["rule"])
        ):
            rows = list(rs)
            task = rows[0].get("task", "KP")
            c = [
                x
                for x in tables["candidates"]
                if (x["task"], x["period"], x["rule"]) == (task, period, rule)
            ]
            yield dict(
                task=task,
                period=period,
                rule=rule,
                pairs=len(rows),
                intact_ties=sum(x["intact"] == 0 for x in rows),
                separate=sum(x["separate"] > 0 for x in rows),
                best=sum(x["best"] > 0 for x in rows),
                exact=sum(x["low"] > 0 for x in rows),
                zero_min=sum(x["low"] == 0 for x in rows),
                both_signs=sum(x["low"] < 0 < x["high"] for x in rows),
                keep_best=" ".join(x["model"] for x in c if x["keep_best"]),
                keep_exact=" ".join(x["model"] for x in c if x["keep_low"]),
                minimax=" ".join(x["model"] for x in c if x["minimax"]),
                regret=min(x["regret"] for x in c) / c[0]["den"],
            )


def crossings(budgets):
    for (period, a, b), rs in groupby(budgets, lambda r: (r["period"], r["a"], r["b"])):
        rows = list(rs)
        r = dict(
            period=period,
            a=a,
            b=b,
            max_error=max(x["greedy"] - x["exact"] for x in rows),
            misses=sum(x["greedy"] != x["exact"] for x in rows),
        )
        for s in ("exact", "greedy"):
            for k, v in [("nonwin", 0), ("loss", -1)]:
                r[s + "_" + k] = next((x["cap"] for x in rows if x[s] <= v), None)
        yield r


def flare_changes(t, rows):
    p = compile_scores(t, t.units)
    for r in rows:
        a, b = r["a"], r["b"]
        v = curve(t, contrast(p[a], p[b]))
        for kind, cut in [("nonwin", 0), ("loss", -1)]:
            k = next((k for k, (z, _) in v.items() if z <= cut), None)
            rec = dict(
                period=t.period,
                a=a,
                b=b,
                intact=r["intact"],
                kind=kind,
                cap=k,
                ids=None,
                a_lost=None,
                b_lost=None,
                a_gained=None,
                b_gained=None,
            )
            if k is not None:
                z, ids = v[k]
                rec["ids"] = " ".join(map(str, ids))
                u, w = t.direct([]), t.direct(ids)
                if w[a][0] - w[b][0] != z:
                    raise ValueError("changed daily replay")
                for tag, n in [("a", a), ("b", b)]:
                    rec[tag + "_lost"] = " ".join(sorted(u[n][2] - w[n][2]))
                    rec[tag + "_gained"] = " ".join(sorted(w[n][2] - u[n][2]))
            yield rec
