"""Choose for later periods using earlier feedback. No later cost is returned."""

from protocol import (
    CLOCKS,
    DAY,
    FIRST,
    FULL,
    HOURS,
    US_NAMES,
    GB_NAMES,
    RATES,
    require,
    sha,
    csv_out,
    dump,
    write,
    old_tables,
    us_source,
    years,
    quarters,
    F,
    number,
)
from issued import cut, verify_us, gb_records, frame, prior, us_table


def objectives(leads):
    return ("ordinary", "pooled", "uniform", *(f"h{h}" for h in leads))


def choose(menu, leads, counts, scores):
    """The first optimizer in the original menu wins a tie."""
    require(tuple(scores) == menu, "candidate order")
    m = len(leads)
    criteria = {}
    for a, (default, total, by) in scores.items():
        criteria[a] = [F(default, sum(counts) or 1), F(total, sum(counts) or 1)]
        ratios = [F(q, c or 1) for q, c in zip(by, counts, strict=True)]
        criteria[a] += [min(ratios), *ratios]
    winners = {}
    for j, goal in enumerate(objectives(leads)):
        top = max(row[j] for row in criteria.values())
        tie = tuple(a for a, row in criteria.items() if row[j] == top)
        winners[goal] = tie[0]
        yield dict(
            goal=goal,
            pick="/".join([tie[0]] * m),
            tied="/".join(tie),
            objective=str(top),
        )
    yield dict(
        goal="portfolio",
        pick="/".join(winners[f"h{h}"] for h in leads),
        tied="",
        objective="",
    )


def by_rate(tables):
    """Reuse identical single-lead columns across the nested GB policies."""
    result = {p: {} for p in RATES}
    cache = {}
    for name, t in tables.items():
        lines = []
        for j, q in enumerate(t.objectives()):
            if j:
                key = (
                    t.g[:, j - 1].tobytes(),
                    b"" if t.states is None else t.states[:, :, j - 1].tobytes(),
                )
                if key not in cache:
                    cache[key] = (
                        t.solve(q)[0] if any(key[0]) or any(key[1]) else [0] * (t.n + 1)
                    )
                lines.append(cache[key])
            elif not t.g.any() and (t.states is None or not t.states.any()):
                lines.append([0] * (t.n + 1))
            else:
                lines.append(t.solve(q)[0])
        for pct in RATES:
            k = t.n * pct // 100
            result[pct][name] = (
                lines[0][0],
                lines[0][k],
                tuple(row[k] for row in lines[1:]),
            )
    return result


def log(scores, menu, leads, counts, meta):
    for a, (plain, value, by) in scores.items():
        yield (
            "validation",
            dict(
                **meta,
                method=a,
                counts="/".join(map(str, counts)),
                ordinary=plain,
                pooled=value,
                leads="/".join(map(str, by)),
            ),
        )
    for choice in choose(menu, leads, counts, scores):
        yield "picks", dict(**meta, **choice)


def us_plans(raw, docs, labels):
    old = {
        (r["clock"], r["feedback"], int(r["year"]), int(r["pct"])): r
        for r in raw["oldchoices"]
        if r["criterion"] == "ordinary"
    }
    for c in CLOCKS:
        for src in ("RSGA", "DSD"):
            for y in years(c):
                limit = cut(y)
                seen, truth = prior(docs[c], labels, c, src, y)
                latest = max((s for v, s in truth.values()), default="")
                require(
                    latest
                    < limit
                    < min(
                        d
                        for d, t in docs[c].items()
                        if any(r["target"][:4] == str(y) for r in t.values())
                    ),
                    "feedback clock",
                )
                if seen:
                    tables = {a: us_table(seen, truth, a) for a in US_NAMES}
                    scores = by_rate(tables)
                    files = tables["x"].n
                else:
                    scores = {
                        p: {a: (0, 0, (0, 0, 0)) for a in US_NAMES} for p in RATES
                    }
                    files = 0
                signature = sha(
                    "".join(
                        f"{d},{v},{s}\n" for d, (v, s) in sorted(truth.items())
                    ).encode()
                )
                for pct, row in scores.items():
                    k = files * pct // 100
                    r = old.pop((c, src, y, pct))
                    require(
                        (
                            r["cut"],
                            r["last"],
                            int(r["groups"]),
                            int(r["files"]),
                            int(r["k"]),
                        )
                        == (limit, latest, len(seen), files, k),
                        "US feedback changed",
                    )
                    best = max(row[a][0] for a in US_NAMES)
                    for a in US_NAMES:
                        expected = (
                            number(best - row[a][0], 3 * len(seen) * 10**10)
                            if seen
                            else ""
                        )
                        require(expected == r[a], ("US validation", a, expected, r[a]))
                    meta = dict(
                        domain="US",
                        clock=c,
                        source=src,
                        period=y,
                        at=limit,
                        last=latest,
                        feedback=signature,
                        reports=files,
                        percent=pct,
                        k=k,
                        contract="T",
                    )
                    for kind, out in log(row, US_NAMES, HOURS, (len(seen),) * 3, meta):
                        if out.get("goal") == "ordinary":
                            require(
                                out["pick"].split("/")[0] == r["selected"],
                                "old US selection",
                            )
                        yield kind, out
    require(not old, "US selection roster")


def gb_plans(offers, peaks):
    past, training = old_tables(["frozen/choices", "frozen/training"])
    prev = {(r["quarter"], int(r["percent"])): r for r in past}
    values = {(r["quarter"], int(r["percent"]), r["rule"]): r for r in training}
    for q, start, _ in quarters():
        limit = str(start) + "T00:00:00Z"
        f = frame(offers, peaks, FIRST, start - 20 * DAY, asof=limit)
        n = len(f.ids)
        require(
            f.last < limit and f.ids[-1] == str(start - 21 * DAY), "feedback cutoff"
        )
        for mode in ("T", "P"):
            tables = {a: f.board(mode, a) for a in GB_NAMES}
            for pct, row in by_rate(tables).items():
                k = n * pct // 100
                for a, (plain, total, by) in row.items():
                    r = values[q, pct, a]
                    require(
                        (
                            r["end"],
                            r["at"],
                            int(r["batches"]),
                            int(r["scored"]),
                            int(r["k"]),
                            int(r["ordinary"]),
                            int(r[mode]),
                        )
                        == (
                            f.ids[-1],
                            limit,
                            n,
                            sum(f.counts),
                            k,
                            f.ref - plain,
                            f.ref - total,
                        ),
                        ("GB validation", q, a, mode, pct),
                    )
                meta = dict(
                    domain="GB",
                    clock="18UTC",
                    source="INDO",
                    period=q,
                    at=limit,
                    last=f.last,
                    feedback=f.fingerprint,
                    reports=n,
                    percent=pct,
                    k=k,
                    contract=mode,
                )
                for kind, out in log(row, GB_NAMES, FULL, f.counts, meta):
                    goal = out.get("goal")
                    if goal in ("ordinary", "pooled"):
                        require(
                            out["pick"].split("/")[0]
                            == prev[q, pct]["ordinary" if goal == "ordinary" else mode],
                            "old GB selection",
                        )
                    yield kind, out


def plan(dest):
    raw = us_source()
    docs, labels = verify_us(raw)
    offers, peaks = gb_records()
    tables = {"validation": [], "picks": []}
    for generator in (us_plans(raw, docs, labels), gb_plans(offers, peaks)):
        for name, row in generator:
            tables[name].append(row)
    pins = {}
    for name, rows in tables.items():
        pins[name] = write(dest / (name + ".csv"), csv_out(rows))
    write(dest / "plans.json", dump(pins))
    return pins
