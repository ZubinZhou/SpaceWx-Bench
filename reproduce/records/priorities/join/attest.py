"""Verify each discarded-link certificate independently using only CPython 3.11."""

from pathlib import Path
from zipfile import ZipFile
from io import BytesIO, StringIO
from collections import Counter, defaultdict
from fractions import Fraction
from itertools import permutations, combinations, product
from datetime import date
import csv
import sys
import json
import hashlib
import random


def check(x, note="check"):
    if not x:
        raise ValueError(note)


def load(raw, name):
    with ZipFile(BytesIO(raw)) as z:
        return z.read(name)


def rows(blob):
    return csv.DictReader(StringIO(blob.decode("utf-8")))


def records(panel, raw, obs):
    values = defaultdict(dict)
    for r in rows(load(raw, panel + "-base.csv")):
        if r["target"] not in obs or r["active"] == "0":
            continue
        when = date.fromisoformat(r["day"])
        step = (date.fromisoformat(r["target"]) - when).days
        lead = step * 24 + (7 if panel.startswith("B") else -3)
        check(lead not in values[r["day"]] and r["active"] == "1")
        target = obs[r["target"]]
        a, b = int(r["x"]), int(r["direction"])
        values[r["day"]][lead] = (abs(a - target), abs(b - target), a)
    return {d: v for d, v in values.items() if len(v) == 3}


def gain(t):
    return t[0] - t[1]


def ledger(records, fixed, priority, mode, order, replacement):
    totals = []
    first = []
    bins = defaultdict(set)
    before, after = Counter(), Counter()
    names = set()
    check(set(replacement) <= set(records), "replacement slots")
    for d, orig in records.items():
        q = replacement.get(d, d)
        check(q in records and q not in names, "permutation")
        names.add(q)
        src = records[q]
        other = sorted(set(orig) - {fixed})
        check(len(other) == 2 and len({v[2] for v in orig.values()}) == 1)
        left = tuple(orig[h] for h in other)
        right = tuple(src[h] for h in other)

        def group(day, pair):
            key = (day[:7], sum(map(gain, pair)))
            if mode != "gain":
                key += (sum(r[1] for r in pair),)
            if mode == "reading":
                key += (pair[1][2],)
            return key

        check(group(d, left) == group(q, right), "observed fields")
        before[(d[:7], left)] += 1
        after[(d[:7], right)] += 1
        anchor = gain(orig[fixed])
        f = gain(orig[priority] if priority == fixed else src[priority])
        bins[group(d, left)].add((anchor, f))
        totals.append(anchor + sum(map(gain, left)))
        first.append(f)
    check(before == after, "unlabelled pairs")
    if order == "actual" or priority == fixed:
        check(not replacement, "unexpected move")
    if order != "actual" and priority != fixed:
        for pairs in bins.values():
            # Monotonicity, including ties, proves both extreme assignments.
            seq = sorted((s, t if order == "lower" else -t) for s, t in pairs)
            check(all(b <= d for (a, b), (c, d) in zip(seq, seq[1:])), "pair order")
    return totals, first


def losses(t, f, coef):
    # Direct histogram, ignoring nonpositive rows.
    scores = Counter(x + coef * y for x, y in zip(t, f, strict=True))
    base = sum(k * v for k, v in scores.items())
    ans = [base]
    for x in sorted(scores, reverse=True):
        v = ans[-1]
        ans.extend(v - i * max(x, 0) for i in range(1, scores[x] + 1))
    return ans


def valid_tie(ledger, k, code):
    s, u = ledger

    def evaluate(a, b):
        # a times the three-lead total plus b times the emphasized gain.
        v = Counter(a * i + b * j for i, j in zip(s, u, strict=True))
        remain = sum(x * n for x, n in v.items())
        budget = k
        for x in sorted(v, reverse=True):
            if budget == 0 or x <= 0:
                break
            take = min(budget, v[x])
            remain -= take * x
            budget -= take
        return remain

    start = evaluate(1, 0)
    if code == "initial":
        check(start <= 0, "starting sign")
        return Fraction(0)
    check(start > 0, "initial")
    if code == "never":
        check(evaluate(0, 1) > 0, "no tie")
        return Fraction(2)
    r = Fraction(code)
    check(
        Fraction(1, 3) < r <= 1
        and evaluate(r.denominator - r.numerator, 3 * r.numerator - r.denominator) == 0,
        "exact zero",
    )
    # Each candidate line starts strictly positive. A zero minimum proves first contact.
    return r


