"""Reconstruct contract responses from the raw numerical series and a second DP."""

from collections import Counter, defaultdict
from fractions import Fraction
from datetime import date
import numpy as np
from independent import (
    A,
    GRID,
    DENSE,
    FEW,
    ok,
    read,
    compare,
    columns,
    loss_arrays,
    complete_paths,
    erode,
    independent,
    first,
    block,
    reference,
    unlinked,
)


def keyed(f, key):
    index = defaultdict(list)
    for r in f:
        index[tuple(r[k] for k in key.split())].append(r)
    return index


def frames(data, leads):
    idx, all_uses = data.part(leads=leads)
    yield "main", (idx, all_uses), None
    for tag in ("older", "seasonal"):
        alt, stats = complete_paths(all_uses, tag)
        yield tag, (idx, alt), stats
    yield "transition", data.part(min(data.starts), A, leads), None
    for yr in range(2022, 2026):
        yield str(yr), data.part(date(yr, 1, 1), date(yr + 1, 1, 1), leads), None
        yield "omit" + str(yr), data.part(leads=leads, omit=yr), None
    yield "complete", data.part(leads=leads, complete=True), None
    yield (
        "alternative",
        (idx, [(d, t, h, v, data.reserve[t], y) for d, t, h, v, e, y in all_uses]),
        None,
    )


def uncertainty(facts, contract, measured):
    missing = defaultdict(list)
    radius = 0
    for d, t, h, path, e, y in facts:
        if y is not None:
            continue
        f = path[0][1] if path else e
        old = next((v for day, v in path if day < d), e)
        missing[t].append((old, f))
        v = [e, *[p for day, p in path]]
        radius += (
            abs(old - f)
            if contract == "T"
            else (
                max(v) - min(v)
                if contract == "shared"
                else max(max(v) - old, old - min(v))
            )
        )
    vals = dict(
        gap_days=len(missing),
        unverified=sum(map(len, missing.values())),
        radius2=radius * 2,
    )
    for tag, limit in (("", {}), ("partial_", measured)):
        lo = hi = 0
        for t, z in missing.items():
            y0 = limit.get(t, 0)

            def value(y, z=z):
                return sum(abs(a - y) - abs(b - y) for a, b in z) * 2

            v = [value(y0)] + [value(max(v, y0)) for pair in z for v in pair]
            lo += min(v)
            hi += max(v)
        vals[tag + "min" + ("" if tag else "_gain") + "2"] = lo
        vals[tag + "max" + ("" if tag else "_gain") + "2"] = hi
    return vals


def registry(root):
    plain = ("stress", "missing")
    group = ("coefficients", "curves", "sets", "grid")
    k = "panel scope contract"
    return {
        **{f: columns(root, f, k) for f in plain},
        **{f: keyed(read(root, f), k) for f in group},
        "comp": columns(root, "completions", "panel fill"),
        "summary": columns(root, "comparisons", "panel scope"),
    }


def check_fields(folder, name, ids, meta, vec):
    monthly = [str(d)[:7] for d in ids]
    bins = dict(
        month=monthly, month_key=list(zip(monthly, meta)), lead_only=[""] * len(ids)
    )
    bins["week"] = [tuple(d.isocalendar())[:2] for d in ids]
    orig = erode(vec.sum(1))
    total = int(vec.sum())
    curves = {label: unlinked(vec, keys) for label, keys in bins.items()}
    for label in ("target_lead", "date", "release", "positive_totals"):
        curves[label] = orig
    fs = [r for r in read(folder, "field_curves") if r["panel"] == name]
    ok(len(fs) == len(ids) + 1, name)
    for label, c in curves.items():
        ok([int(v[label]) for v in fs] == [total - q for q in c], (name, label))
    stats = [r for r in read(folder, "fields") if r["panel"] == name]
    for r in stats:
        s = r["summary"]
        curve = curves[s]
        compare(
            r,
            gain2=total,
            first=first(curve, total),
            exact_first=first(orig, total),
            days_earlier=first(orig, total) - first(curve, total),
            differing_k=sum(a != b for a, b in zip(curve, orig)),
            files=len(ids),
            max_distance=Fraction(
                max(a - b for a, b in zip(curve, orig)), 2 * int(r["uses"])
            ),
        )
        if s in bins:
            counter = Counter(bins[s])
            compare(
                r, records=len(counter), single=sum(v == 1 for v in counter.values())
            )
    for r in read(folder, "field_grid"):
        if r["panel"] == name:
            k = len(ids) * int(r["percent"]) // 100
            value = total - curves[r["summary"]][k]
            compare(
                r,
                k=k,
                gain2=value,
                changes_decision=int((value > 0) != (total > orig[k])),
            )
    return len(fs) * len(curves)


def check_calendar(main, head, scope, ids, facts):
    entries = [
        r for r in read(main, "calendar") if (r["panel"], r["scope"]) == (head, scope)
    ]
    for r in entries:
        lead = r["lead"]
        when = r["issuance"]
        chosen = [
            (d, w, u)
            for d, t, h, w, e, u in facts
            if lead in ("all", str(h))
            and when in ("all", ("weekday" if d.weekday() < 5 else "weekend"))
        ]
        keep = [path for d, path, y in chosen if len(path) >= 2 and path[0][0] == d]
        compare(
            r,
            scheduled=len(chosen),
            scored=sum(y is not None for d, w, y in chosen),
            no_batch=sum(not w or w[0][0] != d for d, w, y in chosen),
            no_prior=sum(not any(dd < d for dd, p in w) for d, w, y in chosen),
            paired=len(keep),
            unchanged=sum(x[0][1] == x[1][1] for x in keep),
        )


