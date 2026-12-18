from panels3 import all_tasks
from protocol import ex, read, kp_stress, ids, save, np, raw, solve, pairs
from collections import defaultdict
from copy import copy
import sys
from reverse import back
from pathlib import Path

out = Path("out")


def check(tag, t, s, lo, hi, i, j):
    a, b = t.names[i], t.names[j]
    if t.code == "T1":
        if (
            i >= 11
            or j >= 11
            or tag not in ("H", "U48")
            or s[0] != 5
            or s[1] not in (2, 4, 0)
        ):
            return 0
        z = old["KP", t.period, "U" if tag == "U48" else tag, str(s[1] or "free"), a, b]
    elif t.code == "T2":
        if s != (5, 2) or tag not in ("H", "minusF"):
            return 0
        z = aligned[t.period, tag, a, b]
    else:
        if j >= 4 or tag != "MAE" or s[0] != 5 or s[1] not in (2, 4, 0):
            return 0
        z = old["D6", "test", "negMAE", str(s[1] or "free"), a, b]
    assert (int(z["low"]), int(z["high"])) == (lo, hi), (tag, s, a, b, z, lo, hi)
    return 1


def classify(L, H):
    return (
        "a"
        if L > 0
        else "b"
        if H < 0
        else "both"
        if L < 0 < H
        else "equal"
        if H == L == 0
        else "touch"
    )


def summarize(info, names, pool, rr):
    def kept(x):
        return sorted(
            set(names)
            - {r["b"] if r[x] == "a" else r["a"] for r in rr if r[x] in ["a", "b"]}
        )

    sk = kept("separate")
    k = kept("state")
    assert set(k) <= set(sk)
    return dict(
        **info,
        pool=pool,
        pairs=len(rr),
        separate=sum(r["separate"] in ["a", "b"] for r in rr),
        strict=sum(r["state"] in ["a", "b"] for r in rr),
        both=sum(r["state"] == "both" for r in rr),
        touch=sum(r["state"] == "touch" for r in rr),
        equal=sum(r["state"] == "equal" for r in rr),
        median_width=float(np.median([(r["high"] - r["low"]) / r["den"] for r in rr])),
        separate_keep=" ".join(sk),
        keep=" ".join(k),
    )