def tiny():
    # All feasible pair permutations, all at-most-k masks and all tested ratios.
    rng = random.Random(3216)
    tests = 0
    matrices = 0
    for n in range(2, 7):
        for _ in range(4):
            anchor = [rng.randrange(-5, 7) for _ in range(n)]
            moving = [rng.randrange(-5, 7) for _ in range(n)]
            # The companion gain completes a constant pair total.
            pair = rng.randrange(-2, 5)
            sets = [
                [ix for j in range(k + 1) for ix in combinations(range(n), j)]
                for k in range(n + 1)
            ]
            for mult in (1, 2, 3):
                opt = []
                for assignment in permutations(moving):
                    v = [a + pair + (mult - 1) * h for a, h in zip(anchor, assignment)]
                    total = sum(v)
                    opt.append(
                        [
                            min(total - sum(v[i] for i in lost) for lost in options)
                            for options in sets
                        ]
                    )
                expected = [[min(v) for v in zip(*opt)], [max(v) for v in zip(*opt)]]
                t = [a + pair for a in sorted(anchor)]
                for index in (0, 1):
                    check(
                        losses(t, sorted(moving, reverse=bool(index)), mult - 1)
                        == expected[index],
                        "tiny bound",
                    )
                tests += len(opt) * sum(map(len, sets))
                matrices += len(opt)
    return dict(assignments=matrices, mask_cases=tests)


def key(r):
    return (r["panel"], int(r["fixed"]), int(r["emphasized"]), r["resolution"])


