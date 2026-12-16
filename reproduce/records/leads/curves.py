"""Exact calendar DP and independent single-lead path calculation."""

from collections import Counter, defaultdict
from datetime import date, timedelta
from hashlib import sha256
import struct
import numpy as np
from records_io import check, fixed_data, PANELS, SCOPES, RATES, leads


def schedule(data, panel):
    y = {r["day"]: 2 * int(r["flux"]) for r in data["target"] if r["flux"]}
    by_key = defaultdict(dict)
    dates = {}
    uses = Counter()
    for row in data[panel]:
        truth = y.get(row["target"])
        lead = int(row["step"])
        check(lead in {1, 2, 3}, "lag")
        if truth is not None:
            uses[lead] += 1
        if row["active"] == "0":
            check(row["x"] == row["direction"], "inactive use")
            continue
        when = date.fromisoformat(row["day"])
        issue, prior = row["forecast"], row["history"]
        check(
            row["observation"] == issue != "" and dates.setdefault(issue, when) == when,
            "issue key",
        )
        if prior:
            day = when - timedelta(days=lead)
            check(dates.setdefault(prior, day) == day, "historical key")
        check(bool(prior) == bool(row["prior"]), "prior reading")
        if truth is None:
            continue
        x, f = int(row["x"]), int(row["raw"])
        sign = (f - x) * (x - 2 * int(row["prior"])) if prior else 0
        half = (x + f) // 2
        choice = f if sign > 0 else x if sign < 0 else half
        check(lead not in by_key[issue], "duplicate lead")
        check(
            choice == int(row["direction"]) and x + f == 2 * int(row["mid"]),
            "fixed forecasts",
        )
        by_key[issue][lead] = (
            abs(x - truth) - abs(choice - truth),
            abs(x - truth) - abs(half - truth),
            prior,
        )
    check(len(set(dates.values())) == len(dates), "one release per date")
    keys = sorted(dates, key=dates.get)
    complete = [i for i in keys if len(by_key[i]) == 3]
    yield "triples", complete, by_key, {q: len(complete) for q in uses}
    yield "calendar", keys, by_key, uses


def opportunities(keys, by_key, step):
    # Use the same report budget for the aggregate and every individual horizon.
    # If today's report is available, column h is gain with recent missing flags h.
    position = {k: i for i, k in enumerate(keys)}
    n = len(keys)
    single = np.zeros(n, dtype=np.int64)
    gain = np.zeros((n, 8), dtype=np.int64)
    parent = np.full(n, -1, dtype=np.int64)
    for i, k in enumerate(keys):
        for lag, (g, m, prior) in by_key[k].items():
            if step and lag != step:
                continue
            gain[i] += g
            single[i] += g
            if prior not in position:
                continue
            earlier = position[prior]
            dist = i - earlier
            check(1 <= dist <= 3, "historical lag exceeds state")
            if step:
                parent[i] = earlier
            single[earlier] += g - m
            for mask in range(8):
                if mask & (1 << (dist - 1)):
                    gain[i, mask] += m - g
    return gain, single, parent


def permanent(gain):
    # f[h,b] = minimum accumulated gain with these last three missing flags
    # and at most b losses. Use b-1 for a missing current report.
    n = len(gain)
    check(int(np.abs(gain).max()) * n < 10**8, "gain range")
    f = np.full((8, n + 1), 10**9, dtype=np.int32)
    f[0] = 0
    nxt = np.empty_like(f)
    for row in gain.astype(np.int32):
        observed = f + row[:, None]
        np.minimum(observed[:4], observed[4:], out=nxt[::2])
        np.minimum(f[:4, :-1], f[4:, :-1], out=nxt[1::2, 1:])
        nxt[1::2, 0] = 10**9
        f, nxt = nxt, f
    return f.min(axis=0)


