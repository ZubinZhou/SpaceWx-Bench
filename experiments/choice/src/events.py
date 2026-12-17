"""Exact vulnerability of distinct, timely warnings under the same file constraints.

The outcome is the loss of an originally timely event (even if another one is
gained) or the net number of missed events. Credit the better of both leads.
Retain the service identity, no retrospective switching within a period.
"""

import argparse
from collections import defaultdict
from pathlib import Path

from branches import branch
from common import HERE, PRIMARY, load, need, np, sha, write
from dp_adapter import Problem, bounds, negative
from metrics import alert_fields, outcomes, panel, position, scores


def encode_mask(values):
    return " ".join(map(str, values))


def event_map(d, q, g, first, flags, visit=None):
    """Enumerate the whole local span, INCLUDING slots between linked files.

    Losses outside the interval cannot change the event. Deleting them from
    either end of a mask can only reduce its size and number of strict runs.
    """
    linked = []
    for lead in range(2):
        for i in g:
            margin = 24 * (lead + 1) - 3 * (int(i) - int(g[0]))
            if margin >= 12:
                linked.append((int(i) + d.t * lead, margin))
    files = [int(j) for i, _ in linked for j in d.ids[i] if j >= 0]
    start = min(files, default=0)
    span = max(files, default=-1) - start + 1
    need(span <= 13, "event span")
    digits = np.arange(1 << span)
    lost = (digits[:, None] >> np.arange(span)) & 1
    time = np.full((len(digits), d.m), -10000, dtype=int)
    for i, h in linked:
        k = np.zeros(len(digits), int)
        for level, j in enumerate(d.ids[i]):
            if j < 0:
                break
            k += (k == level) & lost[:, j - start].astype(bool)
        hit = flags[i, k]
        time = np.maximum(time, np.where(hit, h, -10000))
    time0 = np.where(first >= 12, first, -10000)
    need(np.array_equal(time[0], time0), "nominal onset")
    cut = d.cuts[start : start + span]
    last = np.zeros_like(lost)
    last[:, 1:] = lost[:, :-1]
    ok = (((last == 0) | (cut != 0)) * lost).sum(1) <= 2
    valid = np.flatnonzero(ok & (lost.sum(1) <= d.cap))
    ordered = valid[np.argsort(lost[valid].sum(1), kind="stable")]
    if visit is not None:
        visit(start, lost[ordered], (time[ordered] < 12) & (time0 >= 12))
    records = []
    for j, m in enumerate(d.models):
        aim = time[ordered, j]
        changed = np.flatnonzero((aim >= 12) != (time0[j] >= 12))
        later = np.flatnonzero((aim < time0[j]) & (aim >= 12))
        r = dict(
            panel=d.name,
            model=m,
            onset=d.target[g[0]],
            end_bin=d.target[g[-1]],
            peak_kp_thirds=int(d.kp[g].max()),
            first_h=int(first[j]) if first[j] > -10000 else "",
            timely=int(time0[j] >= 12),
            span=span,
        )
        for tag, options in [("flip", changed), ("shorter", later)]:
            mask = (
                ()
                if not len(options)
                else tuple(map(int, start + np.flatnonzero(lost[ordered[options[0]]])))
            )
            r[tag + "_k"] = len(mask) if mask else ""
            r[tag + "_index"] = encode_mask(mask)
        records.append(r)
    # Boolean finite differences yield exact coefficients for joint masks.
    fail = time < 12
    change = np.stack((fail, fail & (time0 >= 12), (time < time0)), axis=1).astype(int)
    for i in range(span):
        u = change.reshape(-1, 2, 1 << i, 3, d.m)
        u[:, 1] -= u[:, 0]
    terms = {
        tuple(map(int, start + np.flatnonzero(lost[i]))): change[i]
        for i in np.flatnonzero(np.any(change, axis=(1, 2)))
    }
    return records, terms


