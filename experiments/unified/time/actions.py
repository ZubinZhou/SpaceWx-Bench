"""Frozen source-year rules and later, paired decisions."""

from blocks import (
    np,
    ex,
    read,
    tasks,
    raw,
    solve,
    write,
    design,
    day,
    optimizer,
    slices,
    qtile,
    B,
    verify,
    copy,
)
from protocol import panels, comparison, ids
from kpcheck import build
from functools import lru_cache
import json

prior = ex / "unified/decision/out"
M = 11


def window(d):
    e = copy(d)
    sel = (d.target >= "2026-02-03") & (d.target < "2026-10")
    for k in ["target", "issue", "ids", "length", "y", "kp", "p", "lead", "seed"]:
        setattr(e, k, getattr(d, k)[sel])
    idx = np.unique(e.ids[e.ids >= 0])
    assert np.all(np.diff(idx) == 1)
    e.t = int(sel.sum() // 2)
    e.n = len(idx)
    e.cap = e.n // 20
    e.ids = np.where(e.ids < 0, -1, e.ids - idx[0])
    for k in ["slots", "files", "cuts"]:
        setattr(e, k, getattr(d, k)[idx])
    e.cuts[0] = 0
    return e


def measure(d, q):
    t, u, play = build(d, q)
    D, b = raw(t, u["U"], d.m)
    assert np.array_equal(b, play(())["U"])

    @lru_cache(None)
    def low(i, j):
        if i == j:
            return 0, ()
        delta, mask = solve(t, D[:, :, i] - D[:, :, j], t.cap, 2)
        v = b[i] - b[j] + delta
        a = play(mask)["U"]
        assert v == a[i] - a[j]
        return int(v), mask

    return t, u["U"], play, b, low


def rule(src, y, q):
    lock = json.loads((prior / ("lock" + y + ".json")).read_bytes())
    assert np.array_equal(q, lock["q"])
    t, _, _, b, low = measure(src, q)
    names = t.names
    assert names == [x["name"] for x in lock["services"]] and np.array_equal(
        b, [x["intact"] for x in lock["services"]]
    )
    rows = [r for r in lock["lists"] if r["pool"] == M]
    assert len(rows) == 4 and all(
        r["label_time"] < r["lock"] == y + "-02-01T00:00:00Z"
        and r["source"] == src.target[0][:4]
        for r in rows
    )
    L = np.array([[low(i, j)[0] for j in range(M)] for i in range(M)])
    assert list(np.array(names)[L.max(0) <= 0]) == rows[0]["members"]
    if y == "2026":
        with np.load("selection.npz") as z:
            assert (
                np.array_equal(L, z["L"][0])
                and np.array_equal(b, z["G"][0])
                and names == list(z["names"])
            )
    regret = -L.min(1)
    rows.append(dict(policy="all", members=names, K=M, single=names[b.argmax()]))
    policies = []
    for r in rows:
        sub = [names.index(a) for a in r["members"]]
        j = min(sub, key=lambda i: (-b[i], i))
        assert names[j] == r["single"]
        best = min(sub, key=lambda i: (regret[i], -b[i], i))
        policies.append((r["policy"], sub, j, best))
    print(y, "locked", policies, flush=True)
    return policies, regret, rows[0]["lock"]


def apply(d, q, policies):
    d = copy(d)
    d.models = list(d.models)
    alarm = d.p > np.repeat(q, d.t, axis=0)[:, None, :]
    choices = []
    votes = {}
    for policy, sub, j, best in policies:
        key = (tuple(sub), j)
        if key not in votes:
            n = 2 * alarm[:, :, sub].sum(2)
            vote = np.where(n == len(sub), alarm[:, :, j], n > len(sub))
            votes[key] = d.m
            comparison.append(d, "vote_" + policy, vote.astype(float))
        choices.append((policy, sub, j, best, votes[key]))
    qc = np.column_stack([q, np.full((2, len(votes)), 0.5)])
    return d, qc, choices


def selection(b, regret, names):
    # Perturb only the source weights. Re-evaluate the resulting fixed choices on the original target.
    with np.load("selection.npz") as z:
        G, L = z["G"], z["L"]
        assert names == list(z["names"])
    rows = []
    freq = []
    shared = L.max(1) <= 0
    for k, s in slices():
        S = shared[s]
        K = S.sum(1)
        top = (-G[s]).argsort(axis=1, kind="stable").argsort(axis=1) < K[:, None]
        assert (S.sum(1) == top.sum(1)).all()
        for j, name in enumerate(names):
            freq.append(
                dict(
                    length=k,
                    name=name,
                    shared=S[:, j].sum(),
                    intact=top[:, j].sum(),
                    draws=B,
                )
            )
        assert np.all(S[np.arange(B), G[s].argmax(1)])
        for method, a in [("shared", S), ("intact", top)]:
            v = G[s]
            r = -L[s].min(2)
            for label, loss in [("single", np.zeros_like(v)), ("minimax", r)]:
                choice = np.array(
                    [
                        min(np.flatnonzero(sel), key=lambda j: (err[j], -u[j], j))
                        for sel, err, u in zip(a, loss, v)
                    ]
                )
                gap = max(b) - b[choice]
                rw = regret[choice]
                rows.append(
                    dict(
                        length=k,
                        policy=method,
                        action=label,
                        draws=B,
                        unchanged=(a == shared[0]).all(1).sum(),
                        same_lists=(top == S).all(1).sum(),
                        full=(K == M).sum(),
                        median_K=int(np.median(K)),
                        min_K=min(K),
                        max_K=max(K),
                        commonest=names[np.bincount(choice).argmax()],
                        mode_count=np.bincount(choice).max(),
                        mean_intact_regret=round(gap.mean(), 5),
                        mean_worst_regret=round(rw.mean(), 5),
                        **qtile(rw),
                    )
                )
    write("source", rows)
    write("membership", freq)


def main():
    v, a, b = panels()
    q = tasks.joint_cut(v, 5)
    rosters = read(prior / "rosters.csv")
    cal = read(prior / "calendar.csv")
    scores = []
    contrast = []
    witness = []
    for y, src, target in [("2025", v, a), ("2026", a, window(b))]:
        policies, oldreg, lock = rule(src, y, q)
        assert min(target.issue) >= lock
        d, qc, choices = apply(target, q, policies)
        t, u, play, g, low = measure(d, qc)
        refs = {
            x["method"]: x
            for x in rosters
            if x["year"] == y and x["pool"] == "11" and x["block"] == "full"
        }
        files = [x for x in cal if x["year"] == y and x["block"] == "full"]
        assert list(t.files) == [r["file"] for r in files]
        gap = tuple(int(x["id"]) for x in files if x["gap"] == "1")
        names = t.names
        baseline = choices[1][2]
        assert choices[1][0] == "intact" and choices[4][2] == baseline
        fullvote = choices[4][-1]
        T = design(min(d.target), max(d.target))
        days = np.array([(day(x.label) - day(min(d.target))).days for x in u])
        G, run = optimizer(t, u, days, T, d.m)
        assert np.array_equal(G[0], g)

        @lru_cache(None)
        def weighted(i, j):
            if i == j:
                return np.zeros(len(T), dtype="i8")
            z = run((i, j))
            assert z[0] == low(i, j)[0]
            return z

        def record(i, j, lower):
            val, mask = low(i, j)
            score = play(mask)
            witness.append(
                dict(
                    year=y,
                    a=names[i],
                    b=names[j],
                    low=val,
                    ids=ids(mask),
                    dH=score["H"][i] - score["H"][j],
                    dF=score["F"][i] - score["F"][j],
                    use=lower,
                )
            )
            return val

        def worst(i):
            j = min(range(M), key=lambda j: low(i, j)[0])
            return -record(i, j, "regret")

        reg = np.array([worst(i) for i in range(d.m)])
        if y == "2026":
            selection(g[:M], reg[:M], names[:M])
        cross = {}
        for policy, sub, j, best, vote in choices:
            if policy != "all":
                ref = refs[policy]
                assert reg[j] == int(ref["single_worst"]) and names[j] == ref["single"]
                assert " ".join(names[i] for i in sub) == ref["members"]
                for mask, col in [((), "intact"), (gap, "archive")]:
                    val = play(mask)["U"]
                    assert max(val[:M]) - val[j] == int(ref["single_" + col])
            for label, i in [("single", j), ("minimax", best), ("vote", vote)]:
                meta = dict(
                    year=y, policy=policy, K=len(sub), action=label, chosen=names[i]
                )
                f = play(())
                r = play(gap)
                scores.append(
                    dict(
                        **meta,
                        source_worst=oldreg[i] if i < M else "",
                        H=f["H"][i],
                        F=f["F"][i],
                        U=g[i],
                        archive_H=r["H"][i],
                        archive_F=r["F"][i],
                        archive_U=r["U"][i],
                        regret=max(g[:M]) - g[i],
                        worst=reg[i],
                        oracle_worst=ref["worst"] if policy != "all" else 0,
                    )
                )
                for control, h in [("source_top", baseline), ("all_vote", fullvote)]:
                    lo = record(i, h, "paired")
                    hi = -record(h, i, "paired")
                    x = weighted(i, h)
                    z = -weighted(h, i)
                    if i != h:
                        cross[i, h] = x
                        cross[h, i] = -z
                    delta = G[:, i] - G[:, h]
                    assert (x <= delta).all() and (delta <= z).all()
                    for k, s in slices():
                        contrast.append(
                            dict(
                                **meta,
                                control=control,
                                low=lo,
                                high=hi,
                                intact=delta[0],
                                archive=r["U"][i] - r["U"][h],
                                length=k,
                                draws=B,
                                wins=(delta[s] > 0).sum(),
                                ties=(delta[s] == 0).sum(),
                                strict_wins=(x[s] > 0).sum(),
                                strict_losses=(z[s] < 0).sum(),
                                **qtile(delta[s]),
                            )
                        )
        verify(t, u, days, T, d.m, cross, 1)
        print(y, "confirmed", len(cross), "action contrasts", flush=True)
    write("actions", scores)
    write("paired", contrast)
    write("witness", witness)


if __name__ == "__main__":
    main()
