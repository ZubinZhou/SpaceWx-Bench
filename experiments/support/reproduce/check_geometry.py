"""Verify the public ranking tools by enumeration with two unmeasured outcomes.

Run from the checkout with python -B reproduce/check_geometry.py.
All cases are synthetic. Requires NumPy and SciPy but no data download.
"""

import argparse
import hashlib
import json
import math
import random
import sys
from collections import Counter
from fractions import Fraction
from itertools import combinations, product
from pathlib import Path

import numpy as np

BENCHMARK = Path(__file__).resolve().parents[1] / "benchmark"
sys.path.insert(0, str(BENCHMARK))
import absolute_bounds  # noqa: E402
import decision_intervals  # noqa: E402
import joint_bounds  # noqa: E402
import possible_winners  # noqa: E402

SEED = 13272026
CASES = 384
TOL = Fraction(1, 10**9)
LIMITS = (0, 8)
CORNERS = list(product((0, 1), repeat=2))
# Lines a + b*x + c*y = 0 describing the unit square.
EDGES = ((0, 1, 0), (-1, 1, 0), (0, 0, 1), (-1, 0, 1))


def check(value, *context):
    if not value:
        raise AssertionError(context)


def close(actual, exact):
    check(abs(float(actual) - float(exact)) < 1e-8, actual, exact)


def intersect(a, b):
    det = a[1] * b[2] - b[1] * a[2]
    if not det:
        return None
    x = Fraction(a[2] * b[0] - b[2] * a[0], det)
    y = Fraction(b[1] * a[0] - a[1] * b[0], det)
    return (x, y) if 0 <= x <= 1 and 0 <= y <= 1 else None


def subtract(a, b):
    return tuple(x - y for x, y in zip(a, b))


def exact_margin(gaps, total):
    """Maximize the smallest signed MSE gap over the square.

    The lower envelope of finitely many planes is affine on each polygon
    of its subdivision. A maximum occurs at a vertex, even for a flat face.
    Check corners, a crossover on a box edge, and three-way intersections.
    Keep exact rational coordinates. No optimization library is used here.
    """
    points = set(CORNERS)
    for a, b in combinations(gaps, 2):
        for edge in EDGES:
            pt = intersect(subtract(a, b), edge)
            if pt is not None:
                points.add(pt)
    for a, b, c in combinations(gaps, 3):
        pt = intersect(subtract(a, b), subtract(a, c))
        if pt is not None:
            points.add(pt)
    best = max(min(a + b * x + c * y for a, b, c in gaps) for x, y in points)
    return Fraction(best, total)


def generate(rng, case):
    """Two policies, three or four entrants, five rows, integer inputs."""
    names = list("ABCD" if case % 3 == 0 else "ABC")
    ids = ["x", "y", "x" if case % 2 == 0 else "k", "u", "v"]
    weights = [rng.randrange(6) for _ in ids]
    if not any(weights):
        weights[-1] = 1
    truth = [None if k in ("x", "y") else rng.randrange(9) for k in ids]
    forecasts = [[[rng.randrange(-2, 11) for _ in names] for _ in range(2)] for _ in ids]
    # Include partial agreement, identical competitors, label permutations,
    # identical policies, and complete ties. Some rows have zero weight.
    for row in forecasts:
        if case % 4 in (1, 2):
            for j in range(len(names)):
                if rng.randrange(3):
                    row[1][j] = row[0][j]
        if case % 7 == 0:
            row[0][1] = row[0][0]
        if case % 11 == 0:
            row[1] = row[0][::-1]
        if case % 13 == 0:
            row[1] = row[0][:]
        if case % 23 == 0:
            for rule in (0, 1):
                row[rule] = [row[rule][0]] * len(names)
    return names, ids, weights, truth, forecasts


