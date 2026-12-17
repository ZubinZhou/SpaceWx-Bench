"""Check which original alerts must change near each timely hit of the updated policy."""

from common import np
from metrics import outcomes, panel, cutoff


def necessary(bank):
    a = outcomes(panel(bank, "rolling-later"))
    q = cutoff(outcomes(panel(bank, "rolling-year25")))
    n, kp = a.t, a.kp
    # The event's eligible calls and all negative neighbors sharing one of
    # their files are fixed by a local mask. Any global deletion restricts
    # to one such mask, even without rank or budget constraints.
    cut = q[a.lead // 24 - 1, 0]
    indices = a.ids
    y = kp >= 15
    full = a.p[np.arange(2 * n), np.where(indices[:, 0] < 0, 4, 0), 0] > cut
    summaries = []
    for g in np.flatnonzero(y[:n] & ~np.r_[False, y[: n - 1]]):
        u = g
        while u < n and y[u]:
            u += 1
        rows = [v for k in range(g, u) for v in (k, k + n) if a.lead[v] - (k - g) * 3 >= 12]
        if not full[rows].any():
            continue
        support = np.unique(indices[rows])
        support = support[support >= 0]
        neg = np.flatnonzero((~y) & np.isin(indices, support).any(axis=1))
        allrows = np.r_[rows, neg].astype(int)
        domain = np.unique(indices[allrows])
        domain = domain[domain >= 0]
        assert len(domain) < 18
        loc = {j: b for b, j in enumerate(domain)}
        bits = np.arange(1 << len(domain))
        miss = np.ones(len(bits), bool)
        changes = np.zeros(len(bits), int)
        added = np.zeros(len(bits), int)
        first = set(rows)
        for row in allrows:
            vals = np.empty(len(bits))
            vals.fill(a.p[row, 4, 0])
            for rank in range(3, -1, -1):
                idx = indices[row, rank]
                if idx >= 0:
                    vals[(bits & (1 << loc[idx])) == 0] = a.p[row, rank, 0]
            yes = vals > cut[row]
            assert yes[0] == full[row]
            if row in first:
                miss &= ~yes
            else:
                changes += yes != full[row]
                added += yes & ~full[row]
        summaries.append(
            dict(
                onset=str(a.target[g]),
                options=len(support),
                neighbors=len(neg),
                total_files=len(domain),
                patterns=len(bits),
                miss=int(miss.sum()),
                miss_and_F0=int((miss & (changes == 0)).sum()),
                miss_and_no_new=int((miss & (added == 0)).sum()),
                necessary_changes=int(changes[miss].min()) if miss.any() else None,
            )
        )
    assert len(summaries) == 8
    return summaries
