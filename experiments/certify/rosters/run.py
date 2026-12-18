"""Exact retrospective Top-K loss for the frozen Kp grid. No model fitting."""

import sys
import hashlib
from pathlib import Path
from itertools import combinations
from copy import copy

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "options"))
from support import read, save, kp, np, unit, scoring, objective, player, score, check
from tasks import BANK, panel, outcomes, fit, Events, Study, bits, contrast
from guarantees import compile_scores, opt

BASE = "fallback"


def alerts(t, q, join, first):
    """Rebuild the local hit tables after a change of thresholds only."""
    new = copy(t)
    d = t.events.st.d
    ev = Events(Study(d, q), join, first)
    new.events, new.q, new.units = ev, q.tolist(), []
    for g, name in zip(ev.groups, ev.names):
        calls = [j + shift for j in (g[:1] if first else g)
                 for shift, h in [(0, 24), (d.t, 48)] if h - 3 * (j - g[0]) >= 12]
        keys = sorted(set(map(int, d.ids[calls].flat)) - {-1})
        masks = bits(len(keys))
        flags = np.zeros((len(masks), d.m), bool)
        for i in calls:
            pos = np.full(len(masks), 4)
            for k in reversed(range(d.length[i])):
                pos[masks[:, keys.index(d.ids[i, k])] == 0] = k
            flags |= ev.alert[i, pos]
        new.units.append(unit(keys, flags, name))
    return new


def joint(t, problems, challenger, selected, floor):
    """Maximize the minimum margin over a whole roster using vector states.

    For a fixed active suffix, run count and vector, a prefix using fewer
    deletions permits every continuation of a more expensive prefix.
    A prefix is already feasible if no more files are deleted.
    """
    diffs = [contrast(problems[challenger], problems[b]) for b in selected]
    start = tuple(int(d.gain) for d in diffs)
    best, witness = floor, None
    ending = [[] for _ in range(t.n)]
    live = [1 << k for k in range(t.n)]
    for scope in sorted(set().union(*(d.terms for d in diffs))):
        key = sum(1 << i for i in scope)
        ending[max(scope)].append((key, tuple(int(d.terms.get(scope, 0)) for d in diffs)))
        for i in range(min(scope), max(scope)):
            live[i] |= key & ((1 << (i + 1)) - 1)
    states = {(0, 0, start): (0, 0)}
    for k in range(t.n):
        nxt = {}
        bit = 1 << k
        for (suffix, runs, gap), (cost, mask) in states.items():
            # Retain the file. A closed second run cannot be extended again.
            if runs < 2:
                key = (suffix & live[k], runs, gap)
                if key not in nxt or cost < nxt[key][0]:
                    nxt[key] = cost, mask
            r = runs + int(k in t.cuts or not (suffix & (bit >> 1)))
            if r > 2 or cost >= t.cap:
                continue
            m, g = suffix | bit, gap
            for subset, damage in ending[k]:
                if m & subset == subset:
                    g = tuple(x - y for x, y in zip(g, damage))
            if min(g) > best:
                best, witness = min(g), mask | bit
            key = (m & live[k], r, g)
            if cost + 1 < t.cap and (key not in nxt or cost + 1 < nxt[key][0]):
                nxt[key] = cost + 1, mask | bit
        states = nxt
    if witness is not None:
        return best, tuple(i for i in range(t.n) if witness >> i & 1)
    return best, None