def chains(gain, parent):
    # A fixed lag means each earlier release has at most one successor.
    # Reorder into disjoint paths. Process exactly b removals with a
    # two-state recurrence, then take cumulative minima. No three-bit masks.
    n = len(gain)
    child = {}
    for i, j in enumerate(parent):
        if j >= 0:
            check(j < i and j not in child, "disjoint paths")
            child[j] = i
    intact = np.full(n + 1, 10**12, dtype=np.int64)
    intact[0] = 0
    gone = intact.copy()
    gone[0] = 10**12
    seen = 0
    for start in np.flatnonzero(parent < 0):
        current = start
        intact = np.minimum(intact, gone)
        gone = np.full_like(intact, 10**12)
        while current is not None:
            known = intact + int(gain[current, 0])
            prior_gone = gone + int(gain[current, 7])
            new = np.minimum(intact, gone)
            gone[1:] = new[:-1]
            gone[0] = 10**12
            intact = np.minimum(known, prior_gone)
            current = child.get(current)
            seen += 1
    check(seen == n, "disconnected input")
    return np.minimum.accumulate(np.minimum(intact, gone))


def sorted_loss(base, effects):
    return base - np.cumsum(
        np.r_[0, np.sort(np.maximum(effects, 0))[::-1]], dtype=np.int64
    )


def score(data):
    original = fixed_data(data)
    totals = Counter()
    grid = []
    hashes = {}
    for panel in PANELS:
        for scope, keys, by_key, counts in schedule(data, panel):
            n = len(keys)
            for step, label in enumerate(leads(panel)):
                N = counts[step] if step else sum(counts.values())
                gain, single, parent = opportunities(keys, by_key, step)
                base = int(gain[:, 0].sum())
                T = sorted_loss(base, gain[:, 0])
                P = permanent(gain)
                S = sorted_loss(base, single)
                if step:
                    check(np.array_equal(chains(gain, parent), P), "path check")
                    totals["individual_budget_positions"] += n + 1
                else:
                    check(
                        np.array_equal(
                            np.column_stack([T, P, S]), original[panel, scope]
                        ),
                        "pooled replay",
                    )
                    totals["pooled_budget_positions"] += n + 1
                for arr in (T, P, S):
                    check(
                        arr[0] == base and arr[-1] <= 0 and np.all(np.diff(arr) <= 0),
                        "curve order",
                    )
                kT, kP, kS = (int(np.argmax(arr <= 0)) for arr in (T, P, S))
                # Ordered signed totals for every budget in integer half-sfu units.
                h = sha256()
                for line in zip(T, P, S, strict=True):
                    h.update(struct.pack(">qqq", *line))
                hashes[f"{panel}/{scope}/{label}"] = h.hexdigest()
                for pct in RATES:
                    k = n * pct // 100

                    def fmt(val):
                        return f"{int(val) / (2 * N):.8f}"

                    grid.append(
                        dict(
                            panel=panel,
                            scope=scope,
                            lead_h=label,
                            reports=n,
                            verified_uses=N,
                            percent=pct,
                            max_losses=k,
                            T_total_half_sfu=int(T[k]),
                            P_total_half_sfu=int(P[k]),
                            T_sfu=fmt(T[k]),
                            P_sfu=fmt(P[k]),
                            first_nonpositive_T=kT,
                            first_nonpositive_P=kP,
                            guarantee_T=int(T[k] > 0),
                            guarantee_P=int(P[k] > 0),
                            decision_changes=int((T[k] > 0) != (P[k] > 0)),
                            S_total_half_sfu=int(S[k]),
                            S_sfu=fmt(S[k]),
                            first_nonpositive_S=kS,
                            guarantee_S=int(S[k] > 0),
                            approximation_disagrees=int((P[k] > 0) != (S[k] > 0)),
                        )
                    )
    check(len(grid) == len(PANELS) * len(SCOPES) * 4 * len(RATES), "rate grid")
    grid.sort(key=lambda r: SCOPES.index(r["scope"]))
    return grid, dict(totals=totals, sha256=hashes)
