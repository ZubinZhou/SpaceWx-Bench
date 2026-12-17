"""Post-hoc archive comparison and signals visible before a hypothetical loss.

Reconcile slots with an independently timestamped archive. This is coverage,
not a receiver log. Compare equal-length windows after high and low forecasts.
"""

import argparse
from collections import defaultdict
from pathlib import Path

from common import HERE, HOUR, dt, load, need, np, read, save, sha, stamp, write
from compile_scores import compiled
from metrics import alert_fields, outcomes, panel, position, runs, scores


def audit(bank, a, q):
    wmo = outcomes(panel(bank, a.name + "-wmo"))
    mod = outcomes(panel(bank, a.name + "-modified"))
    wire_slots = set(wmo.slots)
    mask = [j for j, s in enumerate(a.slots) if s not in wire_slots]
    extra = list(set(wmo.slots) - set(a.slots))

    def chosen(d, lost):
        pos = position(d, lost)
        i = d.ids[np.arange(len(d.ids)), np.minimum(pos, 3)]
        return np.where((pos >= 4) | (i < 0), "", d.slots[i])

    initial = chosen(a, [])
    z0 = alert_fields(a, a.p[:, 0], q, combined=True)
    records = []
    for name, d, lost in [
        ("header", a, []),
        ("modified", mod, []),
        ("common_slots", a, mask),
        ("wmo", wmo, []),
    ]:
        need(np.array_equal(a.target, d.target) and np.array_equal(a.issue, d.issue), "schedule")
        b, den, v = scores(d, lost)
        other = chosen(d, lost)
        z = alert_fields(d, v, q, combined=True)
        u = alert_fields(d, v, q)
        for j, m in enumerate(d.models):
            before = z0.hit[0, :, j]
            after = z.hit[0, :, j]
            changed = np.abs(a.p[:, 0, j] - v[:, j]) > 1.0e-12
            list_onsets = lambda x: " ".join(
                str(d.target[g[0]]) for k, g in enumerate(z.events) if x[k]
            )
            records.append(
                dict(
                    panel=a.name,
                    view=name,
                    model=m,
                    header_files=a.n,
                    wire_files=wmo.n,
                    absent=len(mask),
                    wire_only=len(extra),
                    strict_runs=runs(a, set(mask)),
                    header_cap=a.cap,
                    selected_changed=int((initial != other).sum()),
                    probability_changed=int(changed.sum()),
                    same_slot_changed=int((changed & (initial == other)).sum()),
                    brier=b[j] / den,
                    rank=int(1 + (b < b[j]).sum()),
                    timely=int(after.sum()),
                    lost=list_onsets(before & ~after),
                    gained=list_onsets(after & ~before),
                    alert_rows=int(
                        (u.z[:, :, j] != (a.p[:, 0, j].reshape(2, -1) > q[:, j, None])).sum()
                    ),
                    false_runs=int(z.alarms[0, j]),
                    false_h=int(z.hours[0, j]),
                )
            )
    return records, mask


def prior(bank):
    # Read only forecast tables. A previous valid slot supplies exactly two future days.
    from inputs import records

    grouped = defaultdict(dict)
    for t, options in records("header").items():
        for slot, printed, _, kp, file in options:
            grouped[slot][t] = (file, printed, kp)
    for name in ["fixed-year25", "fixed-year26"]:
        d = panel(bank, name)
        for i, s in enumerate(d.slots):
            previous = stamp(dt(s) - 12 * HOUR)
            v = list(grouped[previous].values())
            if len(v) != 16 or max(b for a, b, c in v) >= s:
                continue
            need(len({a for a, b, c in v}) == 1, "prior file")
            yield dict(
                panel=name,
                index=i,
                slot_utc=s,
                prior_utc=previous,
                printed_utc=v[0][1],
                prior=v[0][0],
                peak_forecast_thirds=max(c for a, b, c in v),
            )


def alerted(d, q, m, table):
    up = {int(r["index"]): int(r["peak_forecast_thirds"]) for r in table if r["panel"] == d.name}
    j = d.models.index(m)
    c = compiled(d, q, combined=True)
    for size in (1, 2, 6, 12):
        groups = defaultdict(list)
        for start in range(d.n - size + 1):
            if start not in up or d.cuts[start + 1 : start + size].sum():
                continue
            top = d.ids[:, 0]
            altered = (top >= start) & (top < start + size)
            n24, n48 = altered.reshape(2, -1).sum(1)
            count = altered.reshape(2, -1).any(0).sum()
            if not count:
                continue
            z = np.zeros_like(c.base)
            state = 0
            for k in range(start, start + size):
                z += c.inc[k, state]
                state = ((state << 1) + 1) & (c.inc.shape[1] - 1)
            if start % 61 == 0:
                b, den, v = scores(d, range(start, start + size))
                w = alert_fields(d, v, q, combined=True)
                need(
                    np.array_equal(
                        c.base + z, np.stack([b, w.miss[0], w.alarms[0], w.hours[0] // 3])
                    ),
                    "window",
                )
            key = d.slots[start][:7], d.slots[start][11:13], n24, n48, count
            groups[key].append((start, z[:, j]))
        for k, rows0 in groups.items():
            for i, a in rows0:
                if up[i] < 15:
                    continue
                controls = [z for z in rows0 if up[z[0]] < 15 and abs(i - z[0]) >= size]
                common = dict(
                    panel=d.name,
                    length=size,
                    model=m,
                    file=i,
                    begin=d.slots[i],
                    prior_peak=up[i],
                    n24=k[2],
                    n48=k[3],
                    targets=k[4],
                    matched=int(bool(controls)),
                )
                u, other = (
                    min(controls, key=lambda z: (abs(i - z[0]), z[0]))
                    if controls
                    else ("", [None] * 4)
                )
                yield dict(
                    **common,
                    control=u,
                    control_begin=d.slots[u] if controls else "",
                    control_peak=up.get(u, ""),
                    high_delta=a[0] / c.den,
                    low_delta=other[0] / c.den if controls else "",
                    high_miss=a[1],
                    low_miss=other[1],
                    high_false=a[2],
                    low_false=other[2],
                    high_h=3 * a[3],
                    low_h=3 * other[3] if controls else "",
                )


def main(a):
    if a.prior:
        write(a.out, prior(a.bank))
        return
    frozen = load(a.seal)
    need(frozen["pins"] == sha(a.bank / "pins.json"), "seal")
    table = read(HERE / "data/prior.csv")
    a.out.mkdir(parents=True, exist_ok=False)
    records = []
    triggers = []
    absent = {}
    for name in ["fixed-year25", "fixed-year26"]:
        d = outcomes(panel(a.bank, name))
        q = np.array(frozen["fixed"]["thresholds"]["5"])
        rows, mask = audit(a.bank, d, q)
        absent[name] = mask
        records += rows
        triggers += list(alerted(d, q, frozen["fixed"]["choice"]["nominal"], table))
    write(a.out / "archives.csv", records)
    write(a.out / "trigger.csv", triggers)
    save(a.out / "absent.json", absent)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("bank", type=Path)
    p.add_argument("out", type=Path)
    p.add_argument("--seal", type=Path, default=HERE / "results/seal.json")
    p.add_argument(
        "--prior",
        action="store_true",
        help="Build previous-cycle forecasts from the parent input kit",
    )
    main(p.parse_args())