def path_damage(terms, days, chosen):
    used = set(chosen)
    s = 0
    for end, dd in enumerate(days):
        if dd in used:
            for i, v in enumerate(terms[end]):
                if i > end or days[end - i] not in used:
                    break
                s += int(v)
    return s


def recover(main, data):
    info = registry(main)
    results = Counter()
    for name, leads in [("GB12", DENSE), ("GB3", FEW)]:
        for scope, (ids, facts), changes in frames(data, leads):
            uses, old, now, row, c = loss_arrays(ids, facts)
            g = old - now
            n = len(ids)
            single = row.sum(1)
            if scope == "main":
                main_c = c
                results["metadata_entries"] += check_fields(
                    main, name, ids, [data.emergency[d] for d in ids], row
                )
            if scope in ("main", "transition", "2022", "2023", "2024", "2025"):
                check_calendar(main, name, scope, ids, facts)
            variants = {"P": c}
            if changes is None:
                variants["T"] = single[:, None]
                variants["shared"] = loss_arrays(ids, facts, shared=True)[4]
            answers = {}
            for service, terms in variants.items():
                idx = (name, scope, service)
                if service != "T":
                    lines = info["coefficients"][idx]
                    ok([r["end"] for r in lines] == list(map(str, ids)), (idx, "keys"))
                    matrix = np.array(
                        [[int(v["r" + str(j)]) for j in range(1, 14)] for v in lines]
                    )
                    ok(np.array_equal(terms, matrix), (idx, "coefficient"))
                    results["increments"] += terms.size
                cost = reference(terms)
                run = block(terms)
                answers[service] = cost
                traces = info["curves"][idx]
                ok(
                    [int(t["damage2"]) for t in traces] == cost
                    and [int(t["block2"]) for t in traces] == run,
                    (idx, "curve"),
                )
                results["stress_entries"] += len(cost)
                compare(
                    info["stress"][idx],
                    batches=n,
                    scheduled=len(facts),
                    scored=uses,
                    initial2=g,
                    new=Fraction(now, 2 * uses),
                    prior=Fraction(old, 2 * uses),
                    first=first(cost, g),
                    first_run=first(run, g),
                )
                miss = uncertainty(facts, service, data.minimum)
                compare(
                    info["missing"][idx],
                    **miss,
                    first_not_safe=first(cost, g - miss["radius2"]),
                    first_sure=first(cost, g + miss["radius2"]),
                )
                for p, v in zip(GRID, info["grid"][idx], strict=True):
                    k = p * n // 100
                    compare(
                        v,
                        percent=p,
                        k=k,
                        remaining2=g - cost[k],
                        mean=Fraction(g - cost[k], 2 * uses),
                        block=Fraction(g - run[k], 2 * uses),
                        iid=(g - independent(terms, p)) / (2 * uses),
                        lower=Fraction(g - cost[k] - miss["radius2"], 2 * len(facts)),
                        upper=Fraction(g - cost[k] + miss["radius2"], 2 * len(facts)),
                    )
                for w in info["sets"][idx]:
                    lost = [date.fromisoformat(s) for s in w["lost"].split("/") if s]
                    k = int(w["k"])
                    ok(
                        len(lost) == len(set(lost)) <= k and set(lost) <= set(ids),
                        "mask",
                    )
                    change = path_damage(terms, ids, lost)
                    compare(w, used=len(lost), gain2=g - change)
                    ok(cost[k] == change, (idx, "loss set"))
                    results["stress_sets"] += 1
                results["stress_curves"] += 1
            cp = answers["P"]
            if scope == "main":
                original = cp
            if changes is None:
                ct = answers["T"]
                compare(
                    info["summary"][name, scope],
                    files=n,
                    uses=uses,
                    nominal=Fraction(g, 2 * uses),
                    P=first(cp, g),
                    T=first(ct, g),
                    shared=first(answers["shared"], g),
                    same_singles=int(np.array_equal(c[:, 0], single)),
                    k_different=sum((x < g) != (y < g) for x, y in zip(cp, ct)),
                    coarse=sum(
                        (cp[k] < g) != (ct[k] < g) for k in (p * n // 100 for p in GRID)
                    ),
                )
            else:
                delta = main_c - c
                ok(not delta[:, 0].any(), "changed singles")
                compare(
                    info["comp"][name, scope],
                    reached=changes[0],
                    paired=changes[1],
                    changed_values=changes[2],
                    all_pairs=n * (n - 1) // 2,
                    diff_pairs=int((delta[:, 1] != 0).sum()),
                    largest_pair_delta2=int(np.abs(delta[:, 1]).max()),
                    first=first(cp, g),
                    actual_first=first(original, g),
                    changed_budgets=sum(
                        (a < g) != (b < g) for a, b in zip(cp, original)
                    ),
                )
    return results
