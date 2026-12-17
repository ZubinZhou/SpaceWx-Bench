"""Validation-matched numerical bulletin decisions and a coverage composition check.

No binary decision here is a record of an official warning. No numerical score
is imputed to the binary comparator. See OPERATING.md for the exact scope.
"""

import argparse
from copy import copy
from pathlib import Path

from bounds import problem
from budgets import indices, maximum
from common import HERE, VALID, load, need, np, save, sha, write
from compile_scores import compiled
from dp_adapter import negative
from inputs import view
from metrics import alert_fields, outcomes, panel, position
from recovery import selection


def services(bank, name):
    d = outcomes(panel(bank, name))
    family, period, *clock = name.split("-")
    v = view(family, period, clock[0] if clock else "header")
    need(np.array_equal(v.ids, d.ids) and np.array_equal(d.files, v.files), "bulletin lineage")
    d.cover = np.column_stack((v.ids >= 0, np.zeros(len(v.ids), bool)))
    d.raw = np.column_stack((np.rint(3 * v.x[..., 1]) >= 15, np.zeros(len(v.ids), bool)))
    need(not (d.raw & ~d.cover).any(), "raw flags")
    return d


def matched(d):
    need(d.name in VALID.values(), "validation data")
    cut = []
    counts = []
    for h in [24, 48]:
        active = (d.lead == h) & (d.y == 0) & d.cover[:, 0]
        budget = int(d.raw[active, 0].sum())
        p = d.p[active, 0, :5]
        need(0 <= budget < len(p), "covered negatives")
        q = np.sort(p, axis=0)[-1 - budget]
        need(np.all((p > q).sum(0) <= budget), "validation allowance")
        cut.append(q.tolist())
        counts.append(
            dict(
                lead=h,
                covered_negatives=int(active.sum()),
                budget=budget,
                achieved=(p > q).sum(0).tolist(),
            )
        )
    return cut, counts


def flagged(d, threshold, terminal):
    # Columns 0..4 are the same five covered models. The last column now
    # holds the numerical reference action. Only Boolean metrics are used.
    a = copy(d)
    a.models = d.models[:5] + ["bulletin"]
    q = np.repeat(np.asarray(threshold), d.t, axis=0)[:, None, :]
    flags = np.concatenate([d.p[:, :, :5] > q, d.raw[:, :, None]], axis=2)
    if terminal is None:
        backup = np.zeros_like(d.cover)
    else:
        backup = d.p[:, :, -1] > np.repeat(np.asarray(terminal), d.t)[:, None]
    a.flags = np.where(d.cover[:, :, None], flags, backup[:, :, None])
    need(np.all(a.flags[~d.cover] == a.flags[~d.cover][:, -1:]), "action mismatch")
    return a


def decision(d, mask):
    pos = position(d, mask)
    return alert_fields(
        d, d.p[np.arange(len(pos)), pos], np.zeros((2, d.m)), index=pos, combined=True
    )


def summary(d, z):
    rows = []
    for j, m in enumerate(d.models):
        v = dict(
            model=m,
            events=z.n,
            timely=z.n - int(z.miss[0, j]),
            starts=int(z.alarms[0, j]),
            hours=int(z.hours[0, j]),
        )
        for l, h in enumerate([24, 48]):
            yn = d.y[: d.t] == 0
            v["fp" + str(h)] = int(z.z[l, yn, j].sum())
        rows.append(v)
    return rows


