"""Audit joint results independently from the JSON optimizer.

Each date overlaps the next at exactly two slots. Use a two-slot transfer
matrix over five categorical lags per missing slot including non-recovery.
Cross-check every marginal extremum and route every returned witness on
the daily panel. Do not import the general-purpose optimization engine.
"""

import argparse
import json
from itertools import product
from hashlib import sha256
from pathlib import Path
import numpy as np
from recover_joint import (
    KP,
    EDGES,
    PHASE,
    HOURS,
    read,
    require,
    parse,
    load,
    choose,
    limits,
    loss,
    range_of,
    scores,
    add,
)

DIRECTIONS = list(product((-1, 1), repeat=2))
OPTIONS = list(range(5))


def group(r):
    return (r["period"], r["product"], r["domain"], int(r["new"]), int(r["old"]))


def separate(rows):
    tables = {}
    for r in rows:
        tables.setdefault(group(r), []).append(r)
    return tables


def assignments(names, delayed):
    opts = [OPTIONS if delayed[f] is None else [delayed[f]] for f in names]
    weights = [
        sum(v < 4 and delayed[f] is None for f, v in zip(names, config))
        for config in product(*opts)
    ]
    return list(product(*opts)), np.array(weights, dtype=int)


def count_aspects(cost, lag, j, i):
    low, high, minf, maxf = range_of(lag, cost, j, i)
    return -low, high, -minf, maxf


def marginal(items, delayed, inputs, j, i, cap, weights=None):
    # At most b. Impossible predecessor states stay below any possible sum.
    m = -(10**12)
    budget = np.arange(cap + 1)
    first = items[0]["slots"][:2]
    free, left = assignments(first, delayed)
    size = 1 if weights else 4
    chain = np.full((len(free), cap + 1, size), m, dtype=np.int64)
    chain[left[:, None] <= budget] = 0
    for day, cost in zip(items, inputs):
        require(first == day["slots"][:2], "Overlapping pairs")
        first = day["slots"][2:]
        active, paid = assignments(first, delayed)
        transfers = np.array(
            [[count_aspects(cost, u + v, j, i) for v in active] for u in free], dtype=np.int64
        )
        if weights:
            transfers = (transfers @ np.array(weights, dtype=np.int64))[:, :, None]
        # predecessor x destination x remaining budget x direction
        candidate = (chain[:, None, :, :] + transfers[:, :, None, :]).max(axis=0)
        reserve = budget - paid[:, None]
        chain = candidate[np.arange(len(active))[:, None], reserve.clip(0)]
        chain[reserve < 0] = m
        free = active
    return chain.max(axis=0).tolist()


def enumerate_last(items, delayed, inputs, j, i):
    absent = [f for f, h in delayed.items() if h is None]
    require(len(absent) == 2, "Last panel")
    known = (0, 0, 0, 0)
    exposed = []
    for day, cost in zip(items, inputs):
        if set(day["slots"]).intersection(absent):
            exposed.append((day, cost))
        else:
            known = add(known, range_of(day["lag"], cost, j, i))
    by_lag = {}
    for combo in product(OPTIONS, repeat=2):
        config = dict(zip(absent, combo))
        bounds = known
        for day, cost in exposed:
            lag = [config.get(f, h) for f, h in zip(day["slots"], day["lag"])]
            bounds = add(bounds, range_of(lag, cost, j, i))
        by_lag[combo] = bounds
    minima = {}
    for a, b in product(by_lag, repeat=2):
        count = sum(min(v, z) < 4 for v, z in zip(a, b))
        lo, hi = by_lag[a][:2]
        low, high = by_lag[b][2:]
        for s in DIRECTIONS:
            if s[0] * (hi if s[0] > 0 else lo) > 0 and s[1] * (high if s[1] > 0 else low) > 0:
                for mode in ["shared_set"] + (["shared_time"] if a == b else []):
                    key = s, mode
                    minima[key] = min(minima.get(key, 3), count)
    return minima


