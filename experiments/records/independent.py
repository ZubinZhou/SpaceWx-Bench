"""Reference GB calculation using published rows, not the issue/scoring modules."""

from collections import defaultdict
import csv
from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path
from fractions import Fraction
import numpy as np
from check_data import inputfiles, ledger, carry, required as ok
from check_algorithm import reference

BASE = Path(__file__).resolve().parent
A = date(2022, 1, 1)
B = date(2026, 1, 1)
DAY = timedelta(days=1)
GRID = (0, 1, 5, 10, 25, 100)
OPTIONS = (0, 2, 4, 7, 10, 13, 50)
DENSE = tuple(range(2, 14))
FEW = (2, 7, 13)


def read(root, f):
    with (root / (f + ".csv")).open(encoding="utf8", newline="") as fp:
        return list(csv.DictReader(fp))


def columns(root, f, index):
    data = read(root, f)
    out = {tuple(r[k] for k in index.split()): r for r in data}
    ok(len(out) == len(data), f + " index")
    return out


def text(v):
    if isinstance(v, (float, Fraction)):
        return f"{float(v):.8f}"
    return "" if v is None else str(v)


def compare(row, **vals):
    for key, value in vals.items():
        if row[key] != text(value):
            raise ValueError((key, row[key], value, list(row.values())[:4]))


@dataclass
class Archive:
    values: dict
    targets: dict
    minimum: dict
    starts: tuple
    emergency: dict
    reserve: dict

    def part(
        self, start=A, end=B, leads=DENSE, omit=None, complete=False, feedback=None
    ):
        calls = [d for d in self.starts if start <= d < end and d.year != omit]
        if complete:
            calls = [
                d for d in calls if all(d + h * DAY in self.targets for h in leads)
            ]
        ids = [d for d in calls if d in self.values]
        facts = []
        for d in calls:
            for h in leads:
                t = d + h * DAY
                path = tuple(
                    (t - i * DAY, self.values[t - i * DAY][t])
                    for i in range(h, 15)
                    if t - i * DAY in self.values
                )
                if feedback and t in self.targets:
                    ok(self.targets[t][0] <= feedback, "blocked training observation")
                y = self.targets.get(t, (None, None))[1]
                facts.append((d, t, h, path, self.emergency[t], y))
        return ids, facts


def archive():
    records, batches = inputfiles()
    y, _ = ledger(records)
    low = defaultdict(int)
    for r in records:
        d = date.fromisoformat(r["settlementDate"])
        low[d] = max(low[d], int(r["demand"]))
    values = defaultdict(dict)
    for r in batches:
        ok(r["publishTime"][11:] <= "18:00:00Z", "issue gate")
        values[date.fromisoformat(r["publishTime"][:10])][
            date.fromisoformat(r["forecastDate"])
        ] = int(r["demand"])
    ok(all(len(v) == 13 for v in values.values()), "horizons")
    first = date(2021, 4, 27)
    calls = tuple(first + i * DAY for i in range((B - first).days))
    targets = [first + i * DAY for i in range((B - first).days + 14)]
    return Archive(
        values,
        y,
        low,
        calls,
        {d: int(carry(d, y)[2]) for d in targets},
        {d: int(carry(d, y, 4)[2]) for d in targets},
    )


def complete_paths(facts, choice):
    used = set(
        (d, t)
        for _, t, _, chain, _, _ in facts
        for j, (d, v) in enumerate(chain)
        if d < A or j < 2
    )
    changes = {}
    after = []
    seen = set()
    for d, t, h, path, em, y in facts:
        row = []
        for day, pred in path:
            seen.add((day, t))
            if (day, t) in used:
                new = pred
            else:
                if choice == "older":
                    new = next(
                        (f for dd, f in path if dd < day and (dd, t) in used), em
                    )
                else:
                    new = em
                changes[day, t] = int(new != pred)
            row.append((day, new))
        after.append((d, t, h, tuple(row), em, y))
    return after, (len(seen), len(used), sum(changes.values()))


def trunc(path, where, em):
    vals = [p for d, p in path] + [em]
    index = where.get(path[0][0]) if path else None
    varying = 0
    for d, _ in path:
        if d not in where:
            break
        ok(where[d] == index - varying, "consecutive available issues")
        varying += 1
    return index, vals[: varying + 1]


