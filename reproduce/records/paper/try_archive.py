"""One dated forecast from Table 4. Run in the main checkout or kit, Python 3.11.

Use --plan-only to stop before opening any outcomes. Optional --full points
to the records study's output directory, e.g. rerun/results. See QUESTION.md.
"""

import argparse
import csv
import importlib
import io
import json
from pathlib import Path
import sys
from itertools import combinations

HERE = Path(__file__).resolve().parent
SRC = (
    HERE
    if (HERE / "lossbook.py").is_file()
    else HERE.parent.parent.parent / "experiments" / "records"
)
sys.path[:0] = [str(HERE), str(SRC)]
api = importlib.import_module("lossbook")
archive = importlib.import_module("preserve")

check = archive.check
sha = api.digest
ROW = b"2022-04-05,2022-04-05T13:45:00Z,1,peak,2022-04-08T23:00:00Z,31580\n"
GONE = ("2022-04-07", "2022-04-06")
SMALL = {
    "calendar": "dbfdb40e3f0687f7204733a8a3d1c0c28e79d40aa613120bedf604e0e0b1c322",
    "releases": "f7eed6ec20f13e3c0f7eb1bc2979f076a01068c3a4d7ee90269afa8e9e50d9fa",
    "truth": "c686eb82b979fce17da7cc3fb9a8153472abebca8a86f5f304d380f706dc8860",
}


def pinned(f, expected):
    data = f.read_bytes()
    check(sha(data) == expected, "different edition of " + f.name)
    return data


def component(f):
    return pinned(HERE / ("april-" + f + ".csv"), SMALL[f])


def exported(base, group, f):
    h = json.loads((SRC / "expected.json").read_bytes())[group][f]
    return pinned(base / group / f, h)


def ledgers(cal, offers):
    check(offers.count(ROW) == 1, "5 April")
    check(
        ROW.replace(b"04-05", b"04-02").replace(b"31580", b"31300") in offers, "2 April"
    )
    other = offers.replace(ROW, ROW.replace(b"31580", b"31300"))
    return [api.jsonbytes(api.seal(cal, v)) for v in (offers, other)]


def compact(curves, verified):
    a, b = curves
    changed = [k for k, (g, h) in enumerate(zip(a, b, strict=True)) if g != h]
    diff = [g - h for g, h in zip(a, b, strict=True)]
    check(all(0 <= i <= 280 for i in diff), "one-use bound")
    return dict(
        budgets=len(a),
        verified=verified,
        nominal_gains=[a[0], b[0]],
        first_nonpositive=[
            next((i for i, x in enumerate(c) if x <= 0), None) for c in curves
        ],
        different_budgets=changed,
        max_delta_total=max(diff),
        mean_delta_per_use_over_all_budgets=sum(diff) / len(a) / verified,
        mean_delta_per_use_on_changed_budgets=sum(diff) / len(changed) / verified
        if changed
        else None,
        curve_sha256=[sha(api.jsonbytes(c)) for c in curves],
    )


def single(stop):
    data = ledgers(component("calendar"), component("releases"))
    books = [archive.load(raw, sha(raw)) for raw in data]
    plan, extra = archive.plan(books[0], 2)
    check(
        len(extra) == 1 and extra[0][-2:] == ("2022-04-05", 31580), "one omitted value"
    )
    check(
        archive.plan(books[0], 1)[0]["can_restore_values"], "previous suffices for one"
    )
    result = dict(
        additional_values=extra,
        exposed_by=plan["example"]["lost"],
        verification_opened=False,
    )
    if stop:
        return result
    truth = component("truth")
    y = archive.outcomes(truth)
    records = [book["scheduled"][0] for book in books]
    ids = [k for t, k in books[0]["reached"]]
    check(
        len(ids) == 13 and records[0]["options"][:2] == records[1]["options"][:2],
        "common first two",
    )

    def direct(r, lost):
        v = y[r["task"], r["target"]]
        forecast = next((p for k, p in r["options"] if k not in lost), r["terminal"])
        return abs(r["reference"] - v) - abs(forecast - v)

    curves = [[], []]
    changed = [0] * 14
    count = 0
    for k in range(14):
        worst = [c[-1] if c else 10**18 for c in curves]
        for lost in combinations(ids, k):
            count += 1
            g, h = values = [direct(r, lost) for r in records]
            exposed = set(GONE).issubset(lost) and "2022-04-05" not in lost
            check(g - h == 280 * exposed, "direct paired difference")
            changed[k] += int(g != h)
            worst = [min(x, z) for x, z in zip(worst, values)]
        for c, w in zip(curves, worst):
            c.append(w)
    reports = [api.assess(raw, sha(raw), truth, GONE, 13) for raw in data]
    check(curves == [r["worst_gains"] for r in reports], "all scenarios")
    check(archive.compare(*books, 1, y)["same_gains"], "one missed release")
    witness = archive.compare(*books, 2, y)["witness"]
    check(
        witness["lost"] == GONE and [r["gain"] for r in reports] == [82, -198],
        "Table 4",
    )
    result.update(
        verification_opened=True,
        named_cases=count,
        changed_by_exact_size=changed,
        named_changes=sum(changed),
        named_gain_MW=[r["gain"] for r in reports],
        envelope=compact(curves, 1),
    )
    return result


