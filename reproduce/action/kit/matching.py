"""When do group-level, lead-specific paired losses suffice? Standard library only.

CSV header: file,group,lead1,lead2,... . Each cell is old loss minus updated loss.
Every file must contribute one gain at EVERY lead. A late file takes all of those
gains to zero. Keep groups fixed and compare real links with any within-group
matching. The witness refers to loss records, not interchangeable input products.
This program uses no dates, labels, model fitting, randomization or network.
"""

from collections import defaultdict
from itertools import accumulate
from pathlib import Path
import argparse
import csv
import json
import re

UNIT = 10**10


def check(ok, label):
    if not ok:
        raise ValueError(label)


def tick(s):
    check(
        re.fullmatch(r"-?\d{1,15}(?:\.\d{1,10})?", s, flags=re.ASCII),
        "Supply a signed decimal per scheduled cell, up to ten places. No gaps.",
    )
    left, _, right = s.lstrip("-").partition(".")
    return (-1 if s[0] == "-" else 1) * int(left + right.ljust(10, "0"))


def read(source):
    valid = re.compile(r"[a-zA-Z0-9][a-zA-Z0-9.:_-]{0,127}").fullmatch
    reader = csv.reader(source, strict=True)
    cols = next(reader, [])
    check(
        3 <= len(cols) <= 1026
        and cols[:2] == ["file", "group"]
        and len(set(cols)) == len(cols)
        and all(map(valid, cols)),
        "Header",
    )
    groups, files = defaultdict(dict), set()
    for row in reader:
        check(len(row) == len(cols), "A rectangular schedule is required")
        name, group, *entries = row
        check(valid(name) and valid(group) and name not in files, "Bad or repeated file key")
        files.add(name)
        groups[group][name] = tuple(map(tick, entries))
    check(files, "Empty roster")
    return cols[2:], groups


def indices(files, j):
    return sorted(files, key=lambda key: (-files[key][j], key))


def pool(groups, n):
    # A record is (signed sum, group, rank, tuple of original keys).
    given, anonymous = [], []
    for group, files in groups.items():
        ordering = [indices(files, h) for h in range(n)]
        for rank, name in enumerate(sorted(files)):
            given.append((sum(files[name]), group, rank, (name,) * n))
            keys = tuple(ordering[h][rank] for h in range(n))
            score = sum(files[key][h] for h, key in enumerate(keys))
            anonymous.append((score, group, rank, keys))

    def order(item):
        return (-item[0], item[1], item[2])

    return sorted(given, key=order), sorted(anonymous, key=order)


def curve(rows):
    # Use the identities of ties only to make a reproducible witness.
    start = sum(r[0] for r in rows)
    return [start - x for x in accumulate((max(0, r[0]) for r in rows), initial=0)]


def describe(series, k, den):
    return {
        "first_nonpositive": next((i for i, gain in enumerate(series) if gain <= 0), None),
        "first_negative": next((i for i, gain in enumerate(series) if gain < 0), None),
        "minimum_mean": series[k] / den,
        "remaining_ticks": series[k],
        "strictly_positive": series[k] > 0,
    }


def evaluate(cols, groups, k, dest=None, profile=None):
    given, alternative = pool(groups, len(cols))
    n = len(given)
    check(
        isinstance(k, int) and not isinstance(k, bool) and 0 <= k <= n, "Budget outside the roster"
    )
    g, a = curve(given), curve(alternative)
    check(a[0] == g[0] and all(v <= u for v, u in zip(a, g, strict=True)), "Invalid bound")
    disagree = [i for i, (x, y) in enumerate(zip(g, a)) if x > 0 >= y]
    denom = n * len(cols) * UNIT
    if profile is not None:
        # At these fixed weights the positive file sums are the successive
        # drops of the curve in ticks. No lead, date or version ID is needed.
        reduced = {
            "scheduled": n * len(cols),
            "exposed": n,
            "nominal_ticks": g[0],
            "positive_totals_ticks": [x - y for x, y in zip(g, g[1:]) if x > y],
        }
        with profile.open("x", encoding="ascii", newline="") as f:
            json.dump(reduced, f, indent=2, sort_keys=True)
            f.write("\n")
    if dest is not None:
        with dest.open("x", encoding="utf8", newline="") as stream:
            w = csv.writer(stream, lineterminator="\n")
            w.writerow(
                ["case", "group", "rank", "late", "sum_ticks", *["source_" + s for s in cols]]
            )
            for title, rows in (("linked", given), ("anonymous", alternative)):
                for i, (total, group, rank, keys) in enumerate(rows):
                    w.writerow([title, group, rank + 1, int(total > 0 and i < k), total, *keys])
    return {
        "files": n,
        "groups": len(groups),
        "leads": cols,
        "k": k,
        "divisor": denom,
        "linked": describe(g, k, denom),
        "anonymous": describe(a, k, denom),
        "disagreement_budgets_inclusive": [disagree[0], disagree[-1]] if disagree else [],
    }


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("csv", type=Path)
    p.add_argument("-k", type=int, required=True, help="Maximum number of files that may be late")
    p.add_argument(
        "--witness", type=Path, help="New CSV of the two complete matchings and late flags"
    )
    p.add_argument(
        "--profile", type=Path, help="New JSON of sufficient sums for this fixed decision"
    )
    args = p.parse_args()
    with args.csv.open(encoding="utf8", newline="") as source:
        leads, group_map = read(source)
    print(json.dumps(evaluate(leads, group_map, args.k, args.witness, args.profile), indent=2))
