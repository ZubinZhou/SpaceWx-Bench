"""Verify history effects by allocating pair costs at the earlier of the two dates."""

from collections import defaultdict, Counter
from zipfile import ZipFile
from datetime import date, timedelta
import io
import csv
from itertools import combinations
from fractions import Fraction
import numpy as np
from independent import BASE, read, columns, ok, compare, erode, first
from check_main import check_fields, keyed


def reverse(single, edges):
    n = len(single)
    neg = -(1 << 55)
    dp = np.full((8, n + 1), neg, dtype=np.int64)
    dp[0, :] = 0
    work = dp.copy()
    for i in range(n - 1, -1, -1):
        # Other direction. New MSB is the current day and LSB is furthest ahead.
        for state in range(4):
            u = dp[state * 2]
            v = dp[state * 2 + 1]
            np.maximum(u, v, out=work[state])
            extra = sum(int(edges[i, j]) for j in range(2) if state & (2 >> j))
            work[state + 4, 1:] = (
                np.maximum(u[:-1], v[:-1] + edges[i, 2]) + single[i] + extra
            )
        dp, work = work, dp
    return dp.max(0).tolist()


def short(counts=False):
    from solar_history import quadratic

    rng = np.random.default_rng(4014)
    tally = 0
    for n in range(1, 12):
        for run in range(3):
            single = rng.integers(-10, 11, size=n, dtype=np.int64)
            adj = np.zeros((n, n), dtype=np.int64)
            up = np.zeros((n, 3), dtype=np.int64)
            down = up.copy()
            for i in range(n):
                for j in range(i + 1, min(n, i + 4)):
                    x = int(rng.integers(-12, 13)) if run else 0
                    adj[i, j] = up[i, j - i - 1] = down[j, j - i - 1] = x

            def obj(s, single=single, adj=adj):
                return sum(single[k] for k in s) + sum(
                    adj[i, j] for i, j in combinations(s, 2)
                )

            brute = [
                max(obj(s) for s in combinations(range(n), k)) for k in range(n + 1)
            ]
            tally += 2**n
            calculated, hit = quadratic(single, down)
            ok(
                calculated
                == np.maximum.accumulate(brute).tolist()
                == reverse(single, up),
                "quadratic",
            )
            for k, v in enumerate(calculated):
                s = hit(k)
                ok(len(s) <= k and obj(s) == v, "quadratic set")
    return tally


def solar_check(main, extra):
    with ZipFile(BASE / "inputs.zip") as z:

        def fetch(f):
            return list(csv.DictReader(io.StringIO(z.read(f + ".csv").decode())))

        y = {r["day"]: int(r["flux"]) * 2 for r in fetch("target") if r["flux"]}
        sources = {p: fetch(p + "-base") for p in ("N96", "B01", "B13", "N15", "N24")}
    ix = "panel scope"
    stress = columns(extra, "solar", ix)
    coeff = keyed(read(extra, "solar_terms"), ix)
    curves = keyed(read(extra, "solar_curves"), ix)
    masks = keyed(read(extra, "solar_sets"), ix)
    grid = keyed(read(extra, "solar_grid"), ix)
    result = Counter()
    for p, rows in sources.items():
        entries = defaultdict(list)
        prior = {}
        dates = {}
        all_count = 0
        for r in rows:
            t = date.fromisoformat(r["target"])
            h = int(r["step"])
            d = t - timedelta(h - int(p[0] == "B"))
            ok(str(d) == r["day"], "target join")
            all_count += int(str(t) in y)
            if r["active"] == "0":
                continue
            flag = r["observation"]
            ok(
                flag == r["forecast"] and dates.setdefault(d, flag) == flag,
                "file identity",
            )
            if r["history"]:
                prev = d - timedelta(h)
                ok(
                    dates.setdefault(prev, r["history"]) == r["history"],
                    "prior identity",
                )
                prior[d, h] = prev
            if str(t) not in y:
                continue
            x, f = int(r["x"]), int(r["raw"])
            y0 = y[str(t)]
            original = abs(x - y0) - abs(int(r["direction"]) - y0)
            difference = abs(x - y0) - abs((x + f) // 2 - y0)
            if (d, h) not in prior:
                ok(difference == original, "missing history")
            entries[d].append((h, original, difference, x))
        good = sorted(d for d, v in entries.items() if len(v) == 3)
        vec = np.asarray([[g for _, g, _, _ in sorted(entries[d])] for d in good])
        result["metadata_entries"] += check_fields(
            main, p, good, [entries[d][0][3] for d in good], vec
        )
        for scope, ids in (("triples", good), ("calendar", sorted(dates))):
            index = (p, scope)
            n = len(ids)
            denom = all_count if scope == "calendar" else 3 * n
            positions = {d: i for i, d in enumerate(ids)}
            now = np.zeros(n, dtype=np.int64)
            reuse = np.zeros(n, dtype=np.int64)
            forward = np.zeros((n, 3), dtype=np.int64)
            for i, d in enumerate(ids):
                for h, a, b, _ in entries[d]:
                    now[i] += a
                    if prior.get((d, h)) in positions:
                        j = positions[prior[d, h]]
                        reuse[j] += a - b
                        forward[j, i - j - 1] += b - a
            nominal = int(now.sum())
            marg = now + reuse
            base = erode(now)
            approx = erode(marg)
            exact = reverse(marg, forward)
            for i, (d, row) in enumerate(zip(ids, coeff[index], strict=True)):
                compare(
                    row,
                    batch=d,
                    id=dates[d],
                    transient2=now[i],
                    single2=marg[i],
                    **{
                        "lag" + str(j): forward[i - j, j - 1] if i >= j else 0
                        for j in range(1, 4)
                    },
                )
            for i, r in enumerate(curves[index]):
                compare(
                    r,
                    k=i,
                    T2=nominal - base[i],
                    singles2=nominal - approx[i],
                    P2=nominal - exact[i],
                )
            ok(len(curves[index]) == n + 1, "solar scores")
            for row in masks[index]:
                gone = set(date.fromisoformat(x) for x in row["dates"].split("/") if x)
                ok(gone <= set(ids) and len(gone) <= int(row["k"]), "mask source")
                value = sum(
                    b if prior.get((d, h)) in gone else a
                    for d in ids
                    if d not in gone
                    for h, a, b, x in entries[d]
                )
                compare(row, lost=len(gone), remaining2=value)
                ok(value == nominal - exact[int(row["k"])], "solar set")
                result["solar_sets"] += 1
            for r in grid[index]:
                q = int(r["percent"])
                k = n * q // 100
                survival = Fraction(100 - q, 100)
                expected = survival * (nominal - Fraction(q, 100) * int(reuse.sum()))
                compare(
                    r,
                    k=k,
                    iid_T=nominal * survival / (2 * denom),
                    iid_P=expected / (2 * denom),
                    transient=Fraction(nominal - base[k], 2 * denom),
                    singles=Fraction(nominal - approx[k], 2 * denom),
                    persistent=Fraction(nominal - exact[k], 2 * denom),
                )
            compare(
                stress[index],
                batches=n,
                scored=denom,
                initial2=nominal,
                transient=first(base, nominal),
                singles=first(approx, nominal),
                persistent=first(exact, nominal),
                altered_singles=np.count_nonzero(reuse),
                pair_terms=np.count_nonzero(forward),
            )
            result["solar_increments"] += n * 5
            result["solar_curves"] += 1
            result["solar_budgets"] += n + 1
    return result