def suffix(book, ys):
    """Independent check. Score predictions directly, partition by FIRST run.

    F[i][k] is the least gain from date i on, previous date available.
    G[i][k] applies after at least H consecutive missed publications.
    Try r<H misses then one success. After H misses enter G instead.
    """
    import numpy as np

    ids = [k for t, k in book["reached"]]
    where = {k: i for i, k in enumerate(ids)}
    n = len(ids)
    h = max(len(r["options"]) for r in book["scheduled"])
    gain = np.zeros((n, h + 1), dtype=np.int64)
    for r in book["scheduled"]:
        i = where[r["cutoff"][:10]]
        t = (r["task"], r["target"])
        opts = r["options"]
        check(
            [where[k] for k, _ in opts] == list(range(i, i - len(opts), -1)),
            "consecutive alternatives",
        )
        if t not in ys:
            continue
        for j in range(h + 1):
            p = opts[j][1] if j < len(opts) else r["terminal"]
            gain[i, j] += abs(r["reference"] - ys[t]) - abs(p - ys[t])
    F = np.zeros((n + 1, n + 1), dtype=np.int64)
    G = np.zeros_like(F)
    for i in reversed(range(n)):
        F[i] = gain[i, 0] + F[i + 1]
        G[i] = F[i]
        G[i, 1:] = np.minimum(G[i, 1:], gain[i, h] + G[i + 1, :-1])
        prefix = 0
        for r in range(1, min(h, n - i) + 1):
            prefix += gain[i + r - 1, r]
            if r == h or i + r == n:
                rest = G[i + r, :-r]
            else:
                rest = gain[i + r, 0] + F[i + r + 1, :-r]
            F[i, r:] = np.minimum(F[i, r:], prefix + rest)
    return list(map(int, F[0]))


def full(base):
    def adapter(f):
        return exported(base, "checks", "adapter/" + f + ".csv")

    dense = adapter("calendar")
    cal = b"".join(
        line
        for line in dense.splitlines(keepends=True)
        if line.startswith(b"use,")
        or line.split(b",", 1)[0].rsplit(b"-", 1)[1] in (b"2", b"7", b"13")
    )
    data = ledgers(cal, adapter("releases"))
    books = [archive.load(raw, sha(raw)) for raw in data]
    needs = [archive.plan(book, 2) for book in books]
    check(needs[0][0] == needs[1][0] and len(needs[0][1]) == 2918, "same omissions")
    check(
        sum(x != y for x, y in zip(needs[0][1], needs[1][1], strict=True)) == 1,
        "one value",
    )
    check(
        all(
            x["options"][:2] == y["options"][:2]
            for x, y in zip(books[0]["scheduled"], books[1]["scheduled"], strict=True)
        ),
        "all retained pairs",
    )
    truth = adapter("truth")
    ys = archive.outcomes(truth)
    check(archive.compare(*books, 1, ys)["same_gains"], "sparse singles")
    key = archive.compare(*books, 2, ys)["witness"]
    check(key["lost"] == GONE, "named sparse query")
    reports = [api.assess(raw, sha(raw), truth, GONE, 1461) for raw in data]
    curves = [r["worst_gains"] for r in reports]
    check(curves == [suffix(b, ys) for b in books], "independent minima")

    def stored(f):
        content = exported(base, "primary", f + ".csv")
        return [
            x
            for x in csv.DictReader(io.StringIO(content.decode()))
            if (x["panel"], x["scope"], x["contract"]) == ("GB3", "main", "P")
        ]

    [stress] = stored("stress")
    original = stored("curves")
    check(list(range(1462)) == [int(x["k"]) for x in original], "original grid")
    check(
        [2 * g for g in curves[0]]
        == [int(stress["initial2"]) - int(x["damage2"]) for x in original],
        "original envelope",
    )
    verified = int(stress["scored"])
    check(all(r["verified"] == verified for r in reports), "common scores")
    gains = [r["gain"] for r in reports]
    check(
        gains == [key["first_total_gain"], key["second_total_gain"]]
        and gains[0] - gains[1] == 280,
        "both histories",
    )
    return dict(
        uses=len(books[0]["scheduled"]),
        common_singles=1461,
        pins=[sha(d) for d in data],
        named_total_gains=gains,
        named_mean_delta_MW=280 / verified,
        envelope=compact(curves, verified),
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--plan-only", action="store_true", help="no verification files")
    modes.add_argument("--full", type=Path, help="output of the full records study")
    args = parser.parse_args()
    result = dict(single=single(args.plan_only))
    if args.full:
        result["sparse"] = full(args.full)
    sys.stdout.buffer.write(api.jsonbytes(result))


if __name__ == "__main__":
    main()
