from tasks import np


def greedy(cal, p, cap):
    used = ()
    for j in range(2):
        left = cap - len(used)
        if not left:
            break
        # Condition on chosen run. A monomial not already active needs its entire
        # remaining span covered by the proposed run. Optimize all intervals.
        z = np.zeros((left + 1, cal.n + 1), dtype=np.int64)
        mask = set(used)
        for term, c in p.terms.items():
            rem = [i for i in term if i not in mask]
            if not rem:
                continue
            first, last = rem[0], rem[-1]
            for n in range(last - first + 1, left + 1):
                z[n, max(0, last - n + 1)] += c
                z[n, first + 1] -= c
        z = z[:, :-1].cumsum(1)
        gap = np.array([i in cal.cuts for i in range(cal.n)]).cumsum()
        occ = np.r_[0, np.array([i in mask for i in range(cal.n)]).cumsum()]
        for n in range(1, left + 1):
            k = cal.n - n + 1
            z[n, k:] = 0
            z[n, :k][(gap[n - 1 :] != gap[:k]) | (occ[n:] != occ[:-n])] = 0
        n, i = map(int, np.unravel_index(z.argmax(), z.shape))
        if not n:
            break
        chosen = tuple(sorted(used + tuple(range(i, i + n))))
        assert p.value(used) - p.value(chosen) == z[n, i]
        used = chosen
    assert sum(i - 1 not in used or i in cal.cuts for i in used) <= 2
    return p.value(used), used
