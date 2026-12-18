"""Matched D6 learners and issue-year panels. No test targets in fitting."""

from support import *
from tasks import issue, radio_queries, RADIO, Panel, Counter, finish, need
from guarantees import solve, compile_scores, opt


def features(rows):
    x = np.array(
        [
            [
                float(r[k]) if r[k] else float(r["current"])
                for k in ("current", "forecast", "prior")
            ]
            for r in rows
        ]
    )
    return np.column_stack([x[:, 0], x[:, 1] - x[:, 0], x[:, 0] - x[:, 2]])


def tree(x, y, depth):
    # Exact sorted splits with at least 30 observations per leaf.
    best = None
    if depth and len(x) >= 60:
        for j in range(x.shape[1]):
            order = np.argsort(x[:, j], kind="stable")
            v = x[order, j]
            splits = np.flatnonzero(v[:-1] < v[1:]) + 1
            splits = splits[(splits >= 30) & (len(y) - splits >= 30)]
            if not len(splits):
                continue
            total = y[order].cumsum()
            left = total[splits - 1]
            gain = (
                left**2 / splits
                + (total[-1] - left) ** 2 / (len(y) - splits)
                - total[-1] ** 2 / len(y)
            )
            i = gain.argmax()
            if gain[i] > 1e-10 and (best is None or gain[i] > best[0]):
                best = gain[i], j, (v[splits[i] - 1] + v[splits[i]]) / 2
    if best is None:
        return lambda xx: np.full(len(xx), y.mean())
    _, j, threshold = best
    m = x[:, j] <= threshold
    a = tree(x[m], y[m], depth - 1)
    b = tree(x[~m], y[~m], depth - 1)
    return lambda xx: np.where(xx[:, j] <= threshold, a(xx), b(xx))


def model(x, y, kind, depth, n):
    if kind.startswith("ridge"):
        k = int(kind[-1])
        mean = x[:, :k].mean(0)
        scale = x[:, :k].std(0)
        norm = lambda z: (z[:, :k] - mean) / scale
        design = norm(x)
        w = np.linalg.solve(design.T @ design + np.eye(k), design.T @ (y - y.mean()))
        predict = lambda z: y.mean() + norm(z) @ w
    else:
        fit = np.full(len(x), y.mean())
        ts = []
        for _ in range(n):
            stump = tree(x, y - fit, depth)
            fit += 0.1 * stump(x)
            ts.append(stump)
        predict = lambda z: y.mean() + 0.1 * sum(f(z) for f in ts)
    return lambda z: np.clip(z[:, 0] + predict(z), 0, 10000)


def fit(out):
    data = out / "data"
    ids = prepare("D6", data)
    tr, va, q = [read(data / (k + ".csv")) for k in ["train", "validation", "queries"]]
    pred = {k: {} for k in ("ridge2", "ridge3", "boost")}
    validation = []
    for h in ["21", "45", "69"]:
        selected = lambda rows: [
            r for r in rows if r["lead_h"] == h and r["current"] and r["forecast"]
        ]
        train = [r for r in selected(tr) if r["prior"]]
        val = selected(va)
        queries = selected(q)
        x = features(train)
        y = np.array([float(r["y"]) for r in train]) - x[:, 0]
        v = features(val)
        target = np.array([float(r["y"]) for r in val])
        for name in pred:
            choices = []
            for depth, n in (
                [(1, 20), (1, 60), (2, 20), (2, 60)] if name == "boost" else [(0, 0)]
            ):
                fn = model(x, y, name, depth, n)
                error = np.abs(fn(v) - target).mean()
                choices.append((error, depth, n, fn))
            loss, depth, n, fn = min(choices)
            for err, d, k, _ in choices:
                validation.append(
                    dict(
                        lead=h,
                        service=name,
                        depth=d,
                        rounds=k,
                        train=len(train),
                        valid=len(val),
                        mae=round(err, 10),
                        selected=int((depth, n) == (d, k)),
                    )
                )
            pred[name].update(zip([r["id"] for r in queries], fn(features(queries))))
    save(out / "validation.csv", validation)
    for name, ps in pred.items():
        f = out / (name + ".csv")
        save(f, [dict(id=k, p=ps[k]) for k in sorted(ps)])
        validate("D6", ids, f)
    return pred


