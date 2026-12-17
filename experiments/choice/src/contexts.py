"""Match strong-event windows to quiet windows of identical clock length and exposure."""

import argparse
from collections import defaultdict
from pathlib import Path

from common import dt, load, need, np, write
from compile_scores import compiled
from metrics import alert_fields, components, outcomes, panel, scores


def windows(d, frozen):
    fam = d.name.split("-")[0]
    fixed = frozen[fam]["choice"]["nominal"]
    q = np.asarray(frozen[fam]["thresholds"]["5"])
    c = compiled(d, q)
    c2 = compiled(d, q, combined=True)
    leaders = int(c.base[0].argmin())
    for length in [1, 2, 6, 12]:
        groups = defaultdict(list)
        for i in range(d.n - length + 1):
            if d.cuts[i + 1 : i + length].sum():
                continue
            top = d.ids[:, 0]
            affected = (top >= i) & (top < i + length)
            bins = affected[: d.t] | affected[d.t :]
            if not bins.any():
                continue
            peak = int(d.kp[: d.t][bins].max())
            group = (
                d.slots[i][:7],
                d.slots[i][11:13],
                int(affected[: d.t].sum()),
                int(affected[d.t :].sum()),
                int(bins.sum()),
            )
            z = c.base.copy()
            s = c2.base.copy()
            mask = 0
            for j in range(i, i + length):
                z += c.inc[j, mask]
                w = ((1 << (j - i)) - 1) & (c2.inc.shape[1] - 1)
                s += c2.inc[j, w]
                mask = ((mask << 1) + 1) & (c.inc.shape[1] - 1)
            need(
                np.array_equal(z, components(d, range(i, i + length), q)) if i % 137 == 0 else True,
                "window replay",
            )
            if i % 101 == 0:
                a = alert_fields(d, scores(d, range(i, i + length))[-1], q, combined=True)
                need(np.array_equal(s[1], a.miss[0]), "merged window replay")
            groups[group].append((i, peak, z, s[1] - c2.base[1]))
        for group, entries in groups.items():
            quiet = [x for x in entries if x[1] < 15]
            for i, kp, a, merged in entries:
                if kp < 21:
                    continue
                # Match jointly by lead counts and distinct exposed targets. No search over scores.
                paired = [v for v in quiet if abs(v[0] - i) >= length]
                common = dict(
                    panel=d.name,
                    length=length,
                    file=i,
                    begin=d.slots[i],
                    peak=kp,
                    n24=group[2],
                    n48=group[3],
                    targets=group[4],
                    matched=int(bool(paired)),
                )
                if not paired:
                    yield dict(
                        **common,
                        control="",
                        control_begin="",
                        model=fixed,
                        active_delta="",
                        quiet_delta="",
                        active_miss="",
                        quiet_miss="",
                        active_merged_miss="",
                        quiet_merged_miss="",
                        active_starts="",
                        quiet_starts="",
                        active_hours="",
                        quiet_hours="",
                        active_switch="",
                        quiet_switch="",
                    )
                    continue
                t = dt(d.slots[i])
                j, k, b, calm = min(paired, key=lambda w: (abs(dt(d.slots[w[0]]) - t), w[0]))
                m = d.models.index(fixed)
                u = a - c.base
                v = b - c.base
                yield dict(
                    **common,
                    control=j,
                    control_begin=d.slots[j],
                    model=fixed,
                    active_delta=u[0, m] / d.den,
                    quiet_delta=v[0, m] / d.den,
                    active_miss=u[1, m],
                    quiet_miss=v[1, m],
                    active_merged_miss=merged[m],
                    quiet_merged_miss=calm[m],
                    active_starts=u[2, m],
                    quiet_starts=v[2, m],
                    active_hours=3 * u[3, m],
                    quiet_hours=3 * v[3, m],
                    active_switch=int(a[0].argmin() != leaders),
                    quiet_switch=int(b[0].argmin() != leaders),
                )


def main(args):
    frozen = load(args.seal)
    records = []
    for name in ["fixed-year25", "fixed-year26", "rolling-later"]:
        d = outcomes(panel(args.bank, name))
        records.extend(windows(d, frozen))
    write(args.out, records)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("bank", type=Path)
    p.add_argument("seal", type=Path)
    p.add_argument("out", type=Path)
    main(p.parse_args())
