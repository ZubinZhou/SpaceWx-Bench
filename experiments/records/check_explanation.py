"""Cross-check the later partitions and bound shared incomplete targets on fixed sets."""

from collections import defaultdict
import numpy as np
from ledger import frame, boards, actual
from records import FIRST, STOP, RATES, YEARS, parse, check, source_data, ISO, write
from mechanisms import capped
from fields import threshold
from independent import columns, read, compare


def bound(records, prices, scenario, reference):
    admissible = defaultdict(list)
    for u in records:
        if u.y is not None:
            continue
        v = u.first
        if u.day in scenario:
            if reference == "P":
                v = next((x for d, x in u.candidates if d not in scenario), u.em)
            else:
                v = u.old
        admissible[u.target].append((u.old, v))
    lower = upper = 0
    for t, pairs in admissible.items():
        knots = {prices.get(t, 0)}
        for x, y in pairs:
            knots.update((max(x, prices.get(t, 0)), max(y, prices.get(t, 0))))
        improvements = [
            2 * sum(abs(a - z) - abs(b - z) for a, b in pairs) for z in knots
        ]
        lower += min(improvements)
        upper += max(improvements)
    return lower, upper


def radius(records, where, cap, scenario):
    size = 0
    for u in records:
        if u.y is not None:
            continue
        n = 1 if scenario == "T" else cap
        opportunities = [v for dd, v in u.candidates] + [
            u.old if scenario == "insured" else u.em
        ]
        protected = next(
            (i for i, (d, v) in enumerate(u.candidates) if d not in where),
            len(u.candidates),
        )
        reachable = min(n, protected)
        size += max(abs(u.old - x) for x in opportunities[: reachable + 1])
    return 2 * size


def paths(rows, feedback, first, extra):
    uses = frame(rows, feedback, FIRST, STOP)
    masks = columns(first, "sets", "panel scope contract k")
    count = 0
    for r in read(extra, "path"):
        ref = masks["GB12", "main", "P", r["k"]]
        selected = {ISO(day) for day in ref["lost"].split("/") if day}
        outage = sorted((d.toordinal() for d in selected))
        lengths = defaultdict(int)
        for i, num in enumerate(outage):
            lengths[num - i] += 1
        contributions = {True: [], False: []}
        for u in uses:
            if u.y is None or u.day not in selected:
                continue
            choices = [v for d, v in u.candidates if d not in selected]
            contributions[not choices].append(
                abs((choices or [u.em])[0] - u.y) - abs(u.first - u.y)
            )
        compare(
            r,
            archive=len(contributions[False]),
            archive_damage=sum(contributions[False]),
            emergency=len(contributions[True]),
            emergency_damage=sum(contributions[True]),
            used=len(selected),
            max_run=max(lengths.values(), default=0),
            remaining=int(ref["gain2"]) // 2,
        )
        count += 1
    return count


def time_review(rows, feedback, root, output):
    boundaries = columns(root, "partitions", "scope test last_lead max_run contract")
    examples = columns(root, "same_loss", "scope last_lead")
    prices = defaultdict(int)
    for r in parse(source_data(["INDO.csv"])["INDO.csv"]):
        t = ISO(r["settlementDate"])
        prices[t] = max(prices[t], int(r["demand"]))
    calendar = frame(rows, feedback, FIRST, STOP)
    cert = []
    passed = 0
    for scope in ["main", *map(str, YEARS), *("omit" + str(y) for y in YEARS)]:
        cohort = [
            u
            for u in calendar
            if scope in ("main", str(u.day.year))
            or (scope.startswith("omit") and int(scope[4:]) != u.day.year)
        ]
        for h in range(2, 14):
            records = [u for u in cohort if u.h <= h]
            control = boards(records, (13,))[13]
            where = set(control.ids)
            n = len(where)
            terms = {"P": control.permanent, "T": control.transient.sum(1)[:, None]}
            if h == 13:
                ins = control.permanent.copy()
                index = {d: i for i, d in enumerate(control.ids)}
                for u in records:
                    if u.y is None or not all(day in where for day, v in u.candidates):
                        continue
                    # Replace the last switch only if its triggering prefix is possible.
                    idx = index[u.day]
                    ins[idx, len(u.candidates) - 1] += 2 * (
                        abs(u.old - u.y) - abs(u.em - u.y)
                    )
                terms["insured"] = ins
            for service, c in terms.items():
                settings = [("insured_depth", 14 - h)] if service != "insured" else []
                if h == 13:
                    settings += [("cap", b) for b in range(1, 14)]
                for key, b in settings:
                    tag = "none" if b == 13 else str(b)
                    target = boundaries[scope, key, str(h), tag, service]
                    if b == 13:
                        from outages import solve

                        curve = solve(c).damage
                    else:
                        curve = capped(c, b)
                    compare(
                        target,
                        files=n,
                        scheduled=len(records),
                        uses=control.count,
                        nominal2=control.gain,
                        first=threshold(control.gain, curve),
                        radius2=radius(records, where, b, service),
                        **{
                            "p" + str(k): control.gain - curve[n * k // 100]
                            for k in RATES
                        },
                    )
                    passed += 1
                    if b == 2 and service == "P":
                        witness = examples[scope, str(h)]
                        switched = {ISO(x) for x in witness["dates"].split("/") if x}
                        lost = np.array([int(d in switched) for d in control.ids])
                        check(
                            len(switched) <= n // 10
                            and set(switched) <= where
                            and int((lost[2:] * lost[1:-1] * lost[:-2]).sum()) == 0,
                            "bounded run length",
                        )
                        gt = -actual(records, switched, contract="T")
                        gp = -actual(records, switched, contract="P")
                        low = control.gain - capped(terms["T"], 2)[n // 10]
                        emergency = sum(
                            all(d in switched for d, v in u.candidates) for u in records
                        )
                        check(
                            gp == control.gain - curve[n // 10] and gt >= low,
                            "paired bounds",
                        )
                        compare(
                            witness,
                            n=n,
                            scored=control.count,
                            scheduled=len(records),
                            k=n // 10,
                            chosen=len(switched),
                            T_low2=low,
                            T_here2=gt,
                            P_here2=gp,
                            exits=emergency,
                            P_radius2=radius(records, where, 2, "P"),
                            T_radius2=radius(records, where, 2, "T"),
                        )
                        out = dict(
                            scope=scope,
                            last_lead=h,
                            scheduled=len(records),
                            T2=gt,
                            P2=gp,
                        )
                        for code, observed in [("T", gt), ("P", gp)]:
                            for txt, limits in [
                                ("nonnegative", {}),
                                ("partial", prices),
                            ]:
                                a, z = bound(records, limits, switched, code)
                                out[code + "_" + txt + "_lo2"] = observed + a
                                out[code + "_" + txt + "_hi2"] = observed + z
                        cert.append(out)
    check(passed == len(boundaries) and len(cert) == len(examples), "coverage")
    write(output / "unknown_peaks.csv", cert)
    return dict(time_rows=passed, common_sets=len(cert))
