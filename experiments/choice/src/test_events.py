"""Direct enumeration tests for individual onset changes and strict robust cutoffs."""

from itertools import combinations

from budgets import robust, worst_negative
from common import need, np
from compile_scores import replay
from concentration import covering
from events import event_map
from metrics import cutoff, runs
from protection import local_failures, matrix, protected_worst, remaining
from small import toy


def check(seed):
    rng = np.random.default_rng(8192 + seed)
    d = toy(rng, seed)
    d.name = "fixed-valid24"
    d.target = np.tile(np.arange(d.t), 2)
    masks = [
        x for k in range(d.cap + 1) for x in combinations(range(d.n), k) if runs(d, set(x)) <= 2
    ]
    # Independent survivor lookup for each row and mask.
    pred = np.stack(
        [
            np.stack(
                [
                    d.p[i, next((j for j, f in enumerate(row) if f not in mask), 4)]
                    for i, row in enumerate(d.ids)
                ]
            )
            for mask in masks
        ]
    )
    flags = d.p > 0.4
    m0 = seed % d.m
    lost = np.zeros(len(masks), int)
    events = 0
    for i in range(1, d.t):
        if not d.y[i] or d.y[i - 1]:
            continue
        g = []
        end = i
        while end < d.t and d.y[end]:
            g.append(end)
            end += 1
        if end == d.t:
            continue
        times = np.full((len(masks), d.m), -10000)
        for j in g:
            for h in [0, 1]:
                advance = 24 * (h + 1) - 3 * (j - i)
                times = np.maximum(times, np.where(pred[:, h * d.t + j] > 0.4, advance, -10000))
        rows, terms = event_map(d, np.full((2, d.m), 0.4), np.array(g), times[0], flags)
        timely = times >= 12
        lost += timely[0, m0] & ~timely[:, m0]
        expected = np.stack(
            (~timely, (~timely) & timely[0], (times < times[0]) & timely[0]), axis=1
        )
        for mask, e in zip(masks, expected):
            value = replay(terms, mask)
            need(np.all(value == e), "event polynomial")
        for m, row in enumerate(rows):
            flips = [len(z) for j, z in enumerate(masks) if timely[j, m] != timely[0, m]]
            need(row["flip_k"] == min(flips, default=""), "event threshold")
        events += 1
    # Compare local reduction + exact hitting set to every legal global loss
    # and every protection set on this small calendar.
    _, full, terms, local = local_failures(d, np.full((2, d.m), 0.4), [m0])
    alert = matrix(local[m0])
    switched = [z for z in masks if z and rng.random() < 0.12]
    for arbitrary in [[], switched]:
        mat = np.vstack((alert, matrix(arbitrary)))
        _, _, cover, pack, _ = covering(d.n, mat)
        dangerous = [set(x) for i, x in enumerate(masks) if lost[i] or x in arbitrary]
        oracle = next(
            z
            for k in range(d.n + 1)
            for z in combinations(range(d.n), k)
            if all(v.intersection(z) for v in dangerous)
        )
        need(
            len(pack) <= len(cover) == len(oracle)
            and not remaining(mat, cover)
            and all(v.intersection(cover) for v in dangerous),
            "protection size",
        )
    blocked = set(rng.choice(d.n, size=min(2, d.n), replace=False).tolist())
    worst = max(lost[i] for i, z in enumerate(masks) if not blocked.intersection(z))
    val, mask = protected_worst(d, full, terms, m0, blocked)
    need(val == worst == lost[masks.index(mask)], "protected worst")
    if not np.any(d.y == 0):
        return len(masks), events, 0
    trials = 0
    for r in (5, 35):
        q = cutoff(d, r)
        for h in [24, 48]:
            m = (seed + h) % d.m
            mat = pred[:, (d.lead == h) & (d.y == 0), m]
            allowed = mat.shape[1] * r // 100
            # The worst per-mask order statistic must equal the search over all forecast cutoffs.
            oracle = np.sort(mat, axis=1)[:, -1 - allowed].max()
            at = robust(d, h, m, r, q[h // 24 - 1, m])
            need(at == oracle, "robust cutoff")
            need(worst_negative(d, h, m, at)[0] == (mat > at).sum(1).max(), "upper bound")
            trials += 1
    return len(masks), events, trials


if __name__ == "__main__":
    rows = [check(i) for i in range(48)]
    print("Warning tests, masks, events and rates:", len(rows), *map(sum, zip(*rows)))