def calendar(period, pred):
    files, slots, rows = issue("D6")
    query = list(radio_queries((files, slots, rows)))
    names = list(RADIO) + list(pred)
    for i, r in enumerate(rows):
        for name, ps in pred.items():
            r[-1][name] = [ps[query[2 * i + j]["id"]] for j in range(2)] + [100.0]
    if period != "pooled":
        rows = [r for r in rows if max("2024", r[0][:4]) == period]
    active = {r[3][0] for r in rows}
    fs = tuple(k for k in files if k in active)
    assert len(rows) == len(fs) * 3
    pan = Panel("D6", (fs, {k: slots[k] for k in fs}, rows))
    units = []
    centered = []
    for date, target, h, (cur, prior), _, values in pan.rows:
        i = pan.index[cur]
        j = pan.index.get(prior)
        assert j is None or j < i
        vals = np.array(
            [
                [-round(abs(values[n][k] - pan.obs[target]) * 10**7) for n in names]
                for k in range(3)
            ]
        )
        assert np.ptp(vals[2]) == 0
        keys = [i] if j is None else [j, i]
        u = unit(
            keys, vals[[0, 2] if j is None else [0, 1, 2, 2]], date + "/" + str(h), h
        )
        units.append(u)
        v = u.v.copy()
        v[len(v) // 2 :] = 0
        centered.append(unit(keys, v, u.label, h))

    def direct(ids):
        lost = {fs[k] for k in ids}
        costs = Counter()
        for date, target, h, (k, j), _, values in pan.rows:
            ix = 2 if k in lost else int(j in lost)
            for n in names:
                costs[n] += round(abs(values[n][ix] - pan.obs[target]) * 10**7)
        return {n: (-costs[n], None, set()) for n in names}

    t = finish("D6", period, names, fs, [slots[k] for k in fs], pan.cuts, units, direct)
    return t, centered


def run(out):
    out.mkdir()
    pred = fit(out)
    results = []
    summary = []
    cal = []
    for period in ("pooled", "2024", "2025", "2026"):
        t, centered = calendar(period, pred)
        cal.extend(
            dict(
                period=period,
                index=i,
                file=f,
                slot=t.rules["files"][i][0],
                cut=int(i in t.cuts),
            )
            for i, f in enumerate(t.files)
        )
        rows = solve(t)
        if period == "pooled":
            orig = [x for x in read(cert / "tables/pairs.csv") if x["task"] == "D6"]
            cols = [
                "a",
                "b",
                "calendar",
                "intact",
                "low",
                "high",
                "lead",
                "file",
                "separate",
            ]
            assert len(orig) == 6
            for x in orig:
                assert any(all(x[k] == str(r[k]) for k in cols) for r in rows)
        p = compile_scores(t, centered)
        limits = {n: [opt(t, p[n], h) for h in [False, True]] for n in t.names}
        for r in rows:
            a, b = r["a"], r["b"]
            (lo, li), (hi, ri) = limits[a][0], limits[b][1]
            r.update(
                centered=lo - hi,
                center_min_ids=" ".join(map(str, li)),
                center_max_ids=" ".join(map(str, ri)),
            )
            assert lo - hi <= r["low"]
            for side in ("low", "high"):
                ids = list(map(int, r[side + "_ids"].split()))
                assert p[a].value(ids) - p[b].value(ids) == r[side]
        results += rows
        for size in [6, 7] if period == "pooled" else [7]:
            ns = t.names[:size]
            chosen = [r for r in rows if r["a"] in ns and r["b"] in ns]
            for k in ["separate", "centered", "file", "lead", "best", "low"]:
                keep = roster(ns, chosen, k)
                summary.append(
                    dict(
                        period=period,
                        n=size,
                        files=t.n,
                        cap=t.cap,
                        method=k,
                        strict=sum(r[k] > 0 for r in chosen),
                        keep=len(keep.split()),
                        names=keep,
                    )
                )
        print(
            period,
            [(r["method"], r["strict"], r["names"]) for r in summary[-6:]],
            flush=True,
        )
    save(out / "pairs.csv", results)
    save(out / "summary.csv", summary)
    save(out / "calendar.csv", cal)


if __name__ == "__main__":
    run(Path(sys.argv[1]))