def loss_arrays(ids, facts, gate=13, shared=False, insured=False):
    """First calculate losses for each trailing suppression length in isolation."""
    pos = {d: i for i, d in enumerate(ids)}
    n = len(ids)
    marginal = np.zeros((n, 12), dtype=np.int64)
    price = np.zeros((n, 13), dtype=np.int64)
    base = fixed = verified = 0
    for d, t, h, path, em, y in facts:
        if y is None:
            continue
        verified += 1
        history = tuple((dd, v) for dd, v in path if dd < d)
        prev = history[0][1] if history else em
        old = abs(prev - y) * 2
        base += old
        if gate < h:
            fixed += old
            continue
        val = path[0][1] if path else em

        def fn(x, y=y, p=prev, g=gate):
            return abs((x + p if g == 50 else 2 * x) - 2 * y)

        orig = fn(val)
        fixed += orig
        if d in pos:
            marginal[pos[d], h - 2] = old - orig
        j, options = trunc(path, pos, prev if insured else em)
        if j is not None:
            delta = [fn(v) - orig for v in options[1:]]
            price[j, : len(delta)] += delta
            price[j, len(delta) :] += delta[-1]
        if shared:
            j, other = trunc(history, pos, em)
            if j is not None:
                losses = [old - 2 * abs(y - v) for v in other[1:]]
                price[j, : len(losses)] += losses
                price[j, len(losses) :] += losses[-1]
    ok(base - fixed == int(marginal.sum()), "nominal check")
    increments = np.diff(price, axis=1, prepend=np.zeros((n, 1), dtype=np.int64))
    return verified, base, fixed, marginal, increments


def unlinked(v, keys):
    groups = defaultdict(list)
    for k, x in zip(keys, v, strict=True):
        groups[k].append(x)
    amounts = []
    for items in groups.values():
        amounts.extend(np.sort(np.array(items), axis=0).sum(axis=1).tolist())
    return erode(amounts)


def erode(vals):
    a = np.sort(np.asarray(vals))[::-1].clip(min=0)
    return [0, *a.cumsum().tolist()]


def independent(coeff, p):
    return sum(
        int(total) * Fraction(p, 100) ** order
        for order, total in enumerate(coeff.sum(0), 1)
    )


def first(values, gain):
    for k, v in enumerate(values):
        if v >= gain:
            return k
    return None


def block(c):
    """Price each block by its end-date total minus terms crossing the left boundary."""
    n, h = c.shape
    totals = np.r_[0, c.sum(1).cumsum()]
    excess = np.zeros(n, dtype=np.int64)
    values = [0]
    for k in range(1, n + 1):
        if k < h:
            excess[: n + 1 - k] += c[k - 1 :, k:].sum(1)
        gains = totals[k:] - totals[:-k] - excess[: n + 1 - k]
        values.append(max(values[-1], int(gains.max())))
    return values


def limited(coeff, cap, k=None, witness=False):
    """Independent exact enumeration of last runs, with optional traceback."""
    n = len(coeff)
    if cap is None:
        return reference(coeff)
    k = n if k is None else k
    p = np.cumsum(coeff, axis=1)
    gain = np.zeros((n + 1, cap + 1), dtype=np.int64)
    dp = np.zeros((n + 1, k + 1), dtype=np.int64)
    for i in range(1, n + 1):
        dp[i] = dp[i - 1]
        for run in range(1, min(cap, i, k) + 1):
            gain[i, run] = gain[i - 1, run - 1] + p[i - 1, min(run, p.shape[1]) - 1]
            price = dp[max(0, i - run - 1), :-run] + gain[i, run]
            np.maximum(dp[i, run:], price, out=dp[i, run:])
    if not witness:
        return dp[n].tolist()
    i = n
    b = k
    chosen = []
    while i > 0:
        if dp[i, b] == dp[i - 1, b]:
            i -= 1
            continue
        for run in range(1, min(cap, i, b) + 1):
            if dp[i, b] == dp[max(0, i - run - 1), b - run] + gain[i, run]:
                chosen += list(range(i - run, i))
                i -= run + 1
                b -= run
                break
        else:
            raise ValueError("reference trace")
    return dp[n].tolist(), sorted(chosen)


def benefits(facts, lost, policy=13):
    a = b = unserved = 0
    for d, t, h, path, em, y in facts:
        after = [z for dd, z in path if dd not in lost]
        unserved += int(not after)
        if y is None or policy < h:
            continue
        before = next((v for dd, v in path if dd < d), em)
        regular = path[0][1] if path else em
        t_value = before if d in lost else regular
        p_value = after[0] if after else em

        def gain(last, before=before, y=y):
            return 2 * abs(before - y) - abs(
                2 * y - (last + before if policy == 50 else 2 * last)
            )

        a += gain(t_value)
        b += gain(p_value)
    return a, b, unserved