def main(kit, output):
    blob = kit.read_bytes()
    check(
        hashlib.sha256(blob).hexdigest()
        == "124f04dc6562bafea60a5c5d8a050b111df64ba8e9645095b84e8595dcb42e58",
        "kit",
    )
    raw = load(load(blob, "SpaceWx-Bench-Records.zip"), "inputs.zip")
    obs = {
        r["day"]: 2 * int(r["flux"]) for r in rows(load(raw, "target.csv")) if r["flux"]
    }
    out = {}
    moves = defaultdict(dict)
    for r in rows((output / "moves.csv").read_bytes()):
        q = moves[key(r) + (r["side"],)]
        check(r["slot"] not in q and r["slot"] != r["take_pair_from"], "duplicate")
        q[r["slot"]] = r["take_pair_from"]
    move_count = sum(map(len, moves.values()))
    for name, cols in [
        ("bounds", ["rate"]),
        ("grid", ["multiple", "rate"]),
        ("ranges", ["multiple"]),
    ]:
        dd = {}
        for r in rows((output / (name + ".csv")).read_bytes()):
            idx = key(r) + tuple(int(r[k]) for k in cols)
            check(idx not in dd, "duplicate")
            dd[idx] = r
        out[name] = dd
    counts = {k: len(v) for k, v in out.items()}
    summary = {}
    diagnoses = {}
    rates = [0, 1, 5, 10, 25, 100]
    nall, configs = 0, 0
    for panel in ["N96", "N15", "B01", "B13", "N24"]:
        d = records(panel, raw, obs)
        n = len(d)
        nall += n
        leads = sorted(next(iter(d.values())))
        for fixed, focus in product(leads, repeat=2):
            prev = {}
            for mode in ("gain", "errors", "reading"):
                ident = (panel, fixed, focus, mode)
                configs += 1
                sides = [
                    ledger(d, fixed, focus, mode, s, moves.pop(ident + (s,), {}))
                    for s in ("lower", "actual", "upper")
                ]
                cap = summary.setdefault(
                    mode,
                    dict(
                        comparisons=0,
                        changed=0,
                        by_multiplier=[0, 0],
                        panels={},
                        widest=0,
                        max_gap="0",
                        gapped=0,
                        grid=0,
                        signs=0,
                        variable_first_ties=0,
                        finite_first_ties=0,
                    ),
                )
                for mult in (1, 2, 3):
                    rr = out["ranges"].pop(ident + (mult,))
                    check(int(rr["n"]) == n)
                    den = 2 * n * (mult + 2)
                    curves = [losses(a, b, mult - 1) for a, b in sides]
                    lo, actual, hi = curves
                    check(
                        all(a <= b <= c for a, b, c in zip(lo, actual, hi)), "ordering"
                    )
                    if mult in prev:
                        check(
                            all(
                                a <= b <= c <= e
                                for a, b, c, e in zip(
                                    prev[mult][0], lo, hi, prev[mult][1]
                                )
                            ),
                            "nesting",
                        )
                    prev[mult] = (lo, hi)
                    if fixed == focus or mult == 1:
                        check(lo == hi, "known link")
                    f = [sum(v > 0 for v in line) for line in curves]
                    check(
                        f
                        == [
                            int(rr[k + "_first"]) for k in ("lower", "actual", "upper")
                        ],
                        "first",
                    )
                    amount = f[-1] - f[0]
                    check(amount == int(rr["ambiguity"]))
                    gap = [c - a for a, c in zip(lo, hi)]
                    j = gap.index(max(gap))
                    check(
                        Fraction(gap[j], den) == Fraction(rr["max_range"])
                        and j == int(rr["earliest_k"]),
                        "gap",
                    )

                    def values(row, pos):
                        check(
                            [v[pos] for v in curves]
                            == [int(row[k]) for k in ["low", "actual", "high"]],
                            "integer scores",
                        )
                        check(int(row["denominator"]) == den, "units")

                    values(rr, j)
                    eligible = mult != 1 and fixed != focus
                    if eligible:
                        cap["comparisons"] += 1
                        cap["changed"] += int(amount > 0)
                        cap["by_multiplier"][mult - 2] += int(amount > 0)
                        cap["panels"][panel] = cap["panels"].get(panel, 0) + int(
                            amount > 0
                        )
                        cap["widest"] = max(cap["widest"], amount)
                        cap["max_gap"] = str(
                            max(Fraction(cap["max_gap"]), Fraction(rr["max_range"]))
                        )
                        cap["gapped"] += int(gap[j] > 0)
                    for rate in rates:
                        r = out["grid"].pop(ident + (mult, rate))
                        k = n * rate // 100
                        check(int(r["k"]) == k and int(r["n"]) == n)
                        values(r, k)
                        if eligible:
                            cap["grid"] += 1
                            cap["signs"] += int(lo[k] <= 0 < hi[k])
                for rate in rates:
                    r = out["bounds"].pop(ident + (rate,))
                    k = n * rate // 100
                    check(int(r["k"]) == k and int(r["n"]) == n)
                    a, b, c = [
                        valid_tie(u, k, r[s])
                        for u, s in zip(sides, ("lower", "actual", "upper"))
                    ]
                    check(a <= b <= c)
                    if ("tie", rate) in prev:
                        aa, bb, cc = prev["tie", rate]
                        check(aa <= a and b == bb and c <= cc, "nested certificates")
                    prev["tie", rate] = a, b, c
                    if fixed == focus:
                        check(a == c)
                    else:
                        cap["variable_first_ties"] += int(a < c)
                        cap["finite_first_ties"] += int(b not in (0, 2))
                    if panel == "N24" and fixed == 69 and focus == 21 and rate == 10:
                        diagnoses[mode] = list(map(str, (a, b, c)))
        print("Independent reconstruction", panel, n, flush=True)
    check(not moves and not any(out.values()), "unexpected rows")
    return dict(
        rows=counts,
        panels=5,
        configurations=configs,
        complete_reports=nall,
        relinked_positions=move_count,
        extrema=summary,
        US_recent_98_short_with_69_fixed=diagnoses,
        exhaustive=tiny(),
    )


if __name__ == "__main__":
    if len(sys.argv) != 4:
        raise SystemExit(
            "python -IBS attest.py SpaceWx-Bench-Horizons.zip new-output new-receipt.json"
        )
    checked = main(Path(sys.argv[1]), Path(sys.argv[2]))
    receipt = (json.dumps(checked, indent=2, sort_keys=True) + "\n").encode()
    with Path(sys.argv[3]).open("xb") as dst:
        dst.write(receipt)
    print("Verified all results", hashlib.sha256(receipt).hexdigest())