def compare(t, negative, key, pooled, original, out):
    names = t.names
    play = player(t, True)
    def values(ids):
        return dict(zip(names, map(int, score(play(ids), key))))
    intact = values(())
    units = objective(t.units, negative, t, key)
    problems = compile_scores(t, units)
    candidates = {()}
    up = {}
    for a, b in combinations(names, 2):
        delta = contrast(problems[a], problems[b])
        for high in (True, False):
            v, ids = opt(t, delta, high)
            ids = tuple(map(int, ids))
            candidates.add(ids)
            z = values(ids)
            assert z[a] - z[b] == v
            up[(a, b) if high else (b, a)] = int(v if high else -v)
    if not pooled:
        rs = [r for r in original if (r["period"], r["rule"], r["key"]) == (t.period, t.rule, key)]
        assert len(rs) == 15
        for r in rs:
            a, b = r["a"], r["b"]
            assert up[a, b] == int(r["high"]) and -up[b, a] == int(r["low"])
            assert intact[a] - intact[b] == int(r["intact"])
    for mode in (["common_cut"] if pooled else ["original", "no_base", "force_base"]):
        pool = sorted((n for n in names if n != BASE or mode != "no_base"),
                      key=lambda n: (-intact[n], n))
        shared = [a for a in pool if all(up[a, b] >= 0 for b in pool if b != a)]
        k = len(shared)
        selected = pool[:k] if mode != "force_base" else [BASE] + [a for a in pool if a != BASE][:k-1]

        def loss(ids):
            z = values(ids)
            assert max(z[a] for a in pool) == max(z[a] for a in shared)
            return max(z[a] for a in pool) - max(z[b] for b in selected)

        best, ids = max((loss(x), x) for x in sorted(candidates))
        calls = 0
        for a in shared:
            if a in selected:
                continue
            bound = min(up[a, b] for b in selected)
            if bound > best:
                calls += 1
                v, mask = joint(t, problems, a, selected, best)
                if mask is not None:
                    check(t, mask)
                    z = values(mask)
                    assert v == z[a] - max(z[b] for b in selected) and v <= bound
                    if loss(mask) > best:
                        best, ids = loss(mask), mask
        if not best:
            ids = ()
        assert loss(ids) == best
        z = values(ids)
        out.append(dict(rule=t.rule, period=t.period, key=key, mode=mode, k=k,
                        shared=" ".join(sorted(shared)), selected=" ".join(sorted(selected)),
                        loss=best, vector_scans=calls, ids=" ".join(map(str, ids)),
                        winners=" ".join(a for a in pool if z[a] == max(z[b] for b in pool)),
                        scores=" ".join(f"{a}={z[a]}" for a in pool),
                        intact=" ".join(f"{a}={intact[a]}" for a in pool)))


def run(dest):
    assert hashlib.sha256((HERE / "PLAN.md").read_bytes()).hexdigest() == (
        HERE / "FREEZE.txt").read_text().splitlines()[1].lower()
    dest.mkdir()
    original = read(HERE.parent / "options/tables/grid/grid.csv")
    d = outcomes(panel(BANK, "fixed-valid24"))
    result, thresholds = [], []
    for rate in (1, 5, 10):
        q = fit(d, rate, False)
        common = np.repeat(q[:, [d.models.index(BASE)]], d.m, axis=1)
        negatives = {}
        for pooled, cut in enumerate((q, common)):
            for j, h in enumerate((24, 48)):
                neg = d.p[(d.lead == h) & (d.y == 0), 0]
                for i, n in enumerate(d.models):
                    count = int((neg[:, i] > cut[j, i]).sum())
                    thresholds.append(dict(cap=rate, common=pooled, lead=h, model=n,
                                           cutoff=f"{cut[j,i]:.10f}", alarms=count,
                                           negatives=len(neg), fraction=f"{count/len(neg):.7f}"))
        for join in (0, 7):
            for first in (False, True):
                for task in kp(rate=rate, join=join, first=first):
                    assert task.names == d.models and np.array_equal(task.q, q)
                    for pooled, t in enumerate((task, alerts(task, common, join, first))):
                        tag = (pooled, t.period)
                        if tag not in negatives:
                            negatives[tag] = scoring(t, True)[1]
                        for key in ("U", "Uplus"):
                            compare(t, negatives[tag], key, pooled, original, result)
            print("Checked", rate, join, len(result), flush=True)
    summary = []
    for mode in ("original", "no_base", "common_cut", "force_base"):
        for cap in (1, 5, 10):
            rows = [r for r in result if r["mode"] == mode and r["rule"].endswith("-" + str(cap))]
            assert len(rows) == 16
            summary.append(dict(mode=mode, cap=cap, cells=len(rows),
                                different=sum(r["shared"] != r["selected"] for r in rows),
                                positive=sum(r["loss"] > 0 for r in rows),
                                y25=sum(r["loss"] > 0 and r["period"] == "2025" for r in rows),
                                y26=sum(r["loss"] > 0 and r["period"] == "2026" for r in rows),
                                worst=max(r["loss"] for r in rows)))
    for table, data in (("cells", result), ("summary", summary), ("validation", thresholds)):
        name = table + ".csv"
        save(dest / name, data)
        ref = HERE / "tables" / name
        if ref.exists():
            assert ref.read_bytes() == (dest / name).read_bytes(), name
    print("Checked 720 original pair intervals and 192 roster comparisons")


if __name__ == "__main__":
    run(Path(sys.argv[1]))