def evaluate(d):
    z = decision(d, [])
    rows = summary(d, z)
    # A virtual column alarms if either comparator alarms. For any fixed
    # episode, a missed alert by A minus a miss by the union counts a hit
    # unique to B. This tests identity, even when total counts agree.
    union = copy(d)
    union.flags = np.concatenate([d.flags, d.flags | d.flags[:, :, -1:]], axis=2)
    union.p = np.concatenate([d.p, d.p], axis=2)
    union.m = d.m * 2
    c = compiled(union, np.zeros((2, union.m)), combined=True)
    baseline = np.stack([z.miss[0], z.alarms[0], z.hours[0] // 3])
    need(np.array_equal(c.base[1:, : d.m], baseline), "numerical baseline")
    for j, row in enumerate(rows):
        for key, i, other in [("bulletin_only", j, 5), ("model_only", 5, j)]:
            p = problem(d, c, "miss", i, d.m + j)
            val, mask = maximum(d, p)
            hit = decision(d, mask).hit[0]
            row[key] = int((~z.hit[0, :, i] & z.hit[0, :, other]).sum())
            row["max_" + key] = val
            row["max_" + key + "_ids"] = indices(mask)
            need(
                int((~hit[:, i] & hit[:, other]).sum()) == val >= row[key],
                "single-service detections",
            )
        for metric, ref, sign, col in [
            ("miss", None, 1, "max_miss"),
            ("hours", None, 1, "max_hours"),
            ("miss", 5, 1, "min_hit_diff"),
            ("miss", 5, -1, "max_hit_diff"),
            ("hours", 5, -1, "min_hour_diff"),
            ("hours", 5, 1, "max_hour_diff"),
            ("false", 5, -1, "min_start_diff"),
            ("false", 5, 1, "max_start_diff"),
        ]:
            p = problem(d, c, metric, j, ref)
            val, mask = maximum(d, p if sign == 1 else negative(p))
            fields = decision(d, mask)
            x = dict(miss=fields.miss[0], hours=fields.hours[0], false=fields.alarms[0])[metric]
            need(int(x[j] - (x[ref] if ref is not None else 0)) == sign * val, "paired witness")
            row[col] = (-1 if "hit_diff" in col else 1) * sign * val
            row[col + "_ids"] = indices(mask)
        row["minimum"] = z.n - row["max_miss"]
        for k, key in [("hit", "timely"), ("hour", "hours"), ("start", "starts")]:
            diff = row[key] - rows[5][key]
            need(row["min_" + k + "_diff"] <= diff <= row["max_" + k + "_diff"], "paired bounds")
    return rows


def joined(w, m):
    use, _ = selection(w, m)
    need(np.array_equal(w.target, m.target) and np.array_equal(w.issue, m.issue), "source pair")
    return np.where(use[:, None], m.flags[:, 0], w.flags[:, 0])


def route(w, m, rule):
    out = []
    joined_grid = copy(w)
    del joined_grid.flags
    for source, flags in [("wmo", w.flags[:, 0]), ("dual", joined(w, m))]:
        z = alert_fields(joined_grid, flags, np.full((2, w.m), 0.5), combined=True)
        if source == "wmo":
            need(np.array_equal(z.hit, decision(w, []).hit), "wire view")
        for j, row in enumerate(summary(w, z)):
            ids = np.flatnonzero(z.hit[0, :, j])
            events = " ".join(str(w.target[z.events[i][0]]) for i in ids)
            out.append(
                dict(panel=w.name, terminal=rule, archive=source, **row, detected_utc=events)
            )
    return out


def parts(d, h, j, q):
    ids = (d.y == 0) & (d.lead == h)
    yes = d.p[ids, 0, j] > q
    v = d.cover[ids, 0]
    return dict(
        n=len(v),
        fp=int(yes.sum()),
        covered=int(v.sum()),
        fp_covered=int((yes & v).sum()),
        uncovered=int((~v).sum()),
        fp_uncovered=int((yes & ~v).sum()),
    )


def decompose(v, d, cuts):
    for tag, settings in cuts.items():
        q = np.asarray(settings)
        for i, h in enumerate([24, 48]):
            for j, m in enumerate(d.models):
                a = parts(v, h, j, q[i, j])
                b = parts(d, h, j, q[i, j])
                p = a["fp"] / a["n"]
                t = b["fp"] / b["n"]
                ok = all(a[k] or not b[k] for k in ["covered", "uncovered"])
                mix = (
                    sum(b[k] * a["fp_" + k] / a[k] for k in ["covered", "uncovered"] if a[k])
                    / b["n"]
                    if ok
                    else None
                )
                yield dict(
                    validation=v.name,
                    panel=d.name,
                    rule=tag,
                    model=m,
                    lead=h,
                    threshold=q[i, j],
                    **{"v_" + k: r for k, r in a.items()},
                    **b,
                    validation_rate=p,
                    test_rate=t,
                    standardized=mix if ok else "",
                    composition=mix - p if ok else "",
                    within=t - mix if ok else "",
                )


def main(a):
    a.out.mkdir(parents=True)
    budget = load(a.policy)
    need(sha(a.bank / "pins.json") == budget["pins"], "alarm seal")
    plan = dict(plan=sha(HERE / "OPERATING.md"), bank=budget["pins"], families={})
    frames = {}
    rows = []
    archive = []
    drift = []
    panels = {
        "fixed": [
            "fixed-year25",
            "fixed-year26",
            "fixed-later",
            "fixed-year25-wmo",
            "fixed-year26-wmo",
        ],
        "rolling": ["rolling-later"],
    }
    for fam in panels:
        v = services(a.bank, VALID[fam])
        settings = budget["policy"][fam]["settings"]
        q, cnt = matched(v)
        select = {}
        cuts = {
            "ordinary": settings["ordinary5"]["thresholds"],
            "stress": settings["stress5"]["thresholds"],
        }
        frames[fam] = (v, cuts)
        for tag, r in [("silent", None), ("base", np.array(cuts["ordinary"])[:, 5].tolist())]:
            data = evaluate(flagged(v, q, r))
            chosen = min(data, key=lambda x: (-x["timely"], x["hours"]))["model"]
            select[tag] = dict(terminal=r, chosen=chosen)
            rows.extend(dict(panel=v.name, terminal=tag, chosen=chosen, **x) for x in data)
        plan["families"][fam] = dict(q=q, counts=cnt, rules=select)
    pin = a.out / "operating.json"
    save(pin, plan)
    for fam, pr in load(pin)["families"].items():
        for name in panels[fam]:
            d = services(a.bank, name)
            v, cuts = frames[fam]
            drift += list(decompose(v, d, cuts))
            for tag, r in pr["rules"].items():
                f = flagged(d, pr["q"], r["terminal"])
                rows.extend(
                    dict(panel=name, terminal=tag, chosen=r["chosen"], **x) for x in evaluate(f)
                )
                if name.endswith("-wmo"):
                    m = services(a.bank, name.replace("-wmo", "-modified"))
                    archive += route(f, flagged(m, pr["q"], r["terminal"]), tag)
            print(name, "complete", flush=True)
    write(a.out / "operating.csv", rows)
    write(a.out / "operating_archive.csv", archive)
    write(a.out / "composition.csv", drift)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("bank", type=Path)
    p.add_argument("out", type=Path)
    p.add_argument("--policy", type=Path, default=HERE / "results/alarm_selection.json")
    main(p.parse_args())