class Problem:
    def __init__(self, rng, case):
        self.names, self.ids, self.weights, self.truth, self.pred = generate(rng, case)
        self.total = sum(self.weights)
        self.entries = range(len(self.names))
        self.p = np.asarray(self.pred, dtype=float)
        self.y = np.asarray(self.truth, dtype=float)
        self.costs = [self.loss(8 * x, 8 * y) for x, y in CORNERS]

    def loss(self, x, y, power=2):
        """Direct unnormalized losses. Rows with a repeated ID share a value."""
        measured = [dict(x=x, y=y).get(k, a) for k, a in zip(self.ids, self.truth)]
        return [
            [
                sum(
                    w * abs(row[rule][s] - value) ** power
                    for w, row, value in zip(self.weights, self.pred, measured)
                )
                for s in self.entries
            ]
            for rule in range(2)
        ]

    def plane(self, rule, winner, rival):
        vals = [a[rule][rival] - a[rule][winner] for a in self.costs]
        check(vals[3] == vals[1] + vals[2] - vals[0], "Non-affine gap")
        return vals[0], vals[2] - vals[0], vals[1] - vals[0]

    def planes(self, rule, winner):
        return [self.plane(rule, winner, s) for s in self.entries if s != winner]

    def guaranteed(self, rule, candidate):
        return all(
            row[rule][candidate] < row[rule][rival]
            for row in self.costs
            for rival in self.entries
            if rival != candidate
        )

    def direct_regret(self, pair, assignment):
        mapped = {}
        for val, name in zip(assignment, [k for k in self.ids if k in ("x", "y")]):
            check(-1e-8 <= val <= 8 + 1e-8, "Witness outside box")
            close(val, mapped.setdefault(name, val))
        losses = self.loss(mapped["x"], mapped["y"])
        return max(
            math.sqrt(row[j] / self.total) - math.sqrt(min(row) / self.total)
            for row, j in zip(losses, pair)
        )


def check_margin(record, best):
    """Compare with the exact maximum and check the reported endpoint order."""
    close(record["primal"], best)
    close(record["dual"], best)
    check(
        [record["lower"], record["upper"]] == sorted([record["primal"], record["dual"]]),
        "Numerical margin endpoints",
    )


def check_rankings(problem, counts):
    p = problem
    witnesses = {}

    def capture(pair, first, second):
        witnesses[tuple(pair)] = [p.direct_regret(pair, v) for v in (first, second)]

    result = possible_winners.analyze(
        p.names, p.p, p.y, p.weights, LIMITS, p.ids, near_first=True, witness=capture
    )
    eligible = [[], []]
    for rule in range(2):
        for j, name in enumerate(p.names):
            constraints = p.planes(rule, j)
            best = exact_margin(constraints, p.total)
            worst = Fraction(
                min(a + b * x + c * y for x, y in CORNERS for a, b, c in constraints), p.total
            )
            r = result["policies"][rule]["entries"][name]
            check_margin(r, best)
            check(r["feasible"] == ("yes" if best > TOL else "no"), "Single policy", rule, j)
            check(r["guaranteed"] == p.guaranteed(rule, j), "Guarantee")
            check(r["top_tie"] == ("yes" if worst <= TOL and best >= -TOL else "no"), "Top tie")
            if best > TOL:
                eligible[rule].append(j)
            counts["single_candidates"] += 1
            counts["boundary_single"] += int(best == 0)
    pairs = {tuple(p.names.index(n) for n in r["winners"]): r for r in result["joint"]}
    check(
        len(pairs) == len(result["joint"]) and set(pairs) == set(product(*eligible)),
        "Joint roster",
    )
    for pair, r in pairs.items():
        constraints = p.planes(0, pair[0]) + p.planes(1, pair[1])
        best = exact_margin(constraints, p.total)
        check_margin(r, best)
        check(r["feasible"] == ("yes" if best > TOL else "no"), "Joint feasibility", pair)
        if best <= TOL:
            counts["joint_exclusions"] += 1
            pairwise = all(exact_margin(h, p.total) > TOL for h in combinations(constraints, 2))
            check(r["all_pairs_pass"] == pairwise, "Pairwise test")
        cost = r["near_first"]
        for value in cost["minimum_mse_excess"]:
            close(value, max(0, -best))
        lo, hi = cost["minimum_rmse_excess_bounds"]
        close(hi, min(witnesses[pair]))
        check(lo <= hi + 1e-8, "RMSE bound order")
        counts["joint_candidates"] += 1
        counts["boundary_joint"] += int(best == 0)


def check_two_entries(p, counts):
    result = joint_bounds.joint_mse(p.p[:, :, 0], p.p[:, :, 1], p.y, p.weights, LIMITS, p.ids)
    for x, y in product((0, 1), repeat=2):
        label = p.names[x] + p.names[y]
        constraints = [p.plane(0, x, 1 - x), p.plane(1, y, 1 - y)]
        best = exact_margin(constraints, p.total)
        close(result["margins"][label], best)
        check((label in result["feasible"]) == (best > TOL), "Two entrants", label)
        counts["two_model_pairs"] += 1
    # MAE differences are piecewise affine with knots at integer forecasts.
    # Checking all 81 integer pairs includes every knot and both endpoints.
    mae = [p.loss(x, y, 1) for x, y in product(range(9), repeat=2)]
    for rule in range(2):
        gap = absolute_bounds.absolute_bounds(
            p.p[:, rule, 0], p.p[:, rule, 1], p.y, np.asarray(p.weights) / p.total, p.ids, LIMITS
        )
        diffs = [Fraction(r[rule][0] - r[rule][1], p.total) for r in mae]
        close(gap["lower"], min(diffs))
        close(gap["upper"], max(diffs))
        counts["absolute_ranges"] += 1


