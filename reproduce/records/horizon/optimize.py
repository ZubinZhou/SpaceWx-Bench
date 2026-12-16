"""Minimize signed total gains over shared masks, retaining dates on request.

A nonpositive minimum refutes a strict finite-record guarantee. Times and
recovery are encoded by the caller, never guessed from the gains.
"""

import math
from dataclasses import dataclass
from functools import reduce
import numpy as np
from protocol import F, require


def weights(q):
    raw = tuple(map(int, q))
    require(any(raw), "zero objective")
    d = reduce(math.gcd, raw)
    return tuple(a // d for a in raw)


def scalar(g, q):
    return sum(int(v) * a for v, a in zip(g, q, strict=True))


def axis(m, j):
    return tuple(int(i == j) for i in range(m))


def additive(g, k, trace):
    # Python ints are needed here for mixed objectives on 10^-10 sfu values.
    positive = sorted(((-v, i) for i, v in enumerate(g) if v > 0))
    ans = [sum(g)]
    for i in range(k):
        ans.append(ans[-1] + (positive[i][0] if i < len(positive) else 0))
    return ans, tuple(sorted(i for _, i in positive[:k])) if trace else ()


def machine(table):
    lo, hi = int(table.min()), int(table.max())
    peak = max(abs(lo), abs(hi)) * len(table)
    require(peak < 2**60, "objective too large for exact DP")
    if peak < 2**29:
        return np.int32, 2**30
    return np.int64, 2**61


def memory(table, k, trace):
    # State s records the three preceding bits, newest least significant.
    # g[i,s] is for a received current release. Missing it gives zero.
    typ, inf = machine(table)
    n, width = table.shape
    half = width // 2
    require(width in (2, 4, 8), "history")
    f = np.full((width, k + 1), inf, typ)
    other = np.empty_like(f)
    f[0] = 0
    ptr = np.empty((n, width, k + 1), bool) if trace else None
    for i, row in enumerate(table.astype(typ, copy=False)):
        ok = f + row[:, None]
        np.minimum(ok[:half], ok[half:], out=other[::2])
        np.minimum(f[:half, :-1], f[half:, :-1], out=other[1::2, 1:])
        other[1::2, 0] = inf
        if trace:
            ptr[i, ::2] = ok[half:] < ok[:half]
            ptr[i, 1::2, 1:] = f[half:, :-1] < f[:half, :-1]
        f, other = other, f
    mask = []
    if trace:
        j = int(f[:, k].argmin())
        left = k
        for i in range(n - 1, -1, -1):
            parent = j // 2 + half * int(ptr[i, j, left])
            if j & 1:
                mask.append(i)
                left -= 1
            j = parent
        require(j == 0 and left >= 0, "mask recovery")
    return f.min(axis=0).tolist(), tuple(reversed(mask))


def runs(table, k, trace, cap):
    # f[r,b] ends in r losses (saturated at depth unless capped).
    typ, inf = machine(table)
    n, width = table.shape
    depth = width - 1
    require(depth >= 1 and cap in (0, depth), "suffix cap")
    f = np.full((width, k + 1), inf, typ)
    f[0] = 0
    other = np.empty_like(f)
    if trace:
        ptr = np.empty((n, k + 1), np.int16)
        tail = np.empty((n, k + 1), bool)
    for i, row in enumerate(table.astype(typ, copy=False)):
        np.min(f, axis=0, out=other[0])
        if trace:
            ptr[i] = np.argmin(f, axis=0)
        other[0] += row[0]
        other[1:, 0] = inf
        other[1:, 1:] = f[:-1, :-1] + row[1:, None]
        if not cap:
            if trace:
                tail[i, 1:] = f[-1, :-1] < f[-2, :-1]
            np.minimum(other[-1, 1:], f[-1, :-1] + row[-1], out=other[-1, 1:])
        f, other = other, f
    mask = []
    if trace:
        r = int(f[:, k].argmin())
        b = k
        for i in range(n - 1, -1, -1):
            if r:
                mask.append(i)
                r -= int(cap != 0 or r < depth or not tail[i, b])
                b -= 1
            else:
                r = int(ptr[i, b])
        require(r == 0 and b >= 0, "suffix recovery")
    return f.min(axis=0).tolist(), tuple(reversed(mask))


@dataclass(frozen=True)
class Table:
    """Rows are ordered, exposed release IDs. Counts include verified common fallbacks."""

    ids: tuple
    leads: tuple
    counts: tuple
    scale: int
    g: np.ndarray
    kind: str = "T"
    states: np.ndarray | None = None
    cap: int = 0

    def __post_init__(self):
        n, m = self.g.shape
        require(
            n == len(set(self.ids)) == len(self.ids) > 0
            and m == len(self.leads) == len(self.counts) == len(set(self.leads)) > 0,
            "shape",
        )
        require(all(int(v) > 0 for v in self.counts) and self.scale > 0, "units")
        require(
            self.kind in ("T", "memory", "runs") and self.g.dtype == np.int64,
            "table type",
        )
        if self.kind != "T":
            s = self.states
            require(
                s.dtype == np.int64
                and s.shape[0] == n
                and s.shape[2] == m
                and np.array_equal(s[:, 0, :], self.g),
                "state table",
            )
            require(
                not self.cap or (self.kind == "runs" and self.cap == s.shape[1] - 1),
                "cap",
            )
        else:
            require(self.states is None and not self.cap, "T state")
        src = self.g if self.states is None else self.states
        require(
            max(abs(int(src.max())), abs(int(src.min()))) * n * m < 2**60,
            "integer accumulation",
        )

    @property
    def n(self):
        return len(self.ids)

    @property
    def m(self):
        return len(self.leads)

    @property
    def uses(self):
        return sum(self.counts)

    @property
    def initial(self):
        return tuple(self.g.sum(axis=0).tolist())

    def replay(self, mask):
        require(
            tuple(sorted(set(mask))) == tuple(mask)
            and all(0 <= i < self.n for i in mask),
            "mask",
        )
        removed = set(mask)
        if self.kind == "T":
            return tuple((self.g.sum(axis=0) - self.g[list(mask)].sum(axis=0)).tolist())
        row = np.zeros(self.m, dtype=np.int64)
        s = 0
        last = self.states.shape[1] - 1
        for i in range(self.n):
            lost = i in removed
            if self.kind == "memory":
                if not lost:
                    row += self.states[i, s]
                s = (2 * s + int(lost)) & last
            else:
                s = s + 1 if lost else 0
                require(not self.cap or s <= self.cap, "run too long")
                s = min(s, last)
                row += self.states[i, s]
        return tuple(row.tolist())

    def solve(self, q, k=None, trace=False):
        k = self.n if k is None else k
        require(
            0 <= k <= self.n
            and len(q) == self.m
            and all(type(v) is int for v in q)
            and any(q),
            "budget or objective",
        )
        if self.kind == "T":
            vals = [scalar(row, q) for row in self.g.tolist()]
            curve, mask = additive(vals, k, trace)
        else:
            z = self.states
            bound = sum(
                max(abs(int(z[:, :, i].max())), abs(int(z[:, :, i].min()))) * abs(a)
                for i, a in enumerate(q)
                if a
            )
            require(bound < 2**60 and max(map(abs, q)) < 2**62, "unsafe weighted sum")
            active = [j for j, a in enumerate(q) if a]
            if len(active) == 1 and q[active[0]] == 1:
                mat = z[:, :, active[0]]
            else:
                mat = z @ np.asarray(q, dtype=np.int64)
            if self.kind == "memory":
                if np.all(mat == mat[:, :1]):
                    curve, mask = additive(mat[:, 0].tolist(), k, trace)
                else:
                    curve, mask = memory(mat, k, trace)
            else:
                curve, mask = runs(mat, k, trace, self.cap)
        require(
            curve[0] == scalar(self.initial, q)
            and len(curve) == k + 1
            and all(x >= y for x, y in zip(curve, curve[1:])),
            "value function",
        )
        if trace:
            require(
                len(mask) <= k and scalar(self.replay(mask), q) == curve[-1],
                "trace mismatch",
            )
        return curve, mask

    def objectives(self):
        return ((1,) * self.m,) + tuple(axis(self.m, j) for j in range(self.m))


def thresholds(table, k, j, least):
    """Exact fraction moved toward j, conditional on pool > 0 and least <= 0.

    With pooled and j totals p and t on the witness, the candidate fraction
    is p*n_j/(p*n_j-t*N). At this fraction the sign oracle needs only
    integer weights -t on every lead and an additional p on lead j.
    """
    start, mask = table.solve(axis(table.m, j), k, True)
    require(start[-1] == least <= 0, "adverse lead")
    prev = None
    it = 0
    while True:
        gains = table.replay(mask)
        p, t = sum(gains), gains[j]
        require(p > 0 and t <= 0, "witness signs")
        f = F(p * table.counts[j], p * table.counts[j] - t * table.uses)
        require(0 < f <= 1 and (prev is None or f < prev), "ratio descent")
        q = weights(tuple(-t + (p if i == j else 0) for i in range(table.m)))
        v, other = table.solve(q, k, True)
        it += 1
        require(v[-1] <= 0, "candidate is feasible")
        if v[-1] == 0:
            return f, mask, gains, it
        mask = other
        prev = f


def gap(totals, counts):
    """Pooled, incompatible lower bound, and least margin in integer units per use."""
    m = F(totals[0], sum(counts))
    a = F(sum(totals[1:]), sum(counts))
    u = min(F(v, n) for v, n in zip(totals[1:], counts, strict=True))
    require(m >= a >= u, "min and sum")
    return m, a, u
