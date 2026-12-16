"""Recompute the disputed cells without NumPy. Work directly with the locked predictions."""

from collections import Counter, defaultdict
from datetime import date, timedelta
from records_io import check, fixed_data, leads, PANELS, SCOPES, RATES


def views(data, panel):
    """Independent join on issue days, with report identity and prior clocks checked."""
    outcomes = {r["day"]: 2 * int(r["flux"]) for r in data["target"] if r["flux"]}
    active = defaultdict(dict)
    count = Counter()
    ids = {}
    for r in data[panel]:
        step = int(r["step"])
        y = outcomes.get(r["target"])
        if y is not None:
            count[step] += 1
        if r["active"] == "0":
            check(r["direction"] == r["x"], "unavailable current offer")
            continue
        day = r["day"]
        check(
            ids.setdefault(day, r["forecast"]) == r["forecast"] == r["observation"],
            "dated report",
        )
        earlier = None
        if r["history"]:
            earlier = (date.fromisoformat(day) - timedelta(days=step)).isoformat()
            check(
                ids.setdefault(earlier, r["history"]) == r["history"],
                "prior chronology",
            )
        if y is None:
            continue
        check(step not in active[day], "repeated prediction")
        base = abs(int(r["x"]) - y)
        active[day][step] = (
            base - abs(int(r["direction"]) - y),
            base - abs(int(r["mid"]) - y),
            earlier,
        )
    check(len(set(ids.values())) == len(ids), "distinct reports")
    group = sorted(i for i in active if len(active[i]) == 3)
    yield "triples", group, active, {i: len(group) for i in (1, 2, 3)}
    yield "calendar", sorted(ids), active, count


def direct(rows, missing, perm):
    return sum(
        (m if perm and prev in missing else g)
        for day, g, m, prev in rows
        if day not in missing
    )


def damages(rows, ids):
    # Change in total gain for one missing report, with and without future effects.
    today = dict.fromkeys(ids, 0)
    later = today.copy()
    children = {}
    for i, g, m, prev in rows:
        today[i] += g
        if prev in later:
            later[prev] += g - m
            children.setdefault(prev, []).append((i, g - m))
    return today, {i: today[i] + later[i] for i in today}, children


def first_loss(base, weights):
    remaining = base
    for i, x in enumerate(sorted(weights.values(), reverse=True)):
        if remaining <= 0:
            return i
        remaining -= max(x, 0)
    if remaining <= 0:
        return len(weights)
    raise ValueError("no crossing")


def picks(weights):
    return sorted(
        (i for i in weights if weights[i] > 0), key=lambda i: (-weights[i], i)
    )


def path_damage(single, children, K, trace_at=None):
    """Independent optimum for ONE lead, starting from summed single-report changes.

    Each path visits a report before the future report that needs its reading.
    If both are absent, subtract the earlier effect on the later use. The
    single-report approximation included it although that later use is lost.
    """
    prev = set()
    for links in children.values():
        check(len(links) == 1 and links[0][0] not in prev, "single-lag paths")
        prev.add(links[0][0])
    impossible = -(10**12)
    kept = [0] * (K + 1)
    gone = [impossible] * (K + 1)
    steps = []
    for head in single:
        if head in prev:
            continue
        cur = head
        correction = 0
        while cur is not None:
            adjust = single[cur]
            a = [max(x, y) for x, y in zip(kept, gone)]
            b = [impossible] + [
                max(x, y - correction) + adjust for x, y in zip(kept[:-1], gone[:-1])
            ]
            if trace_at is not None:
                # Prefer a kept predecessor on ties.
                steps.append(
                    (
                        cur,
                        bytes(
                            (y > x) + 2 * (y - correction > x)
                            for x, y in zip(kept, gone)
                        ),
                    )
                )
            kept, gone = a, b
            cur, correction = children.get(cur, [(None, 0)])[0]
    check(not steps or len(steps) == len(single), "path coverage")
    best = [max(x, y) for x, y in zip(kept, gone)]
    chosen = set()
    if trace_at is not None:
        b = trace_at
        lost = gone[b] > kept[b]
        for cur, trace in reversed(steps):
            if lost:
                chosen.add(cur)
                b -= 1
            check(b >= 0, "budget")
            lost = bool(trace[b] & (2 if lost else 1))
        check(not lost, "initial state")
    return best, chosen


