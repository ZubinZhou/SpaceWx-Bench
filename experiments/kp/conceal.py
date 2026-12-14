"""Hide every retained run of 1, 2, 4 or 8 bulletin files. Keep natural omissions fixed."""

import argparse
import json
from pathlib import Path
import numpy as np
import pandas as pd
from evaluate import forecasts, observations, DAYS, check_files, require, digest, output
from availability import chain, states, edges, EDGES, NEVER


def local_range(arr, lo, hi):
    # No budget on returning a synthetic hole. Bound both directions in one pass.
    state, _ = states(arr[0], True)
    cost = np.zeros((len(state), 2), dtype=int)
    for i in range(len(lo)):
        nex, _ = states(arr[i + 1], True)
        delta = edges(state, nex, lo[i], hi[i])[:, :, EDGES.index((3, 2)), :]
        cost = (cost[:, None, :] + delta).min(axis=0)
        state = nex
    return tuple(cost.min(axis=0) * [1, -1])


def factual(status, lo, eligible, maxloss):
    # A hidden cell can enter only at or before the decision and after the current latest source.
    selected = []
    under = []
    over = []
    possible = np.zeros((len(lo), 4), dtype=bool)
    slots = np.arange(4)
    for i in (2, 3):
        ready = eligible & (status + slots <= i)
        choice = np.where(ready, slots, -1).max(axis=1)
        possible = ~eligible & (slots <= i) & (slots > choice[:, None])
        error = lo[np.arange(len(lo)), choice]
        selected.append(error)
        under.append(np.where(possible.any(1), 0, error))
        over.append(np.where(possible.any(1), maxloss, error))
    return selected[1] - selected[0], under[1] - over[0], over[1] - under[0]


def scan(folder, later):
    days = DAYS
    if later:
        days = pd.date_range("2026-01-01", "2026-09-30", tz="UTC")
        for f, value in json.loads(Path(__file__).with_name("later.json").read_bytes()).items():
            require(digest(folder / f) == value, "Panel lock")
    else:
        check_files(folder)
    panel = forecasts(folder, days)
    y = observations(folder, days)
    arr, low, high = chain(panel[0], panel[1], panel[3], y)
    arr = np.where(arr < 0, NEVER, arr)
    slots = 2 * np.arange(len(y))[:, None] + np.arange(4)
    status = arr.ravel()[slots]
    cap = np.maximum(np.rint(3 * y), 27 - np.rint(3 * y)).sum(axis=1).astype(int)
    known = arr.ravel() < NEVER
    complete = factual(status, low, np.ones_like(status, dtype=bool), cap)[0]
    total = complete.sum()
    require(total != 0, "Original ordering tied")
    for length in (1, 2, 4, 8):
        possible = np.flatnonzero(
            np.convolve(known.astype(int), np.ones(length, dtype=int), mode="valid") == length
        )
        for offset in possible:
            a = offset // 2
            b = (offset + length - 1) // 2
            region = slice(max(0, a - 1), min(len(y), b + 1))
            changes = (slots[region] >= offset) & (slots[region] < offset + length)
            original = total - complete[region].sum()
            p, loose_left, u = factual(status[region], low[region], ~changes, cap[region])
            point = original + p.sum()
            loose_min, loose_max = original + loose_left.sum(), original + u.sum()
            loss, maximal = low[region].copy(), high[region].copy()
            loss[:, :4][changes] = 0
            maximal[:, :4] = np.where(changes, cap[region, None], maximal[:, :4])
            mask = np.arange(2 * len(arr)).reshape(-1, 2)
            part = slice(region.start, region.stop + 1)
            hide = (mask[part] >= offset) & (mask[part] < offset + length)
            remain = np.where(hide, -1, arr[part])
            left, right = local_range(remain, loss, maximal)
            left += original
            right += original
            require(
                loose_min <= left <= min(point, total) <= max(point, total) <= right <= loose_max,
                "Interval containment",
            )
            yield dict(
                phase="2026" if later else "2023-25",
                length=length,
                offset=offset,
                denominator=3 * y.size,
                before=total,
                hidden=point,
                lower=left,
                upper=right,
                cell_lower=loose_min,
                cell_upper=loose_max,
                reversed=int(point * total < 0),
                tied=int(point == 0),
                joint=int(left > 0 or right < 0),
                cell=int(loose_min > 0 or loose_max < 0),
                tighter=int(left > loose_min or right < loose_max),
            )


def main(data, later, out):
    rows = list(scan(data, False)) + list(scan(later, True))
    stats = []
    for (phase, length), g in pd.DataFrame(rows).groupby(["phase", "length"]):
        denom = g.denominator.iloc[0]
        stats.append(
            dict(
                phase=phase,
                length=length,
                windows=len(g),
                changed=int((g.before != g.hidden).sum()),
                tied=g.tied.sum(),
                reversed=g.reversed.sum(),
                joint_certified=g.joint.sum(),
                cell_certified=g.cell.sum(),
                narrowed=g.tighter.sum(),
                mean_width=(g.upper - g.lower).mean() / denom,
                mean_cell_width=(g.cell_upper - g.cell_lower).mean() / denom,
            )
        )
    out.mkdir(exist_ok=False, parents=True)
    output(out / "concealment.csv", stats)
    output(out / "windows.csv", rows)
    print("Verified", len(rows), "overlapping windows against retained bulletin numbers")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for key in ("data", "later", "out"):
        p.add_argument(key, type=Path)
    a = p.parse_args()
    main(a.data, a.later, a.out)
