"""How much information do realistic loss summaries retain?"""

from collections import Counter, defaultdict
from records import ISO, DAY, PANELS, RATES, check, source_data, parse, rounded
from outages import additive, worst_association


def threshold(gain, damage):
    check(
        damage[0] == 0 and all(a <= b for a, b in zip(damage, damage[1:])),
        "monotone envelope",
    )
    return next((i for i, v in enumerate(damage) if v >= gain), None)


def field_test(name, ids, vec, reading, keys, inferred, count):
    n = len(ids)
    check(
        n == len(vec) == len(reading) == len(keys) == len(inferred) == len(set(keys))
        and ids == inferred,
        "file recovery",
    )
    check(len(set(ids)) == n, "one selected issue per date")
    monthly = [str(d)[:7] for d in ids]
    weekly = [d.isocalendar()[:2] for d in ids]
    summaries = {
        "lead_only": [1] * n,
        "month": monthly,
        "week": weekly,
        "month_key": list(zip(monthly, reading)),
        "date": ids,
        "target_lead": inferred,
        "release": keys,
        "positive_totals": None,
    }
    loss = [sum(map(int, row)) for row in vec]
    exact = additive(loss)
    gain = sum(loss)
    ref = threshold(gain, exact)
    check(ref is not None, "switch at total failure")
    detail = []
    grid = []
    curves = {}
    for label, key in summaries.items():
        if key is not None:
            groups = Counter(key)
            curve = worst_association(vec, key)
            single = sum(v == 1 for v in groups.values())
        else:
            groups = None
            # Here only an unlabelled sorted list and the original gain are needed.
            positive = sorted((c for c in loss if c > 0), reverse=True)
            curve = additive(positive + [0] * (n - len(positive)))
            single = None
        check(
            len(curve) == n + 1 and all(v >= w for v, w in zip(curve, exact)),
            "relaxation",
        )
        if label in ("date", "target_lead", "release", "positive_totals"):
            check(curve == exact, "sufficient key")
        curves[label] = curve
        erased = threshold(gain, curve)
        gap = max(a - b for a, b in zip(curve, exact))
        detail.append(
            dict(
                panel=name,
                summary=label,
                files=n,
                uses=count,
                gain2=gain,
                records=len(groups) if groups is not None else len(positive),
                single=single,
                start=rounded(gain, 2 * count),
                first=erased,
                exact_first=ref,
                days_earlier=ref - erased,
                unresolved_files=n - single if single is not None else None,
                differing_k=sum(u != v for u, v in zip(curve, exact)),
                max_distance=rounded(gap, 2 * count),
            )
        )
        for p in RATES:
            k = n * p // 100
            grid.append(
                dict(
                    panel=name,
                    summary=label,
                    percent=p,
                    k=k,
                    gain2=gain - curve[k],
                    gain=rounded(gain - curve[k], 2 * count),
                    changes_decision=int((gain > curve[k]) != (gain > exact[k])),
                )
            )
    return (
        detail,
        grid,
        [
            dict(
                panel=name,
                k=i,
                **{flag: gain - steps[i] for flag, steps in curves.items()},
            )
            for i in range(n + 1)
        ],
    )


def solar():
    raw = source_data([p + "-base.csv" for p in PANELS] + ["target.csv"])
    truth = {
        r["day"]: 2 * int(r["flux"]) for r in parse(raw["target.csv"]) if r["flux"]
    }
    for p in PANELS:
        eligible = defaultdict(list)
        for r in parse(raw[p + "-base.csv"]):
            if r["active"] == "1" and r["target"] in truth:
                eligible[ISO(r["day"])].append(r)
        ids = []
        inferred = []
        keys = []
        reading = []
        v = []
        for d, a in sorted(eligible.items()):
            if len(a) != 3:
                continue
            rows = sorted(a, key=lambda r: int(r["step"]))
            check(
                [r["step"] for r in rows] == ["1", "2", "3"]
                and len({(r["forecast"], r["x"]) for r in rows}) == 1
                and all(r["observation"] == r["forecast"] != "" for r in rows),
                "solar triple",
            )
            rebuilt = {
                ISO(r["target"]) - (int(r["step"]) - int(p.startswith("B"))) * DAY
                for r in rows
            }
            check(rebuilt == {d}, "target and lead")
            ids.append(d)
            keys.append(rows[0]["forecast"])
            reading.append(rows[0]["x"])
            inferred.append(rebuilt.pop())
            v.append(
                [
                    abs(int(r["x"]) - truth[r["target"]])
                    - abs(int(r["direction"]) - truth[r["target"]])
                    for r in rows
                ]
            )
        yield field_test(p, ids, v, reading, keys, inferred, 3 * len(v))


def gb(label, uses, b):
    key = {r.day: r.key for r in uses}
    dates = {r.day: r.target - DAY * r.h for r in uses}
    check(
        all(dates[r.day] == r.day == r.target - DAY * r.h for r in uses),
        "GB lead lookup",
    )
    return field_test(
        label,
        list(b.ids),
        b.transient,
        [key[d] for d in b.ids],
        [str(d) for d in b.ids],
        [dates[d] for d in b.ids],
        b.count,
    )
