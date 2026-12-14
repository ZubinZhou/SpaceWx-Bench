"""All day, window and threshold-run deletions for the last two Kp updates."""

import argparse
import json
from pathlib import Path
import numpy as np
import pandas as pd
from evaluate import H, DAYS, check_files, digest, forecasts, observations, output, policy, require


def runs(valid):
    i = np.flatnonzero(np.diff(np.r_[0, valid, 0]))
    return list(zip(i[::2], i[1::2]))


def ranges(days, positive):
    for k in [1, 7, 27]:
        for start in range(len(days) - k + 1):
            yield f"{k}d", start, start + k
    key = days.year * 100 + (days.dayofyear - 1) // 28
    for j in sorted(set(key)):
        idx = np.flatnonzero(key == j)
        yield "block", idx[0], idx[-1] + 1
    for a, b in runs(positive):
        yield "run", a, b


def main(data, later, out):
    deleted, report, episodes, summary = [], [], [], []
    for folder, dates, name in [
        (data, DAYS, "2023-25"),
        (later, pd.date_range("2026-01-01", "2026-09-30", tz="UTC"), "2026"),
    ]:
        if folder == data:
            check_files(folder)
        else:
            for n, h in json.loads(Path(__file__).with_name("later.json").read_bytes()).items():
                require(digest(folder / n) == h, "Changed file")
        x, t, m, s, _ = forecasts(folder, dates)
        y = np.rint(3 * observations(folder, dates)).astype(int)
        yes = y >= 15
        positive = yes.any(axis=1)
        for mode, available, deadline in [
            ("header", t, s),
            ("archive_plus5min", np.maximum(t, m), s + H // 12),
        ]:
            direct, service, _ = policy(x, available, deadline)
            for kind, pred in [("paired", direct), ("complete", service)]:
                tag = dict(phase=name, mode=mode, support=kind)
                a, b = [np.rint(3 * pred[:, :, i]) for i in (3, 2)]
                valid = np.isfinite(a + b)
                require((valid == valid[:, :1]).all(), "Partial target day")
                keep = valid[:, 0]
                loss = np.where(valid, np.abs(a - y) - np.abs(b - y), 0).sum(axis=1).astype(int)
                false, miss = [], []
                for i, col in enumerate([a, b]):
                    alarm = col >= 15
                    false.append((valid & alarm & ~yes).sum(axis=1))
                    miss.append((valid & ~alarm & yes).sum(axis=1))
                    days = alarm.any(axis=1)
                    intervals = runs(positive & keep)
                    flags = []
                    for lo, hi in intervals:
                        flags.append(int(days[lo:hi].any()))
                        episodes.append(
                            dict(
                                **tag,
                                cycle=3 - i,
                                first=str(dates[lo].date()),
                                last=str(dates[hi - 1].date()),
                                days=hi - lo,
                                hit=flags[-1],
                            )
                        )
                    report.append(
                        dict(
                            **tag,
                            cycle=3 - i,
                            scored_bins=valid.sum(),
                            positive_bins=(valid & yes).sum(),
                            misses=miss[-1].sum(),
                            false_alarms=false[-1].sum(),
                            positive_days=(positive & keep).sum(),
                            quiet_days=(~positive & keep).sum(),
                            day_misses=(positive & keep & ~days).sum(),
                            day_false_alarms=(~positive & keep & days).sum(),
                            runs=len(flags),
                            detected_runs=sum(flags),
                        )
                    )
                delta_fp = false[0] - false[1]
                delta_fn = miss[0] - miss[1]
                counts = valid.sum(axis=1)
                cs = np.cumsum(
                    np.vstack(
                        [
                            np.zeros(4, dtype=int),
                            np.column_stack([counts, loss, delta_fp, delta_fn]),
                        ]
                    ),
                    axis=0,
                )
                for group, start, end in ranges(dates, positive):
                    n, z, fp, fn = cs[-1] - cs[end] + cs[start]
                    deleted.append(
                        dict(
                            **tag,
                            group=group,
                            first=str(dates[start].date()),
                            last=str(dates[end - 1].date()),
                            bins_dropped=cs[-1, 0] - n,
                            remaining=n,
                            mae_change=z / (3 * n),
                            net_thirds=z,
                            false_change=fp,
                            miss_change=fn,
                            reversed=int(z * cs[-1, 1] < 0),
                        )
                    )
    for key, g in pd.DataFrame(deleted).groupby(["phase", "mode", "support", "group"]):
        lo, hi = g.mae_change.idxmin(), g.mae_change.idxmax()
        summary.append(
            dict(zip(["phase", "mode", "support", "group"], key))
            | dict(
                cuts=len(g),
                reversals=g.reversed.sum(),
                ties=(g.net_thirds == 0).sum(),
                mae_low=g.loc[lo, "mae_change"],
                low_first=g.loc[lo, "first"],
                mae_high=g.loc[hi, "mae_change"],
                high_first=g.loc[hi, "first"],
                min_false=g.false_change.min(),
                max_false=g.false_change.max(),
                min_miss=g.miss_change.min(),
                max_miss=g.miss_change.max(),
            )
        )
    out.mkdir(exist_ok=False, parents=True)
    for file, rows in [
        ("runs", episodes),
        ("periods", report),
        ("deletions", deleted),
        ("influence", summary),
    ]:
        output(out / (file + ".csv"), rows)
    print("Checked", len(deleted), "overlapping date sensitivity sets")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for key in ["data", "later", "out"]:
        p.add_argument(key, type=Path)
    a = p.parse_args()
    main(a.data, a.later, a.out)
