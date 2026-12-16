"""Score an external release-by-lead ledger or a frozen D6 comparison.

Use integer gains (reference loss minus candidate loss). Read the data
contract in SCORING.md. Decisions and displayed fractions are exact.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import argparse
import math
from fractions import Fraction as R
import numpy as np
from protocol import PANELS, SCOPES, D, require, csv_in, dump, write, number
from optimize import Table, axis, weights

HEADER = ("release", "lead", "verified", "gains", "history")


def parse(raw):
    tokens = raw.split("|")
    require(
        all(v == str(int(v)) and abs(int(v)) < 2**58 for v in tokens),
        "integer gains only",
    )
    return tuple(map(int, tokens))


def ledger(b, mode, scale=1, common=(), cap=0):
    require(
        mode in ("T", "P", "runs") and (cap == 0 or mode == "runs" and 0 < cap <= 64),
        "contract and cap",
    )
    require(type(scale) is int and scale > 0, "units per physical score")
    items = {}
    for row in csv_in(b):
        require(
            tuple(row) == HEADER and all(isinstance(v, str) for v in row.values()),
            "CSV fields",
        )
        d, h = row["release"], int(row["lead"])
        require(
            str(D(d)) == d and row["lead"] == str(h) and h > 0 and (d, h) not in items,
            "release date / lead",
        )
        vals = parse(row["gains"])
        scored = row["verified"]
        require(
            scored in ("1", "0") and (scored == "1" or not any(vals)),
            "unverified row must contribute zero",
        )
        prev = row["history"]
        require((mode == "P" or not prev) and len(vals) <= 65, "prior or run depth")
        items[d, h] = (int(scored), vals, prev)
    ids = tuple(sorted(set(d for d, h in items)))
    leads = tuple(sorted(set(h for d, h in items)))
    n, m = len(ids), len(leads)
    require(n > 0 and m > 0 and n * m == len(items), "one entry per release and lead")
    common = tuple(common or (0,) * m)
    require(
        len(common) == m and all(type(v) is int and v >= 0 for v in common),
        "extra common counts",
    )
    counts = tuple(
        c + sum(items[d, h][0] for d in ids) for h, c in zip(leads, common, strict=True)
    )
    idx = {d: i for i, d in enumerate(ids)}
    nominal = np.zeros((n, m), np.int64)
    if mode == "P":
        memory = np.zeros((n, 8, m), np.int64)
    if mode == "runs":
        depth = max(len(vals) - 1 for _, vals, _ in items.values())
        require(depth > 0 and cap <= depth, "a run table needs a fallback value")
        memory = np.zeros((n, (cap or depth) + 1, m), np.int64)
    for i, d in enumerate(ids):
        for j, h in enumerate(leads):
            _, vec, prev = items[d, h]
            nominal[i, j] = vec[0]
            if mode == "P":
                require(
                    len(vec) == (2 if prev else 1), "gain when earlier input is absent"
                )
                memory[i, :, j] = vec[0]
                if prev:
                    require(
                        prev in idx and 1 <= i - idx[prev] <= 3,
                        "history must be one of the previous three exposed IDs",
                    )
                    bit = 1 << (i - idx[prev] - 1)
                    for mask in range(8):
                        if mask & bit:
                            memory[i, mask, j] = vec[1]
            elif mode == "runs":
                require(len(vec) == depth + 1, "equal depth across the service")
                memory[i, :, j] = vec[: memory.shape[1]]
            else:
                require(len(vec) == 1, "T needs one nominal gain")
    if mode == "T":
        return Table(ids, leads, counts, scale, nominal)
    return Table(
        ids,
        leads,
        counts,
        scale,
        nominal,
        "runs" if mode == "runs" else "memory",
        memory,
        cap,
    )


def normalize(x):
    s = sum(x)
    require(s > 0 and min(x) >= 0, "nonnegative priorities with a positive sum")
    return tuple(R(v, s) for v in x)


def coeff(t, priority):
    q = tuple(R(v, n) for v, n in zip(priority, t.counts, strict=True))
    den = math.lcm(*(v.denominator for v in q))
    return weights(tuple(int(a * den) for a in q))


def mean(t, joint, priority):
    return sum(
        w * R(v, n * t.scale) for w, v, n in zip(priority, joint, t.counts, strict=True)
    )


def query(t, k, priority):
    q = coeff(t, priority)
    _, mask = t.solve(q, k, True)
    joint = t.replay(mask)
    return mean(t, joint, priority), joint, mask


def record(t, value, joint, mask):
    return dict(
        exact=str(value),
        score=number(value),
        integer_lead_totals=list(joint),
        missing=[t.ids[i] for i in mask],
    )


def score(t, k, priority=(), floor=R(0)):
    require(0 <= k <= t.n and floor >= 0, "budget or minimum improvement")
    center = normalize(tuple(map(R, priority)) or t.counts)
    require(len(center) == t.m, "one priority per ascending lead")
    floor = R(floor)
    value, vec, idx = query(t, k, center)
    output = dict(
        reports=t.n,
        budget=k,
        leads=list(t.leads),
        verified=list(t.counts),
        scale=t.scale,
        center=list(map(str, center)),
        minimum_required=str(floor),
        center_worst=record(t, value, vec, idx),
        strict=value > floor,
    )
    individual = {}
    failed = []
    for j, h in enumerate(t.leads):
        p = axis(t.m, j)
        worst, joint, mask = query(t, k, p)
        block = dict(worst=record(t, worst, joint, mask), strict=worst > floor)
        individual[str(h)] = block
        if value <= floor or worst > floor:
            continue
        last = R(2)
        while True:
            start = mean(t, joint, center) - floor
            end = mean(t, joint, p) - floor
            require(start > 0 >= end, "candidate truncation")
            f = start / (start - end)
            require(0 < f < last, "threshold descent")
            toward = tuple((1 - f) * w + f * v for w, v in zip(center, p, strict=True))
            z, witness, omit = query(t, k, toward)
            require(z <= floor, "feasible boundary")
            if z == floor:
                block["boundary"] = dict(
                    redistributed=str(f),
                    final_share=str(toward[j]),
                    final_weights=list(map(str, toward)),
                    witness=record(t, z, witness, omit),
                )
                failed.append((f, h))
                break
            last = f
            joint, mask = witness, omit
    output["individual"] = individual
    if value <= floor:
        output["status"] = "fails"
        output["redistribution"] = "0"
    elif not failed:
        output["status"] = "all"
        output["redistribution"] = None
    else:
        f = min(a for a, h in failed)
        output.update(
            status="mixed",
            redistribution=str(f),
            critical=[h for a, h in failed if a == f],
        )
    return output


def main():
    p = argparse.ArgumentParser(description=__doc__)
    spec = p.add_mutually_exclusive_group(required=True)
    spec.add_argument("--csv", type=Path)
    spec.add_argument("--panel", choices=PANELS)
    p.add_argument("--scope", choices=SCOPES)
    p.add_argument("--budget", type=int, required=True)
    p.add_argument("--contract", choices=("T", "P", "runs"), required=True)
    p.add_argument("--cap", type=int, default=0)
    p.add_argument("--scale", type=int)
    p.add_argument("--common")
    p.add_argument(
        "--shares", help="relative weights in ascending lead order, e.g. 3,1,1"
    )
    p.add_argument("--floor", type=R, default=R(0))
    p.add_argument("--out", type=Path)
    args = p.parse_args()
    if args.panel:
        require(
            args.contract != "runs"
            and not args.cap
            and args.common is None
            and args.scale is None,
            "panel fixes the contract family, extra counts and units",
        )
        from radio import all_panels

        t = all_panels()[args.panel].boards(args.scope or "triples")[
            int(args.contract == "P")
        ]
    else:
        require(args.scope is None, "scope is for a published panel")
        common = () if args.common is None else tuple(map(int, args.common.split(",")))
        t = ledger(
            args.csv.read_bytes(),
            args.contract,
            1 if args.scale is None else args.scale,
            common,
            args.cap,
        )
    shares = () if args.shares is None else tuple(map(R, args.shares.split(",")))
    result = score(t, args.budget, shares, args.floor)
    if args.out is None:
        print(dump(result).decode(), end="")
    else:
        write(args.out, dump(result))
        print(args.out, result["status"], "minimum", result["center_worst"]["exact"])


if __name__ == "__main__":
    main()