def solar(data, grid):
    """Check all published pooled scores, every T and S grid entry and key P optima."""
    curves = fixed_data(data)
    index = {(r["scope"], r["panel"], r["lead_h"], int(r["percent"])): r for r in grid}
    check(len(index) == len(grid) == 240, "complete grid")
    changes = defaultdict(list)
    witnesses = []
    states = 0
    for panel in PANELS:
        for scope, ids, active, count in views(data, panel):
            n = len(ids)
            allrows = [(i, g, m, j) for i in ids for g, m, j in active[i].values()]
            for step, lead in enumerate(leads(panel)):
                if step:
                    rows = [(i, *active[i][step]) for i in ids if step in active[i]]
                else:
                    rows = allrows
                base = direct(rows, set(), False)
                N = count[step] if step else sum(count.values())
                T, S, children = damages(rows, ids)
                orderT, orderS = picks(T), picks(S)
                t0 = first_loss(base, T)
                s0 = first_loss(base, S)
                published = curves[panel, scope]
                if not step:
                    check(len(published) == n + 1, "pooled length")
                    p0 = next(i for i, z in enumerate(published) if z[1] <= 0)
                else:
                    p0 = int(index[scope, panel, str(lead), 0]["first_nonpositive_P"])
                check(0 <= p0 <= n, "P threshold")
                # Verify all three recent US leads and the two disputed Belgian leads.
                rates = {
                    ("N24", 21): 10,
                    ("N24", 45): 10,
                    ("N24", 69): 10,
                    ("B13", 31): 5,
                    ("B13", 55): 5,
                }
                highlight = rates.get((panel, lead))
                if highlight:
                    pick = highlight * n // 100
                    opt, dates = path_damage(S, children, max(pick, p0), pick)
                    check(
                        next(i for i, z in enumerate(opt) if z >= base) == p0,
                        "chain threshold",
                    )
                    states += len(opt)
                    check(
                        direct(rows, dates, True) == base - opt[pick], "witness replay"
                    )
                for pct in RATES:
                    r = index[scope, panel, str(lead), pct]
                    k = n * pct // 100
                    p = int(r["P_total_half_sfu"])
                    t = base - sum(T[q] for q in orderT[:k])
                    s = base - sum(S[q] for q in orderS[:k])
                    check(
                        (
                            int(r["reports"]),
                            int(r["verified_uses"]),
                            int(r["max_losses"]),
                        )
                        == (n, N, k),
                        "roster",
                    )
                    if not step:
                        check((t, p, s) == published[k], "pooled signed gains")
                    if highlight and k < len(opt):
                        check(base - opt[k] == p, "chain optimum")
                    if pct == 0:
                        check(base == p, "no loss")
                    for kind, value, cross in (
                        ("T", t, t0),
                        ("P", p, p0),
                        ("S", s, s0),
                    ):
                        check(int(r[kind + "_total_half_sfu"]) == value, "total")
                        check(
                            r[kind + "_sfu"] == f"{value / (2 * N):.8f}", "normalized"
                        )
                        check(
                            int(r["first_nonpositive_" + kind]) == cross,
                            "first crossing",
                        )
                        check(
                            int(r["guarantee_" + kind])
                            == int(value > 0)
                            == int(k < cross),
                            "threshold",
                        )
                    for col, unlike in (
                        ("decision_changes", (t > 0) != (p > 0)),
                        ("approximation_disagrees", (s > 0) != (p > 0)),
                    ):
                        check(int(r[col]) == int(unlike), "decision")
                        if unlike:
                            changes[scope + "/" + col].append([panel, lead, pct])
                    if pct != highlight:
                        continue
                    if (t > 0) != (p > 0):
                        chosen = dates
                        selection = "P minimum"
                    elif (s > 0) != (p > 0):
                        chosen = set(orderS[:k])
                        selection = "largest positive singleton damages"
                    else:
                        continue
                    check(len(chosen) <= k, "witness outside budget")
                    real = direct(rows, chosen, True)
                    approx = base - sum(S[q] for q in chosen)
                    interaction = sum(
                        d for i in chosen for j, d in children.get(i, []) if j in chosen
                    )
                    check(approx + interaction == real >= p, "overlap accounting")
                    check(
                        (real == p if selection == "P minimum" else approx == s),
                        "witness selection",
                    )
                    pooled = direct(allrows, chosen, True)
                    check(pooled >= published[k][1], "pooled lower bound")
                    witnesses.append(
                        dict(
                            panel=panel,
                            scope=scope,
                            lead_h=lead,
                            percent=pct,
                            max_losses=k,
                            selection=selection,
                            missing_issue_dates=sorted(chosen),
                            verified_uses=N,
                            T_here2=direct(rows, chosen, False),
                            P_here2=real,
                            singles_here2=approx,
                            overlap_correction2=interaction,
                            pooled_P_here2=pooled,
                            pooled_uses=sum(count.values()),
                        )
                    )
    check(len(witnesses) == 8, "named cases")
    for scope in SCOPES:
        check(
            changes[scope + "/decision_changes"] == [["N24", 45, 10]],
            "recovery exceptions",
        )
        check(
            changes[scope + "/approximation_disagrees"]
            == [["B13", 31, 5], ["B13", 55, 5], ["N24", 69, 10]],
            "approximation exceptions",
        )
    return dict(
        differences=dict(changes),
        independent_path_positions=states,
        pooled_positions=sum(map(len, curves.values())),
    ), witnesses


def electricity(data):
    """Read back two DIFFERENT experiments from the earlier study."""

    def main(key):
        return [r for r in data[key] if r["scope"] == "main" and r["panel"] == "GB12"]

    first = {r["contract"]: int(r["first"]) for r in main("primary/stress")}
    check(first == {"T": 216, "P": 17, "shared": 670}, "full schedule")
    val = {
        r["contract"]: float(r["mean"])
        for r in main("primary/grid")
        if r["percent"] == "10"
    }
    check(val["P"] < 0 < val["shared"], "shared losses")
    limited = {
        r["contract"]: int(r["first"])
        for r in data["mechanisms/mechanisms"]
        if (r["test"], r["last_lead"], r["max_run"]) == ("insured_depth", "12", "2")
    }
    check(limited == {"T": 218, "P": 129}, "restricted schedule")
    (row,) = [
        r
        for r in data["years/same_loss"]
        if r["scope"] == "main" and r["last_lead"] == "12"
    ]
    n = int(row["scored"])
    check(
        n == 16027 and row["chosen"] == row["k"] == "146" and row["exits"] == "0",
        "shared days",
    )
    check((int(row["T_here2"]), int(row["P_here2"])) == (614736, -158396), "common set")
    return dict(
        full_days_2_to_13_first=first,
        full_days_2_to_13_worst_MW_at_ten_percent=val,
        protected_days_2_to_12_run_cap_two_first=limited,
        protected_days_2_to_12_on_same_146_days_MW=[
            round(int(row[c]) / (2 * n), 5) for c in ["T_here2", "P_here2"]
        ],
    )