def relaxed_exclusion(items, delayed, inputs, j, i, signs, cap):
    """Upper bound on the minimum oriented gap under separate task clocks.

    The two slots shared with yesterday carry two bits per task. A file
    delivered yesterday must be available today. A file not delivered then
    can still become eligible at either decision. Charge its first use by
    either task, even if the other task defers it until tomorrow. Within a
    day and conditional on those bits the two scores maximize separately.
    This argument uses only adjacent decisions and 12-hour spacing.
    """
    require(j == i + 1, "Adjacent decisions")
    table = {((0, 0), 0): {(0, 0)}}
    for day, cost in zip(items, inputs):
        gaps = [delayed[f] is None for f in day["slots"]]
        if not any(gaps):
            vector = range_of(day["lag"], cost, j, i)
            d, e = [s * vector[2 * k + int(s > 0)] for k, s in enumerate(signs)]
            table = {key: {(x + d, y + e) for x, y in pts} for key, pts in table.items()}
            continue
        older = sum(1 << h for h in range(2) if gaps[h])
        newer = sum(1 << (h - 2) for h in range(2, j + 1) if gaps[h])
        next_states = [mask for mask in range(4) if mask & newer == mask]
        lookup = {}

        def credit(k, arrived, allowed, outgoing):
            key = k, arrived, allowed, outgoing
            if key not in lookup:
                options = []
                for h, t in enumerate(day["lag"]):
                    bit = 1 << (h % 2)
                    if not gaps[h]:
                        options.append([t])
                    elif h >= 2:
                        options.append(range(j - h + 1) if outgoing & bit else [4])
                    elif arrived & bit:
                        # Availability at both of today's decision times.
                        options.append([0])
                    else:
                        options.append(OPTIONS if allowed & bit else [4])
                s = signs[k]
                lookup[key] = max(
                    s * range_of(lag, cost, j, i)[2 * k + int(s > 0)] for lag in product(*options)
                )
            return lookup[key]

        current = {}
        for (prev, paid), points in table.items():
            seen = prev[0] | prev[1]
            for allowed in range(4):
                if allowed & older != allowed or allowed & seen != seen:
                    continue
                for nxt in product(next_states, repeat=2):
                    n = paid + (allowed ^ seen).bit_count() + (nxt[0] | nxt[1]).bit_count()
                    if n > cap:
                        continue
                    d, e = [credit(k, prev[k], allowed, nxt[k]) for k in range(2)]
                    current.setdefault((nxt, n), set()).update((x + d, y + e) for x, y in points)
        table = {}
        for key, points in current.items():
            retained = set()
            best = None
            for x, y in sorted(points, reverse=True):
                if best is None or y > best:
                    retained.add((x, y))
                    best = y
            table[key] = retained
    return max(min(v) for rows in table.values() for v in rows)


