"""Compile local lookup tables and provide a separate row-by-row replay."""

import numpy as np


SCALES = (1.0, 0.95, 1.05)
ROSTERS = ([], [6], [7], [8], [6, 8])


def prepare(d, bank, folder):
    """Each anchor has 32 entries, one per mask of itself and four predecessors.

    0:9 score increments; 9:12 false changes; 12:36 net lost hits (multiplier,
    notice, grouping, first-only); 36:39 false additions; 39 shared group bits.
    """
    n = d["n"]
    count = len(d["slots"])
    pos = np.flatnonzero(np.array(d["y"]) >= 15)
    assert pos[0] >= 8 and pos[-1] < n - 8  # no censored endpoint here
    mask = np.arange(32)
    table = np.zeros((count, 32, 40), dtype="i8")
    # A supplied service can extend every roster. Keep its costs outside
    # the event table so the frozen nine-column layout is unchanged.
    expanded = "rosters" in d
    width = len(d["models"]) if expanded else 9
    costs = np.zeros((count, 32, width), dtype="i8")
    base = np.zeros(width, dtype="i8")
    alerts = np.zeros((2 * n, 32, 3), bool)
    anchors, oldest = [], []
    for row, options in enumerate(d["options"]):
        options = np.array(options, dtype="i8")
        ids = options[:, 0]
        anchor = ids[0]
        anchors.append(anchor)
        oldest.append(ids[-2] if anchor >= 0 else -1)
        full = bank["ids"][row]
        assert ids[-1] == -1 and np.array_equal(ids[:-1], full[full >= 0])
        assert anchor - oldest[-1] < 5
        flags = np.r_[1 << (anchor - ids[:-1]), 0]  # fallback always survives
        selected = np.argmax((mask[:, None] & flags) == 0, axis=1)
        loss = options[selected, 1:] // 2
        base += loss[0]
        p = bank["p"][row, np.where(ids[selected] < 0, 4, selected), 0]
        positive = d["y"][row % n] >= 15
        assert np.allclose((p - positive) ** 2, loss[:, 0] / 1e10, atol=1e-10, rtol=0)
        h = p[:, None] > d["threshold"][row // n][0] * np.array(SCALES)
        assert np.array_equal(h[:, 0], options[selected, 1] % 2)
        alerts[row] = h
        if anchor < 0:
            continue
        costs[anchor] += loss - loss[0]
        if not positive:
            table[anchor, :, 9:12] += h != h[0]
            table[anchor, :, 36:39] += h & ~h[0]

    if not expanded:
        table[:, :, :9] = costs
    edges = set()
    for roster in d.get("rosters", [list(range(6)) + extra for extra in ROSTERS]):
        order = sorted(roster, key=base.__getitem__)
        edges.update(zip(order, order[1:]))
    assert expanded or all(base[i] < base[j] for i, j in edges)

    eligible = []
    for q, gap in enumerate((1, 8)):
        for group in np.split(pos, np.flatnonzero(np.diff(pos) > gap) + 1):
            start = group[0]
            for j, notice in enumerate((12, 24)):
                for first in (0, 1):
                    rows = [
                        i + k * n
                        for i in (group[:1] if first else group)
                        for k in (0, 1)
                        if 24 * (k + 1) - 3 * (i - start) >= notice
                    ]
                    a = max(anchors[r] for r in rows)
                    cols = np.arange(3) * 8 + j * 4 + q * 2 + first
                    h = np.zeros((32, 3), bool)
                    for r in rows:
                        if anchors[r] < 0:
                            h |= alerts[r, 0]
                        else:
                            assert a - oldest[r] < 5
                            h |= alerts[r, mask >> (a - anchors[r])]
                    if q and not first and not j and alerts[[start, start + n], 0, 2].any():
                        # Intact hit at the strictest first bin, then no hit
                        # anywhere in its quiet-day group at the loosest rule.
                        assert h[0, 1] and len(eligible) < 62
                        if a >= 0:
                            table[a, :, 39] += (~h[:, 1]).astype("i8") << len(eligible)
                        eligible.append(int(start))
                    if a >= 0:
                        table[a][:, 12 + cols] += h[0].astype(int) - h
    slots = np.array([s[:16] for s in d["slots"]], dtype="datetime64[m]")
    gaps = np.flatnonzero(np.diff(slots) != np.timedelta64(12, "h")) + 1
    if expanded:
        # Both scores and all event deltas are signed integers.
        assert width <= 10 and len(eligible) <= 62
        full = np.zeros((count, 32, 41), dtype="<i8")
        full[:, :, :width] = costs
        full[:, :, 10:] = table[:, :, 9:]
        full.tofile(folder / "terms.bin")
        with (folder / "panel.txt").open("w") as f:
            print(count, d["cap"], len(edges), len(gaps), d["runs"], d["match"], file=f)
            print(*gaps, file=f)
            for i, j in sorted(edges):
                print(i, j, base[j] - base[i], file=f)
        return
    with (folder / "panel.txt").open("w") as f:
        print(
            count,
            d["cap"],
            {"fixed-year25": 2, "fixed-year26": 4}[d["name"]],
            len(edges),
            len(gaps),
            file=f,
        )
        print(*base, *gaps, file=f)
        for i, j in sorted(edges):
            print(i, j, file=f)
    table.tofile(folder / "terms.bin")


def replay(d, bank, cases):
    """Replay selected lists without local tables. Intersect actual lost IDs."""
    n = d["n"]
    neg = np.tile(np.array(d["y"]) < 15, 2)
    idx = np.flatnonzero(~neg[:n])
    thr = np.repeat(np.array(d["threshold"])[:, 0], n)[:, None] * SCALES
    groups = [np.split(idx, np.flatnonzero(np.diff(idx) > j) + 1) for j in (1, 8)]
    parent = {i: g[0] for g in groups[1] for i in g}

    def times(indices):
        origin = np.datetime64(d["begin"][:16])
        return [str(origin + np.timedelta64(int(i) * 3, "h")) + "Z" for i in sorted(indices)]

    def score(drop):
        rows = [next(o for o in row if o[0] not in drop) for row in d["options"]]
        scores = (np.array(rows, dtype="i8")[:, 1:] // 2).sum(axis=0)
        surviving = ~np.isin(bank["ids"], [*drop, -1])
        pick = np.argmax(np.column_stack([surviving, np.ones(2 * n, bool)]), axis=1)
        alerts = bank["p"][np.arange(2 * n), pick, 0][:, None] > thr
        assert np.array_equal(alerts[:, 0], np.array(rows)[:, 1] % 2)
        hits = []
        for t in range(3):
            for lead in (12, 24):
                for gs in groups:
                    for first in (False, True):
                        found = set()
                        for g in gs:
                            for i in g[:1] if first else g:
                                if any(
                                    alerts[i + k * n, t] and 3 * (i - g[0]) + lead <= 24 * (k + 1)
                                    for k in (0, 1)
                                ):
                                    found.add(g[0])
                                    break
                        hits.append(found)
        return scores, alerts, hits

    s0, h0, e0 = score(set())
    eligible = sorted(e0[19])
    out = {}
    for name, case in cases.items():
        drop = set(case["files"])
        assert len(drop) <= d["cap"] and all(0 <= i < len(d["slots"]) for i in drop)
        slots = np.array([d["slots"][i][:16] for i in sorted(drop)], dtype="datetime64[m]")
        assert (np.diff(slots) != np.timedelta64(12, "h")).sum() <= 1
        s, h, e = score(drop)
        preserved = True
        for roster in d.get("rosters", [list(range(6)) + extra for extra in ROSTERS]):
            order = sorted(roster, key=s0.__getitem__)
            preserved &= bool(
                np.array_equal(np.sign(np.diff(s0[order])), np.sign(np.diff(s[order])))
            )
        assert preserved or case.get("manual", False)
        lost = [before - after for before, after in zip(e0, e)]
        gain = [after - before for before, after in zip(e0, e)]
        net = [len(l) - len(g) for l, g in zip(lost, gain)]
        common = set.intersection(*[{parent[i] for i in l} for l in lost])
        mask = sum(1 << eligible.index(i) for i in common)
        change = (h[neg] != h0[neg]).sum(axis=0)
        add = (h[neg] & ~h0[neg]).sum(axis=0)
        if "vector" in case:
            deltas = list(s - s0)
            if "rosters" in d:
                deltas += [0] * (10 - len(s))
            assert deltas + list(change) + net + list(add) + [mask] == case["vector"]
        merged = (h[:n, 0] | h[n:, 0]) & neg[:n]
        out[name] = dict(
            files=sorted(drop),
            net=net,
            changed=change.tolist(),
            added=add.tolist(),
            common=times(common),
            mask=mask,
            delta_brier_x1000=round(float(s[0] - s0[0]) / (2 * n * 1e7), 8),
            false_hours=int(merged.sum() * 3),
            lost=[times(x) for x in lost],
            gained=[times(x) for x in gain],
        )
        if "rosters" in d:
            selected = out[name]
            selected["ranks_preserved"] = preserved
            selected["brier_x1000"] = dict(zip(d["models"], (s / (2 * n * 1e7)).tolist()))
            selected["timely"] = [len(z) for z in e]
            selected["false_hours_by_lead"] = [
                int(v.sum() * 3) for v in (h[:, 0] & neg).reshape(2, n)
            ]
            selected["false_changes"] = [
                dict(
                    lead_h=24 * (int(i) // n + 1),
                    target=times([i % n])[0],
                    action="added" if h[i, 0] else "removed",
                )
                for i in np.flatnonzero(neg & (h[:, 0] != h0[:, 0]))
            ]
    if "rosters" in d:
        return dict(hits=[len(s) for s in e0], eligible=times(eligible), cases=out)
    return dict(
        hits=[len(s) for s in e0],
        eligible=times(eligible),
        cases=out,
        fallback=controls(d, dict(out, intact=len(e0[0]))),
    )


def controls(panel, evidence):
    """Hold the lost IDs and the initially affected rows fixed, vary fallback."""
    n = panel["n"]
    rows = panel["options"]
    observed = np.array(panel["y"]) >= 15
    pos = np.flatnonzero(observed)
    groups = np.split(pos, np.flatnonzero(np.diff(pos) > 1) + 1)
    intact = np.array([row[0][1:] for row in rows], dtype="i8")
    out = {}
    for name in ("original", "matched", "joint"):
        keys = evidence[name]
        lost = set(keys["files"])
        changed = [r[0][0] in lost for r in rows]
        result = dict(affected=[sum(changed[:n]), sum(changed[n:])])
        for policy in ("chain", "one_step", "direct_base"):

            def choose(row):
                if row[0][0] not in lost:
                    return row[0]
                if policy == "one_step":
                    return row[1]  # diagnostic: can reuse a lost source
                if policy == "direct_base":
                    return row[-1]
                return next(v for v in row if v[0] not in lost)

            selected = np.array([choose(row) for row in rows], dtype="i8")
            files = selected[:, 0]
            before = (intact // 2).sum(0)
            after = (selected[:, 1:] // 2).sum(0)
            orders = [sorted([*range(6), *add], key=before.__getitem__) for add in ROSTERS]
            ranked = all(np.all(np.diff(after[order]) > 0) for order in orders)
            h = (selected[:, 1] % 2).astype(bool)
            hits = sum(
                any(h[i + k * n] for i in g for k in (0, 1) if 3 * (i - g[0]) + 12 <= 24 * (k + 1))
                for g in groups
            )
            false = (intact[:, 0] % 2 != h) & ~np.tile(observed, 2)
            summary = dict(
                reused=int(np.isin(files, list(lost)).sum()),
                older=int(np.sum((files >= 0) & changed)),
                ranked=ranked,
                hits=int(hits),
                false_changes=int(false.sum()),
            )
            if policy == "chain":
                assert ranked and not summary["reused"]
                assert summary["false_changes"] == keys["changed"][0]
                assert summary["hits"] == evidence["intact"] - keys["net"][0]
            result[policy] = summary
        out[name] = result
    return out