def examine(d, q, rule):
    tot = defaultdict(lambda: np.zeros((3, d.m), np.int64))
    ix = np.arange(len(d.ids))

    def measured(mask):
        pos = position(d, mask)
        p = d.p[ix, pos]
        return alert_fields(d, p, q, combined=True, index=pos)

    full = measured([])
    flags = d.flags if hasattr(d, "flags") else d.p > np.repeat(q, d.t, axis=0)[:, None, :]
    data = []
    for k, g in enumerate(full.events):
        rows, terms = event_map(d, q, g, full.first[0, k], flags)
        data += rows
        for term, change in terms.items():
            tot[term] += change
    need(np.array_equal(tot[()][0], full.miss[0]), "miss count")
    h0 = full.hit[0]
    cuts = list(map(int, np.flatnonzero(d.cuts)))
    caps = sorted({min(i, d.cap) for i in [1, 2, d.n // 100, d.cap]})
    summary = []
    for j, m in enumerate(d.models):
        vulnerable = sum(1 for r in data if r["model"] == m and r["timely"] and r["flip_k"])
        for s, tag in enumerate(["missed", "lost", "worse"]):
            p = Problem(
                tuple(map(str, d.files)),
                int(tot[()][s, j]),
                {k: -int(v[s, j]) for k, v in tot.items() if k and v[s, j]},
            )
            high = bounds(negative(p), caps, limits=[2], cuts=cuts)
            for limit in caps:
                loss, mask = high[limit, 2]
                z = measured(mask)
                h = z.hit[0]
                lost = h0[:, j] & ~h[:, j]
                gained = ~h0[:, j] & h[:, j]
                later = h0[:, j] & h[:, j] & (full.first[0, :, j] > z.first[0, :, j])
                need(
                    -loss
                    == [int((~h[:, j]).sum()), int(lost.sum()), int(lost.sum() + later.sum())][s],
                    "event witness",
                )
                need(int(lost.sum()) <= vulnerable, "per-event bound")
                b, den, _ = scores(d, mask)
                label = lambda sel: " ".join(
                    str(d.target[g[0]]) for i, g in enumerate(full.events) if sel[i]
                )
                summary.append(
                    dict(
                        panel=d.name,
                        rule=rule,
                        model=m,
                        goal=tag,
                        cap=limit,
                        events=len(h),
                        nominal=int(h0[:, j].sum()),
                        at_risk=vulnerable,
                        upper=-loss,
                        after=int(h[:, j].sum()),
                        lost=int(lost.sum()),
                        gained=int(gained.sum()),
                        shorter=int(later.sum()),
                        false_runs=int(z.alarms[0, j]),
                        false_h=int(z.hours[0, j]),
                        brier=b[j] / den,
                        rank=int(1 + (b < b[j]).sum()),
                        removed=len(mask),
                        indices=encode_mask(mask),
                        lost_utc=label(lost),
                        gained_utc=label(gained),
                        shorter_utc=label(later),
                    )
                )
    return [dict(rule=rule, **r) for r in data], summary


def main(a):
    a.out.mkdir(parents=True, exist_ok=False)
    seal = load(a.seal)
    need(seal["pins"] == sha(a.bank / "pins.json"), "seal")
    records = []
    out = []
    for name in PRIMARY:
        for rule in ["primary", "terminal", "covered"]:
            if rule == "primary":
                d = outcomes(panel(a.bank, name))
                q = np.array(seal[name.split("-")[0]]["thresholds"]["5"])
            else:
                d, (q, _, _, _) = branch(a.bank, seal, name, rule)
            data, rows = examine(d, q, rule)
            records += data
            out += rows
            print(name, rule, len(rows), flush=True)
    write(a.out / "event_limits.csv", out)
    write(a.out / "event_detail.csv", records)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("bank", type=Path)
    p.add_argument("out", type=Path)
    p.add_argument("--seal", type=Path, default=HERE / "results/seal.json")
    main(p.parse_args())
