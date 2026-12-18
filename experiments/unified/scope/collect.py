"""Aggregate the five windows without mixing scores or adding nested pools."""

from pathlib import Path
import csv, sys
from collections import defaultdict
from itertools import combinations


def read(f):
    with Path(f).open(encoding="utf8", newline="") as g:
        return list(csv.DictReader(g))


def write(f, rows):
    with Path(f).open("x", newline="", encoding="utf8") as g:
        w = csv.DictWriter(g, fieldnames=list(rows[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


def strict(r):
    return r["state"] in ["a", "b"]


def collect(src, d):
    d.mkdir()
    for table in [
        "calendar",
        "pairs",
        "summary",
        "checks",
        "scores",
        "coverage",
        "services",
        "scenarios",
    ]:
        files = [
            p
            for root in src
            for p in root.glob(table + "_T*.csv")
            if len(src) == 1 or (root == src[-1]) == ("_T2_" in p.name)
        ]
        assert len(files) == 5
        write(
            d / (table + ".csv"),
            [r for f in sorted(files, key=lambda f: f.name) for r in read(f)],
        )
    chk = read(d / "checks.csv")
    pairs = read(d / "pairs.csv")
    assert len(pairs) * 2 == sum(int(r["replayed"]) for r in chk)
    names = defaultdict(list)
    core = defaultdict(list)
    for r in read(d / "services.csv"):
        k = r["task"], r["period"]
        names[k].append(r["name"])
        if r["reference"] == "1":
            core[k].append(r["name"])
    cases = defaultdict(dict)
    rows = []
    refs = []
    for r in pairs:
        code, y = r["task"], r["period"]
        cases[code, y, r["metric"], r["pct"], r["runs"]][r["a"], r["b"]] = r
        if (
            r["a"] in core[code, y]
            and r["b"] not in core[code, y]
            and (r["pct"], r["runs"]) == ("5", "2")
        ):
            refs.append(r)
    write(d / "references.csv", refs)
    for (code, y, m, p, runs), tbl in cases.items():
        base = cases[code, y, m, "5", "2"]
        use = [k for k in tbl if k[1] in core[code, y]]
        assert len(use) == len(list(combinations(core[code, y], 2)))
        keep = [k for k in use if strict(base[k])]
        more = [k for k in keep if base[k]["separate"] not in ["a", "b"]]
        other = cases[code, y, "MAE" if code == "T3" else "H", p, runs]
        same = [k for k in use if strict(other[k]) and strict(tbl[k])]

        def count(keys):
            return sum(tbl[k]["state"] == base[k]["state"] for k in keys)

        if p == "5" and runs != "1":
            assert all(
                int(tbl[k]["low"])
                <= int(base[k]["low"])
                <= int(base[k]["high"])
                <= int(tbl[k]["high"])
                for k in tbl
            )
        rows.append(
            dict(
                task=code,
                period=y,
                metric=m,
                pct=p,
                runs=runs,
                pairs=len(use),
                independent=sum(tbl[k]["separate"] in ["a", "b"] for k in use),
                strict=sum(strict(tbl[k]) for k in use),
                reference=len(keep),
                reference_kept=count(keep),
                reference_extras=len(more),
                extras_kept=count(more),
                also_primary=len(same),
                opposite_to_primary=sum(
                    tbl[k]["state"] != other[k]["state"] for k in same
                ),
            )
        )
    write(d / "tracking.csv", rows)
    # Compare the same pairs under two scoring rules, holding every other setting fixed.
    contrasts = []
    for code, y in names:
        for m, other in {
            "T1": [("H", "Brier"), ("H", "U48")],
            "T2": [("H", "Brier"), ("dayBrier", "Brier"), ("H", "dayErrors")],
            "T3": [("MAE", "MSE")],
        }[code]:
            for (t, z, score, p, r), tbl in list(cases.items()):
                if (t, z, score) != (code, y, m):
                    continue
                alt = cases[code, y, other, p, r]
                ks = list(combinations(core[code, y], 2))
                a = {k for k in ks if strict(tbl[k])}
                b = {k for k in ks if strict(alt[k])}
                rev = sorted(k for k in a & b if tbl[k]["state"] != alt[k]["state"])
                contrasts.append(
                    dict(
                        task=code,
                        period=y,
                        first=m,
                        second=other,
                        pct=p,
                        runs=r,
                        pairs=len(ks),
                        first_only=len(a - b),
                        second_only=len(b - a),
                        same=len(a & b) - len(rev),
                        opposite=len(rev),
                        neither=len(ks) - len(a | b),
                        reversals=" ".join(i + "/" + j for i, j in rev),
                    )
                )
    write(d / "contrasts.csv", contrasts)
    intact = defaultdict(list)
    for r in read(d / "scores.csv"):
        intact[r["task"], r["period"], r["metric"]].append(int(r["value"]))
    group = defaultdict(list)
    for r in read(d / "scenarios.csv"):
        group[
            tuple(
                r[k]
                for k in ["task", "period", "metric", "pct", "runs", "shape", "lag"]
            )
        ].append(r)
    diag = []
    for key, batch in group.items():
        code, y, m, p, r, s, lag = key
        pool = core[code, y]
        b = intact[code, y, m]
        idx = list(combinations(range(len(pool)), 2))
        masks = [list(map(int, v["values"].split())) for v in batch]
        assert all(len(z) == len(b) for z in masks)
        diff = [[(v[i] - v[j]) for v in masks] for i, j in idx]

        def flips(i, j, a):
            return any(x * (b[i] - b[j]) < 0 for x in a)

        diag.append(
            dict(
                task=code,
                period=y,
                metric=m,
                pct=p,
                runs=r,
                shape=s,
                lag=lag,
                placements=len(batch),
                pairs=len(idx),
                intact_leads=sum(b[i] != b[j] for i, j in idx),
                lost_including_ties=sum(
                    any(x * (b[i] - b[j]) <= 0 for x in a)
                    for (i, j), a in zip(idx, diff)
                    if b[i] != b[j]
                ),
                flipped=sum(flips(i, j, a) for (i, j), a in zip(idx, diff)),
                changed_scores=sum(
                    z[i] != b[i] for z in masks for i in range(len(pool))
                ),
            )
        )
    write(d / "placement.csv", diag)
    print(
        "pairs, replay, prior, scenario scores",
        len(pairs),
        len(pairs) * 2,
        sum(int(r["prior_matches"]) for r in chk),
        sum(map(len, group.values())),
    )


if __name__ == "__main__":
    collect([Path(p) for p in sys.argv[1:-1]], Path(sys.argv[-1]))
