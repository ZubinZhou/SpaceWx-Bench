"""Independently verify a linked and anonymous witness, including optimality at k."""

from collections import defaultdict
from decimal import Decimal
from heapq import nlargest
from pathlib import Path
import argparse
import csv
import json
import re


def need(ok, why):
    if not ok:
        raise ValueError(why)


def optimum(groups, k):
    # For a given count j in a group, choose the j best signed entries
    # independently in each column. Use dynamic programming to allocate k.
    best = [0] * (k + 1)
    for rows in groups.values():
        c = min(k, len(rows))
        erased = [0] * (c + 1)
        for col in zip(*rows, strict=True):
            subtotal = 0
            for j, x in enumerate(nlargest(c, col), 1):
                subtotal += x
                erased[j] += subtotal
        best = [max(best[b - j] + erased[j] for j in range(min(b, c) + 1)) for b in range(k + 1)]
    return best[-1]


def verify(source, proof, k, profile=None):
    tables, ref = defaultdict(list), {}
    with source.open("r", encoding="utf8", newline="") as f:
        reader = csv.reader(f, strict=True)
        header = next(reader, [])
        valid = re.compile(r"[a-zA-Z0-9][a-zA-Z0-9.:_-]{0,127}").fullmatch
        need(
            3 <= len(header) <= 1026
            and header[:2] == ["file", "group"]
            and len(header) == len(set(header))
            and all(map(valid, header)),
            "Schema",
        )
        for r in reader:
            need(len(r) == len(header) and valid(r[0]) and valid(r[1]), "Input row")
            need(r[0] not in ref, "Repeated file")
            need(
                all(re.fullmatch(r"-?[0-9]{1,15}(\.[0-9]{1,10})?", v) for v in r[2:]), "Input value"
            )
            gains = [int(Decimal(v).scaleb(10)) for v in r[2:]]
            tables[r[1]].append(gains)
            ref[r[0]] = (r[1], gains)
    n = len(header) - 2
    need(ref and type(k) is int and 0 <= k <= len(ref), "Budget")
    rows = [sum(v) for group, v in ref.values()]
    baseline = sum(rows)
    if profile is not None:
        value = json.loads(profile.read_bytes())
        need(
            isinstance(value, dict)
            and all(type(value.get(k)) is int for k in ("scheduled", "exposed", "nominal_ticks"))
            and isinstance(value.get("positive_totals_ticks"), list)
            and all(type(v) is int for v in value["positive_totals_ticks"]),
            "Profile types",
        )
        need(
            value
            == {
                "scheduled": n * len(ref),
                "exposed": len(ref),
                "nominal_ticks": baseline,
                "positive_totals_ticks": sorted((v for v in rows if v > 0), reverse=True),
            },
            "Inexact profile",
        )
    opt = {"linked": sum(nlargest(k, (v for v in rows if v > 0))), "anonymous": optimum(tables, k)}
    order = {(name, g, str(i + 1)) for name in opt for g in tables for i in range(len(tables[g]))}
    left = {(name, f, j) for name in opt for f in ref for j in range(n)}
    missed = {c: 0 for c in opt}
    lost = {c: 0 for c in opt}
    with proof.open("r", encoding="utf8", newline="") as f:
        reader = csv.reader(f, strict=True)
        expected = [
            "case",
            "group",
            "rank",
            "late",
            "sum_ticks",
            *["source_" + x for x in header[2:]],
        ]
        need(next(reader, None) == expected, "Witness columns")
        for row in reader:
            need(len(row) == n + 5, "Witness width")
            case, group, rank, late, ticks, *src = row
            marker = case, group, rank
            need(
                marker in order and late in ("0", "1"), "Missing, repeated or invalid witness rank"
            )
            order.remove(marker)
            if case == "linked":
                need(len(set(src)) == 1, "Split recorded file")
            total = 0
            for j, key in enumerate(src):
                need((case, key, j) in left and ref[key][0] == group, "Membership")
                left.remove((case, key, j))
                total += ref[key][1][j]
            need(str(total) == ticks, "Row sum")
            missed[case] += int(late)
            lost[case] += int(late) * total
    need(not order and not left, "Incomplete permutation")
    need(
        max(missed.values()) <= k and lost == opt,
        "The witness does not attain the optimum within budget",
    )
    return {
        name: {
            "mean": (baseline - v) / (10**10 * n * len(ref)),
            "ticks": baseline - v,
            "late": missed[name],
        }
        for name, v in opt.items()
    }


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("inputs", type=Path)
    p.add_argument("witness", type=Path)
    p.add_argument("-k", type=int, required=True)
    p.add_argument("--profile", type=Path, help="Check the reduced summary for all budgets")
    args = p.parse_args()
    print(json.dumps(verify(args.inputs, args.witness, args.k, args.profile), indent=2))
