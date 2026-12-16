"""Loss queries for fixed ordered choices. No task-specific constants or file access.

Each record contributes its first surviving choice's (integer) loss. Attach
a never-missing terminal choice. Use negative weights for the subtracted arm.
A set of unavailable IDs describes one common shock, across every record.
"""

from collections import defaultdict
from dataclasses import dataclass
from itertools import accumulate
from numbers import Integral


def integer(x):
    if isinstance(x, bool) or not isinstance(x, Integral):
        raise ValueError("scale to integral losses and weights")
    return int(x)


def increments(choices, terminal, weight=1):
    """Ordered prefix contributions. Later uses of an already seen ID cannot win."""
    seen = set()
    kept = []
    for key, loss in choices:
        if key is None:
            raise ValueError("release ID")
        if key not in seen:
            kept.append((key, integer(loss)))
            seen.add(key)
    kept.append((None, integer(terminal)))
    w = integer(weight)
    base = w * kept[0][1]
    return base, [
        (key, w * (after - before)) for (key, before), (_, after) in zip(kept, kept[1:])
    ]


def compile_choices(records):
    """For arbitrary ordered lists. No contiguity assumption."""
    coeff = defaultdict(int)
    nominal = 0
    for options, terminal, weight in records:
        start, steps = increments(options, terminal, weight)
        nominal += start
        prefix = set()
        for key, change in steps:
            prefix.add(key)
            coeff[frozenset(prefix)] += change
    return nominal, {a: v for a, v in coeff.items() if v}


def query(compiled, lost):
    baseline, changes = compiled
    s = frozenset(lost)
    return baseline + sum(v for a, v in changes.items() if a <= s)


def iid_change(coeff, p):
    if not 0 <= p <= 1:
        raise ValueError("probability")
    return sum(v * p ** len(a) for a, v in coeff.items())


def additive(signed):
    return [0, *accumulate(sorted((max(0, integer(v)) for v in signed), reverse=True))]


def worst_association(vectors, groups):
    """A sharp upper envelope with within-group permutations of signed columns."""
    bins = defaultdict(list)
    for key, v in zip(groups, vectors, strict=True):
        bins[key].append(v)
    signed = []
    for rows in bins.values():
        columns = [sorted(col, reverse=True) for col in zip(*rows, strict=True)]
        signed.extend(map(sum, zip(*columns, strict=True)))
    return additive(signed)


def interval_rows(ids, terms):
    """Encode end-indexed interval coefficients, left-aligned by interval length."""
    pos = {v: i for i, v in enumerate(ids)}
    if len(pos) != len(ids):
        raise ValueError("duplicate ID")
    bound = max(map(len, terms), default=1)
    rows = [[0] * bound for _ in ids]
    for keys, val in terms.items():
        if not keys or not set(keys) <= pos.keys():
            raise ValueError("out of range release")
        a, b = min(map(pos.get, keys)), max(map(pos.get, keys))
        if b - a + 1 != len(keys):
            raise ValueError("non-contiguous history")
        rows[b][len(keys) - 1] += integer(val)
    return rows


def prices(rows):
    """Pay the sum of all increments whose interval is inside the current run."""
    import numpy as np

    c = np.asarray(rows)
    if c.ndim != 2 or c.shape[0] < 1 or c.shape[1] < 1 or c.dtype.kind not in "iu":
        raise ValueError("nonempty integer coefficient table")
    n, h = c.shape
    if int(c.max()) > 2**54 // (n * h) or int(c.min()) < -(2**54 // (n * h)):
        raise OverflowError("rescale coefficients")
    c = c.astype(np.int64, copy=False)
    for i in range(min(h, n)):
        if c[i, i + 1 :].any():
            raise ValueError("interval runs off left edge")
    stop = max((j + 1 for j in range(h) if c[:, j].any()), default=1)
    return c[:, :stop].cumsum(axis=1)


@dataclass(frozen=True)
class Envelope:
    damage: tuple
    best: object = None
    longer: object = None
    depth: int = 0

    def witness(self, k):
        """Return integer indices attaining the at-most-k envelope."""
        if self.best is None or not 0 <= k < len(self.damage):
            raise ValueError("witness unavailable")
        i = len(self.best) - 1
        r = int(self.best[i, k])
        chosen = []
        while i > 0:
            if r == 0:
                i -= 1
                r = int(self.best[i, k])
            else:
                if k < 1:
                    raise ValueError("bad traceback")
                chosen.append(i - 1)
                if r != self.depth or not self.longer[i, k]:
                    r -= 1
                k -= 1
                i -= 1
        if r:
            raise ValueError("bad boundary")
        return tuple(reversed(chosen))


def solve(rows, k=None, trace=False):
    """Maximize the signed sum of interval increments over at most j losses, j=0..k.

    Array cell (r,j) is the best value with at most j losses and a final
    loss run of length r (saturated at h). Row zero means the last survived.
    """
    import numpy as np

    pay = prices(rows)
    n, h = pay.shape
    k = n if k is None else integer(k)
    if not 0 <= k <= n:
        raise ValueError("budget")
    if trace:
        best = np.zeros((n + 1, k + 1), np.int32 if h > 255 else np.uint8)
        longer = np.zeros((n + 1, k + 1), bool)
    else:
        best = longer = None
    neg = -(1 << 58)
    dp = np.full((h + 1, k + 1), neg, dtype=np.int64)
    dp[0] = 0
    nxt = dp.copy()
    for i, p in enumerate(pay, 1):
        nxt[0] = dp.max(axis=0)
        # One more loss extends the suffix by one, until saturation.
        nxt[1:, 1:] = dp[:-1, :-1] + p[:, None]
        if trace:
            longer[i, 1:] = dp[h, :-1] > dp[h - 1, :-1]
        nxt[h, 1:] = np.maximum(dp[h, :-1], dp[h - 1, :-1]) + p[-1]
        if trace:
            best[i] = nxt.argmax(axis=0)
        dp, nxt = nxt, dp
    return Envelope(tuple(map(int, dp.max(axis=0))), best, longer, h)


def one_run(rows):
    """At most one contiguous run of released batches. All budgets."""
    import numpy as np

    pay = prices(rows)
    n, h = pay.shape
    last = np.zeros(n + 1, dtype=np.int64)
    best = last.copy()
    release = np.minimum(np.arange(n), h - 1)
    for i, p in enumerate(pay, 1):
        last[1 : i + 1] = last[:i] + p[release[:i]]
        best[: i + 1] = np.maximum(best[: i + 1], last[: i + 1])
    return list(map(int, np.maximum.accumulate(best)))


def iid_interval(rows, percent):
    """Expected cost increment times 100^h under independent losses."""
    import numpy as np

    q = integer(percent)
    if not 0 <= q <= 100:
        raise ValueError("probability")
    c = np.asarray(rows)
    h = c.shape[1]
    return sum(
        int(a) * q**r * 100 ** (h - r) for r, a in enumerate(c.sum(0), 1)
    ), 100**h


def direct_damage(rows, chosen):
    ids = set(chosen)
    total = r = 0
    for i, row in enumerate(rows):
        r = r + 1 if i in ids else 0
        total += sum(map(int, row[:r]))
    return total