def check_witness(items, delayed, label, domain, new, old, proof):
    require(
        proof["task_order"] == ["Kp", "flare"]
        and proof["synthetic"] is True
        and type(proof["relaxed"]) is bool
        and proof["file_count"] == len(proof["arrivals"]),
        "Certificate scope",
    )
    lags = {}
    for f, t in proof["arrivals"].items():
        start = int(parse(f).timestamp())
        pair = t if proof["relaxed"] else [t, t]
        require(
            delayed[f] is None
            and len(pair) == 2
            and all(type(v) is int and (v >= start or v == -1) for v in pair)
            and max(pair) >= start,
            "Invalid delivery",
        )
        lags[f] = [(v - start + HOURS - 1) // HOURS if v != -1 else 4 for v in pair]
    expected = {}
    sums = [0, 0]
    for day in items:
        version = day["kept"].copy()
        masks = [day["lag"].copy(), day["lag"].copy()]
        for pos, f in enumerate(day["slots"][: new + 1]):
            if f not in lags:
                continue
            for k in range(2):
                masks[k][pos] = lags[f][k]
            low, high = limits(day["anchor"][pos], domain)
            array = []
            for name, a, b in zip(day["ids"], low, high):
                v = proof["values"][name][f]
                require(type(v) is int and a <= v <= b, "Invalid hypothetical forecast")
                array.append(v)
                expected.setdefault(name, {})[f] = v
            version[pos] = array
        y = day["outcomes"][label]
        for k in range(2):
            for sign, deadline in [(1, new), (-1, old)]:
                chosen = choose(masks[k], deadline)
                sums[k] += sign * loss(version[chosen], y)[k]
    require(
        expected == proof["values"]
        and proof["loss_sums"] == dict(zip(["Kp", "flare"], sums))
        and all(s * x > 0 for s, x in zip(proof["signs"], sums)),
        "Witness replay",
    )
    return len(lags)


def cost(n):
    return None if n == "" else int(n)


def numeric(n):
    return 1000 if n is None else n


def compare(value, total, scale):
    require(abs(float(value) * scale - total) < 1e-5, "External comparison")


def others(directory):
    tables = {}
    for phase in ["kp", "kp-2026"]:
        for r in read(directory / phase / "availability.csv"):
            if r["model"] == "delayed" and r["radius"] in ("1", "9"):
                k = phase, int(r["new"]), int(r["old"]), int(r["budget"]), r["radius"]
                tables[k] = r
    for r in read(directory / "products/envelopes.csv"):
        tables[r["phase"], int(r["new"]), int(r["old"]), int(r["budget"])] = r
    for r in read(directory / "flare/changes.csv"):
        if r["clock"] == "header" and r["backup"] == "0.05":
            tables[r["period"], int(r["new"]), int(r["old"])] = r
    for r in read(directory / "wire/bounds.csv"):
        tables[r["phase"], int(r["new"]), int(r["old"])] = r
    return tables


def inspect(folder, proofs, other):
    sr = separate(read(folder / "joint.csv"))
    br = separate(read(folder / "budgets.csv"))
    rr = separate(read(folder / "recovery.csv"))
    certs = json.loads(proofs.read_bytes())
    require(
        certs["synthetic"] is True
        and certs["design"] == sha256((KP / "shared.md").read_bytes()).hexdigest(),
        "Design",
    )
    pr = separate(certs["panels"])
    require(set(sr) == set(br) == set(rr) == set(pr) and len(sr) == 32, "Panel roster")
    prior = others(other)
    counts = dict(
        panels=0,
        marginal_endpoints=0,
        strict_minima=0,
        proofs=0,
        late_joint=0,
        external=0,
        single_file=0,
        lower_bounds=0,
    )
    for phase in PHASE:
        items, delayed, recovered = load(phase)
        cap = 2 if phase == "2026" else 8
        legacy = "kp-2026" if phase == "2026" else "kp"
        n = len(items)
        for label, domain in product(["gfz", "dgd"], ["full", "restricted"]):
            inputs = [scores(it, label, domain) for it in items]
            for j, i in EDGES:
                key = phase, label, domain, j, i
                counts["panels"] += 1
                require(
                    len(rr[key]) == len(pr[key]) == 1
                    and len(br[key]) == cap + 1
                    and len(sr[key]) == 4,
                    "Table sizes",
                )
                recovery = rr[key][0]
                expected = marginal(items, delayed, inputs, j, i, cap)
                for b, z in enumerate(br[key]):
                    require(
                        (int(z["kp_n"]), int(z["flare_n"]), int(z["budget"])) == (8 * n, n, b),
                        "Budgets",
                    )
                    vals = [int(z[k]) for k in ("kp_min", "kp_max", "flare_min", "flare_max")]
                    require(expected[b] == [-vals[0], vals[1], -vals[2], vals[3]], "Marginal DP")
                    counts["marginal_endpoints"] += 4
                    if b == 1:
                        require(
                            vals
                            == [
                                int(recovery[k])
                                for k in ("kp_min", "kp_max", "flare_min", "flare_max")
                            ],
                            "Single file",
                        )
                    if label == "gfz":
                        v = prior[legacy, j, i, b, "9" if domain == "full" else "1"]
                        compare(v["lower"], vals[0], 24 * n)
                        compare(v["upper"], vals[1], 24 * n)
                        counts["external"] += 2
                    if domain == "full":
                        v = prior[legacy, j, i, b]
                        compare(v[label + "_lower"], vals[0], 24 * n)
                        compare(v[label + "_upper"], vals[1], 24 * n)
                        counts["external"] += 2
                require(
                    expected[0][1] == int(recovery["kp_sum"])
                    and expected[0][3] == int(recovery["flare_sum"])
                    and int(recovery["restored"]) == len(recovered),
                    "No restoration",
                )
                compare(prior[phase, j, i]["delta"], expected[0][3], 10000 * n)
                counts["external"] += 1
                if label == "gfz":
                    compare(prior[legacy, j, i]["after"], int(recovery["restored_kp_sum"]), 24 * n)
                    counts["external"] += 1
                if phase == "2026":
                    last = enumerate_last(items, delayed, inputs, j, i)
                proofs = {}
                for p in pr[key][0]["proof"]:
                    k = tuple(p["signs"]), p["relaxed"]
                    require(k not in proofs, "Duplicate witness")
                    proofs[k] = check_witness(items, delayed, label, domain, j, i, p)
                    counts["proofs"] += 1
                require(
                    set((int(t["kp_sign"]), int(t["flare_sign"])) for t in sr[key])
                    == set(DIRECTIONS),
                    "All sign pairs",
                )
                for r in sr[key]:
                    s = int(r["kp_sign"]), int(r["flare_sign"])
                    require(int(r["maximum"]) == cap, "Budget cap")
                    solo = [
                        next((b for b, z in enumerate(expected) if z[2 * k + int(v > 0)] > 0), None)
                        for k, v in enumerate(s)
                    ]
                    require(solo == [cost(r["kp_only"]), cost(r["flare_only"])], "Separate minima")
                    lower = max(solo) if None not in solo else None
                    union, shared = cost(r["shared_set"]), cost(r["shared_time"])
                    require(
                        cost(r["independent"]) == lower
                        and numeric(lower) <= numeric(union) <= numeric(shared),
                        "Budget relation",
                    )
                    if shared is not None:
                        require(proofs.pop((s, False)) == shared, "First joint witness")
                    if union != shared:
                        require(proofs.pop((s, True)) == union, "First relaxed witness")
                    counts["strict_minima"] += 1
                    if phase == "2026":
                        require(
                            last.get((s, "shared_set")) == union
                            and last.get((s, "shared_time")) == shared,
                            "Complete enumeration",
                        )
                        counts["late_joint"] += 1
                    if all(v * expected[0][2 * k + 1] < 0 for k, v in enumerate(s)):
                        require(
                            (int(recovery["intersect"]) > 0) == (union == 1)
                            and (int(recovery["common_files"]) > 0) == (shared == 1),
                            "All single insertions",
                        )
                        counts["single_file"] += 1
                    if lower != shared:
                        print("Gap", key, s, lower, union, shared, flush=True)
                        if (
                            lower == 1
                            and shared == 2
                            and union in [1, 2]
                            and all(v * expected[0][2 * k + 1] < 0 for k, v in enumerate(s))
                        ):
                            counts["lower_bounds"] += 1
                        elif phase != "2026":
                            require(union == shared and shared is not None, "Need separate bound")
                            bound = relaxed_exclusion(items, delayed, inputs, j, i, s, shared - 1)
                            require(bound <= 0, "Uncertified relaxed minimum")
                            counts["lower_bounds"] += 1
                require(not proofs, "Surplus witness")
    return dict(status="passed", **counts)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "tables", type=Path, help="Directory containing joint, budgets and recovery CSVs"
    )
    parser.add_argument("certificates", type=Path)
    parser.add_argument(
        "outputs", type=Path, help="Directory containing the prior per-task results"
    )
    parser.add_argument("out", type=Path)
    a = parser.parse_args()
    result = inspect(a.tables, a.certificates, a.outputs)
    print(result)
    with a.out.open("x", encoding="utf8", newline="\n") as f:
        json.dump(result, f, indent=2)
        f.write("\n")
