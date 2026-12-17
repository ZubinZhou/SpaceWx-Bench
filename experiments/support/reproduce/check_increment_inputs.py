"""Exercise all four alternatives on artificial posting calendars, without observations."""

import argparse
from itertools import product
from datetime import datetime, timedelta
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from increment import four
from bulletins import EDGES, stamp, need
from value_rules import decimal_value


def test():
    slots = [datetime(2001, 12, 30, 0, 30) + timedelta(hours=12 * j) for j in range(4)]
    deadline = [stamp(t + timedelta(minutes=1)) for t in slots]
    backup = 2.0
    count = overlap = no_new = rejected = 0
    for lag in product([None, -59, 0, 60, 61, 43260, 43261, 129661], repeat=4):
        stream = [
            (stamp(s + timedelta(seconds=x)), j + 1.0) if x is not None else None
            for j, (s, x) in enumerate(zip(slots, lag))
        ]
        for j, i in EDGES:
            actual = four(stream, deadline, j, i, backup)
            # Independent release masks in seconds since the first slot.
            a = {
                u
                for u, x in enumerate(lag)
                if x is not None and u <= i and 43200 * u + x <= 43200 * i + 60
            }
            b = {
                u
                for u, x in enumerate(lag)
                if x is not None and u <= i and 43200 * u + x <= 43200 * j + 60
            }
            new = {
                u
                for u, x in enumerate(lag)
                if x is not None and i < u <= j and 43200 * u + x <= 43200 * j + 60
            }
            ref = [max(q, default=-1) for q in (a, b, a | new, b | new)]
            need(
                list(actual) == [(k, k + 1.0 if k >= 0 else backup) for k in ref], "Release choice"
            )
            # Mutate future and post-deadline values. An observed prefix cannot change.
            other = [
                (x[0], 9.0) if x and (h > j or x[0] > deadline[j]) else x
                for h, x in enumerate(stream)
            ]
            need(four(other, deadline, j, i, backup) == actual, "Future posting leak")
            only_early = [
                (x[0], 8.0) if x and (h > i or x[0] > deadline[i]) else x
                for h, x in enumerate(stream)
            ]
            need(four(only_early, deadline, j, i, backup)[0] == actual[0], "Earlier decision leak")
            count += 1
            overlap += int(bool(b - a and new))
            if not new:
                need(actual[1] == actual[3] and actual[0] == actual[2], "No new issue")
                no_new += 1
    for upper in [1, 9, 400, None]:
        good = "1" if upper is None else str(upper)
        need(decimal_value(good, upper) == int(good), "Upper edge")
        need(decimal_value("2.5e-1", upper) == 0.25 and decimal_value("-.0", upper) == 0, "Decimal")
        for value in [
            "",
            "NaN",
            "-1e-400",
            "1e-400",
            "１",
            "+ 1",
            "0.0_5",
            "1e500",
            "0" * 65,
            "1e" + "9" * 42,
            "0xA",
        ] + ([str(upper) + ".00000000000000001"] if upper else []):
            try:
                decimal_value(value, upper)
            except ValueError:
                rejected += 1
            else:
                raise ValueError("Unrepresentable or invalid number accepted")
    need(count == 16384 and overlap and no_new and rejected == 47, "Test scope")
    return dict(
        status="passed",
        edges=count,
        simultaneous=overlap,
        no_new=no_new,
        mutations=count * 2,
        decimals_rejected=rejected,
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("report", type=Path)
    a = p.parse_args()
    report = test()
    with a.report.open("x", encoding="utf8", newline="\n") as f:
        json.dump(report, f, indent=2)
        f.write("\n")
    print(report)