def run(t):
    tables = defaultdict(list)

    def put(table, **r):
        tables[table].append(dict(task=t.code, period=t.period, **r))

    def total(tag, m, den, row, sc):
        for name, v in zip(t.names[:m], sc, strict=True):
            put("scores", metric=tag, name=name, den=den, value=v, **row)

    aux = dict(t.aux)
    q = aux.pop("q")
    for j, name in enumerate(t.names):
        put(
            "services",
            name=name,
            reference=int(j < t.core),
            threshold=" ".join(str(r[j]) for r in q),
        )
    put(
        "coverage",
        legacy=t.task,
        calendar=t.calendar,
        files=t.n,
        slot_breaks=len(t.cuts),
        unmatched=len(t.obs),
        lengths=ids(kp_stress.shape(t.obs, t)),
        gap_ids=ids(t.obs),
        **aux,
    )
    for i, (slot, name) in enumerate(t.rules["files"]):
        put("calendar", id=i, slot=slot, file=name, break_before=int(i in t.cuts))
    # Fixed-count placement check. Same duration, different dates. Vary shape, preserving the run count.
    shapes = []
    for p in (1, 5):
        k = t.n * p // 100
        for R in (1, 2, 4):
            if k < R:
                continue
            for typ in ["one"] if R == 1 else ["even", "skew"]:
                lens = (
                    [k // R + int(i < k % R) for i in range(R)]
                    if typ != "skew"
                    else [k + 1 - R] + [1] * (R - 1)
                )
                # Start in UTC slot order. Retain only feasible placements, including across calendar holes.
                legal = []
                for off in range(t.n):
                    starts = [(off + r * t.n // R) % t.n for r in range(R)]
                    mask = tuple(
                        sorted(i for a, l in zip(starts, lens) for i in range(a, a + l))
                    )
                    if (
                        mask[-1] < t.n
                        and len(set(mask)) == k
                        and kp_stress.shape(mask, t) == sorted(lens)
                    ):
                        legal.append(mask)
                legal = sorted(set(legal))
                assert legal
                for mask in [
                    legal[i]
                    for i in np.linspace(
                        0, len(legal) - 1, min(32, len(legal)), dtype=int
                    )
                ]:
                    shapes.append((p, R, typ, mask))
    if t.obs:
        shapes.append((0, len(kp_stress.shape(t.obs, t)), "unmatched", t.obs))
    # Lag measured from scheduled slot in T1/T2 and from eligible time in T3.
    for p, r, typ, mask in shapes:
        for lag in [None, 6, 24, 48]:
            x = t.calc(mask, lag)
            d = dict(pct=p, runs=r, shape=typ, ids=ids(mask), lag=lag or "lost")
            for tag, (u, m, den) in t.metrics.items():
                put("scenarios", **d, metric=tag, den=den, values=ids(x[tag]))
    verified = overlap = 0
    for tag, (u, m, den) in t.metrics.items():
        w = copy(t)
        w.names = t.names[:m]
        D, b = raw(w, u, m)
        assert np.array_equal(t.calc(())[tag], b)
        total(tag, m, den, dict(path="intact"), b)
        # Primary solver uses local Möbius coefficients. Backward solver uses original local tables directly.
        limits = [
            (p, r) for p in (1, 5) for r in (1, 2, 4, 9, 0) if r <= p * t.n // 100
        ]
        for free in [False, True]:
            gt = back(w, u, 0 if free else 9, w.cap)
            for pct, r in limits:
                if (r == 0) != free:
                    continue
                k = pct * t.n // 100
                v = gt[: r + 1, : k + 1].min((0, 1))
                a = v[2 * m :].reshape(m, m)

                def one(i, j):
                    val, mask = solve(w, D[:, :, i] - D[:, :, j], k, r)
                    scores = t.calc(mask)[tag]
                    assert a[i, j] == scores[i] - scores[j] == val + b[i] - b[j]
                    return int(a[i, j]), ids(mask)

                rows = []
                info = dict(metric=tag, pct=pct, runs=r or "free", files=k)
                for i, j in pairs(range(m), 2):
                    l, x = one(i, j)
                    h, y = one(j, i)
                    h = -h
                    ol, oh = int(v[i] + v[m + j]), int(-v[j] - v[m + i])
                    assert ol <= l <= b[i] - b[j] <= h <= oh
                    verified += 2
                    overlap += check(tag, w, (pct, r), l, h, i, j)
                    row = dict(
                        a=w.names[i],
                        b=w.names[j],
                        den=den,
                        intact=b[i] - b[j],
                        solo_low=ol,
                        solo_high=oh,
                        low=l,
                        high=h,
                        separate=classify(ol, oh),
                        state=classify(l, h),
                        min_ids=x,
                        max_ids=y,
                    )
                    put("pairs", **info, **row)
                    rows.append(row)
                for pool in sorted({t.core, m}):
                    put(
                        "summary",
                        **summarize(
                            info,
                            w.names[:pool],
                            pool,
                            [z for z in rows if z["b"] in w.names[:pool]],
                        ),
                    )
        print(t.code, t.period, tag, m, verified, overlap, flush=True)
    put("checks", replayed=verified, prior_matches=overlap)
    for k, rows in tables.items():
        save(out / (k + "_" + t.code + "_" + t.period + ".csv"), rows)


old = {
    (x["task"], x["period"], x["metric"], x["runs"], x["a"], x["b"]): x
    for x in read(ex / "unified/matrix/out/pairs.csv")
    if x["protocol"] == ("joint5" if x["task"] == "KP" else "original")
    and x["pct"] == "5"
}
aligned = {
    (x["year"], x["metric"], x["a"], x["b"]): x
    for x in read(ex / "unified/stability/out/d5_pairs.csv")
    if x["variant"] == "entrant"
}
if __name__ == "__main__":
    out.mkdir(exist_ok=True)
    for t in all_tasks():
        if len(sys.argv) == 1 or t.code in sys.argv[1:]:
            run(t)
