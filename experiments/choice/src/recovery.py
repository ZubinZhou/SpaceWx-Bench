"""Trace evidence changes on the issue grid and replay a two-source fallback.

For each decision use the latest eligible slot from either IEM/WMO or the
archive modification clock. Prefer WMO in a tie. No Kp truth enters routing.
Also bound every subset of whole missing-slot runs at the recorded locations.
"""

import argparse
from pathlib import Path

from bounds import problem
from common import HERE, load, need, np, save, sha, write
from compile_scores import compiled
from dp_adapter import bounds, negative
from metrics import alert_fields, integer_loss, outcomes, panel, scores


def slots(d):
    first = d.ids[:, 0]
    return np.where(first >= 0, d.slots[first], "")


def selection(w, m):
    need(np.allclose(w.p[:, -1], m.p[:, -1], atol=0, rtol=0), "different terminal")
    ws, ms = slots(w), slots(m)
    use = ms > ws
    p = np.where(use[:, None], m.p[:, 0], w.p[:, 0])
    return use, p


def rows(d, w, m, q):
    use, p = selection(w, m)
    alt = slots(m)
    keys = np.where(use, alt, slots(w))
    records = []
    actions = []
    ref = alert_fields(d, d.p[:, 0], q, combined=True)
    cases = [("header", d.p[:, 0], slots(d)), ("wmo", w.p[:, 0], slots(w)), ("latest", p, keys)]
    y = d.kp
    alerts = [alert_fields(d, v, q, combined=True) for _, v, _ in cases]
    impacts = set()
    for k, g in enumerate(ref.events):
        if any(np.any(z.hit[0, k] != ref.hit[0, k]) for z in alerts):
            impacts.update((int(i), k) for i in g)
    for (view, v, clock), z in zip(cases, alerts):
        b = integer_loss(d, v, d.y[:, None]).sum(0)
        for j, model in enumerate(d.models):
            changed = ref.hit[0, :, j] != z.hit[0, :, j]
            records.append(
                dict(
                    panel=d.name,
                    view=view,
                    model=model,
                    rows=len(d.ids),
                    dual_adds=int(use.sum()),
                    different_decisions=int(np.sum((alerts[1].z[:, :, j] != z.z[:, :, j]))),
                    brier=b[j] / d.den,
                    rank=int(1 + (b < b[j]).sum()),
                    events=z.n,
                    timely=int(z.hit[0, :, j].sum()),
                    lost=int((ref.hit[0, :, j] & changed).sum()),
                    gained=int((z.hit[0, :, j] & changed).sum()),
                    false_runs=int(z.alarms[0, j]),
                    false_h=int(z.hours[0, j]),
                )
            )
            for i, k in sorted(impacts):
                onset = z.events[k][0]
                for h in [0, 1]:
                    u = h * d.t + i
                    source = (
                        "modified"
                        if view == "latest" and use[u]
                        else "wmo"
                        if view == "latest"
                        else view
                    )
                    actions.append(
                        dict(
                            panel=d.name,
                            view=view,
                            model=model,
                            onset=d.target[onset],
                            lead=d.lead[u],
                            issue=d.issue[u],
                            target=d.target[u],
                            observed_thirds=y[u],
                            origin=source if clock[u] else "fallback",
                            slot=clock[u],
                            probability=v[u, j],
                            cutoff=q[h, j],
                            alert=int(z.z[h, i, j]),
                            advance_h=d.lead[u] - 3 * (i - onset),
                            timely_event=int(z.hit[0, k, j]),
                        )
                    )
    return records, actions


def subsets(d, w, q):
    available = set(w.slots)
    missing = [i for i, s in enumerate(d.slots) if s not in available]
    groups = []
    for i in missing:
        if not groups or i != groups[-1][-1] + 1 or d.cuts[i]:
            groups.append([])
        groups[-1].append(i)
    r = len(groups)
    need(r <= 12, "burst count")
    c = compiled(d, q, combined=True)
    # Per-burst statistics need the full fallback chain, including earlier slots.
    records = []
    for digit in range(1 << r):
        ids = [j for j in range(r) if digit >> j & 1]
        lost = [i for j in ids for i in groups[j]]
        state = 0
        prior = -20
        z = c.base.copy()
        for i in lost:
            state = (state << (i - prior - 1)) & (c.inc.shape[1] - 1)
            z += c.inc[i, state]
            state = (2 * state + 1) & (c.inc.shape[1] - 1)
            prior = i
        if digit in [0, 2**r - 1] or len(ids) == 1:
            b, den, p = scores(d, lost)
            check = alert_fields(d, p, q, combined=True)
            need(
                np.array_equal(
                    z, np.stack([b, check.miss[0], check.alarms[0], check.hours[0] // 3])
                ),
                "burst subset",
            )
        for j, k in enumerate(d.models):
            records.append(
                dict(
                    panel=d.name,
                    subset=digit,
                    model=k,
                    groups=len(ids),
                    removed=len(lost),
                    brier=z[0, j] / c.den,
                    rank=int(1 + (z[0] < z[0, j]).sum()),
                    missed=z[1, j],
                    false_runs=z[2, j],
                    false_h=z[3, j] * 3,
                )
            )
    # Same count and burst budgets, arbitrary placements. These are bounds, not dated evidence.
    extrema = []
    cuts = list(map(int, np.flatnonzero(d.cuts)))
    for j, k in enumerate(d.models):
        for label, rival in [("miss", None), ("brier", None)] + [
            ("brier", h) for h in range(d.m) if h != j
        ]:
            prob = problem(d, c, label, j, rival)
            worst = bounds(negative(prob), [len(missing)], limits=[2, r], cuts=cuts)
            for limit in [2, r]:
                val, idx = worst[len(missing), limit]
                b, den, v = scores(d, idx)
                z = alert_fields(d, v, q, combined=True)
                goal = (
                    z.miss[0, j]
                    if label == "miss"
                    else b[j] - (b[rival] if rival is not None else 0)
                )
                need(-val == goal, "trace stress")
                extrema.append(
                    dict(
                        panel=d.name,
                        model=k,
                        metric=label,
                        rival=d.models[rival] if rival is not None else "",
                        cap=len(missing),
                        runs=limit,
                        upper=-val / (den if label == "brier" else 1),
                        removed=len(idx),
                        indices=" ".join(map(str, idx)),
                    )
                )
    return records, extrema, groups


def main(a):
    frozen = load(a.seal)
    need(frozen["pins"] == sha(a.bank / "pins.json"), "seal")
    a.out.mkdir(parents=True, exist_ok=False)
    out = [[], [], [], []]
    groups = {}
    for name in ["fixed-year25", "fixed-year26"]:
        d, w, m = [outcomes(panel(a.bank, name + k)) for k in ["", "-wmo", "-modified"]]
        need(
            all(
                np.array_equal(d.target, z.target) and np.array_equal(d.issue, z.issue)
                for z in (w, m)
            ),
            "calendar",
        )
        q = np.array(frozen["fixed"]["thresholds"]["5"])
        metrics, actions = rows(d, w, m, q)
        stats, extrema, groups[name] = subsets(d, w, q)
        for data, part in zip(out, [metrics, actions, stats, extrema]):
            data += part
    for key, data in zip(["recovery", "changed_events", "subsets", "placements"], out):
        write(a.out / (key + ".csv"), data)
    save(a.out / "groups.json", groups)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("bank", type=Path)
    p.add_argument("out", type=Path)
    p.add_argument("--seal", type=Path, default=HERE / "results/seal.json")
    main(p.parse_args())