def exact_intervals(p, idx):
    """Intersect strict gaps after minimizing over the other unknown."""
    intervals = {}
    for j, k in product(p.entries, repeat=2):
        lower, upper = None, None
        possible = True
        for c, a, b in p.planes(0, j) + p.planes(1, k):
            slope, other = (a, b) if idx == 0 else (b, a)
            right = TOL * p.total - c - min(other, 0)
            if slope > 0:
                lower = right / slope if lower is None else max(right / slope, lower)
            elif slope < 0:
                upper = right / slope if upper is None else min(right / slope, upper)
            elif right >= 0:
                possible = False
        include_lo = lower is None or lower < 0
        include_hi = upper is None or upper > 1
        lo = Fraction(0) if include_lo else lower
        hi = Fraction(1) if include_hi else upper
        if possible and lo < hi:
            intervals[(p.names[j], p.names[k])] = (8 * lo, 8 * hi, include_lo, include_hi)
    return intervals


def direct_pair(problem, idx, value):
    # For these integer cases any strictly positive advantage on both ends
    # beats the numerical tolerance. Check direct losses, without intervals.
    p = problem
    costs = [p.loss(value, t) if idx == 0 else p.loss(t, value) for t in LIMITS]
    winners = []
    for rule in range(2):
        for j in p.entries:
            if all(row[rule][s] > row[rule][j] for row in costs for s in p.entries if j != s):
                winners.append(p.names[j])
    return [tuple(winners)] if len(winners) == 2 else []


def check_readings(p, counts):
    # The reading API requires one row per target.
    result = decision_intervals.review(p.names, p.p, p.y, p.weights, LIMITS, p.ids)
    guaranteed = [
        next((p.names[j] for j in p.entries if p.guaranteed(rule, j)), None) for rule in (0, 1)
    ]
    check(result["guaranteed"] == guaranteed, "Already guaranteed")
    if None not in guaranteed:
        check(result["status"] == "already_certified", "Settled")
        counts["already_settled"] += 1
        return
    by = {r["target"]: r for r in result["candidates"]}
    check(len(by) == len(result["candidates"]) and set(by) <= set("xy"), "Candidate keys")
    for idx, key in enumerate(("x", "y")):
        exact = exact_intervals(p, idx)
        actual = by.get(key, {"intervals": [], "length_fraction": 0})
        got = {tuple(r["winners"]): r for r in actual["intervals"]}
        check((key in by) == bool(exact) and got.keys() == exact.keys(), "Reading intervals", key)
        check(len(got) == len(actual["intervals"]), "Repeated pair")
        close(actual["length_fraction"], sum(b - a for a, b, *_ in exact.values()) / 8)
        for pair, (a, b, il, iu) in exact.items():
            close(got[pair]["lower"], a)
            close(got[pair]["upper"], b)
            check(
                il == got[pair]["include_lower"] and iu == got[pair]["include_upper"],
                "Endpoint inclusion",
                key,
                pair,
            )
            counts["single_reading_intervals"] += 1
        counts["single_reading_targets"] += 1
        for v in range(9):
            predicted = [
                pair
                for pair, r in got.items()
                if (r["lower"] < v or (r["lower"] == v and r["include_lower"]))
                and (r["upper"] > v or (r["upper"] == v and r["include_upper"]))
            ]
            check(predicted == direct_pair(p, idx, v), "Direct substitution", key, v)
            counts["direct_readings"] += 1


def run():
    rng = random.Random(SEED)
    counts = Counter()
    for i in range(CASES):
        try:
            p = Problem(rng, i)
            repeated = len(set(p.ids)) != len(p.ids)
            counts["repeated" if repeated else "distinct"] += 1
            check_rankings(p, counts)
            check_two_entries(p, counts)
            if not repeated:
                check_readings(p, counts)
        except Exception as exc:
            raise RuntimeError(f"Case {i} (seed {SEED}) failed") from exc
    return dict(status="passed", seed=SEED, tests=CASES, counts=dict(counts))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, help="Optional new JSON receipt")
    args = parser.parse_args()
    receipt = run()
    sources = [
        Path(__file__),
        *(
            BENCHMARK / (m + ".py")
            for m in ("joint_bounds", "possible_winners", "absolute_bounds", "decision_intervals")
        ),
    ]
    receipt["source_sha256"] = {
        path.name: hashlib.sha256(path.read_bytes()).hexdigest() for path in sources
    }
    if args.out:
        with args.out.open("x", encoding="utf8", newline="\n") as f:
            json.dump(receipt, f, indent=2)
            f.write("\n")
    print(json.dumps(receipt, indent=2))
