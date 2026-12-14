"""Replay each possible additional minute, never accessing a later message at an earlier decision."""

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

from evaluate import DAYS, H, EDGES, blocks, policy, observations, output, require, digest
from wire_score import lookup, HERE

DESIGN = "d30d2124533aa3b5d37243e3cc368b3c64d90043a513f80c71edc0fa9636166f"


def uncertainty(block, keep, d):
    grp, mult = block
    z = np.zeros((mult.shape[1], 2))
    np.add.at(z, grp, np.column_stack([d.sum(axis=1) * keep, keep * 8]))
    point = z[:, 0].sum() / z[:, 1].sum() / 3
    active = int(np.count_nonzero(z[:, 0]))
    # Count blocks with nonzero aggregate loss contrast in exact integer thirds.
    # "active_blocks" in the forecast tables instead counts any prediction change.
    res = dict(delta=point, net_loss_blocks=active)
    if active >= 2:
        resampled = mult @ z
        ok = resampled[:, 1] > 0
        require(ok.mean() > 0.95, "Bootstrap denominator")
        res["low"], res["high"] = np.percentile(
            resampled[ok, 0] / (resampled[ok, 1] * 3), [2.5, 97.5]
        )
    return res


def measure(y, x, selected, mask):
    use = x[mask]
    obs = y[mask]
    switch = selected[mask]
    return dict(
        mae=np.abs(obs - use).mean() / 3,
        hits=int(((obs >= 15) & (use >= 15)).sum()),
        misses=int(((obs >= 15) & (use < 15)).sum()),
        false_alarms=int(((obs < 15) & (use >= 15)).sum()),
        fallback=int((switch == -1).sum()),
    )


def run(a):
    require(digest(HERE / "wait.md") == DESIGN, "Timing protocol")
    points = []
    edges = []
    effects = []
    for phase, data, dates, lock in [
        ("kp", a.data, DAYS, "panel.json"),
        ("kp-2026", a.later, pd.date_range("2026-01-01", "2026-09-30", tz="UTC"), "later.json"),
    ]:
        for n, v in json.loads((HERE / lock).read_bytes()).items():
            require(digest(data / n) == v, "Panel changed")
        controls, _, _, _, signals = lookup(data, dates)
        z, wire, clock = signals
        _, base, at = controls["wmo"]
        base = np.rint(base * 3).astype(int)
        y = np.rint(3 * observations(data, dates)).astype(int)
        block = blocks(dates)
        subsets = {"all": np.ones(len(y), dtype=bool)}
        if phase == "kp-2026":
            subsets["without_Jan_20"] = np.asarray(dates.dayofyear != 20)
        previous = at
        checks = {0: "wmo", 5: "wmo_5m", 60: "wmo_1h"}
        for wait in range(61):
            _, service, source = policy(z, wire, clock + wait * (H // 60))
            require(np.all(source >= previous), "Earlier source took precedence")
            previous = source
            if wait in checks:
                _, control, recorded = controls[checks[wait]]
                require(
                    np.array_equal(control, service) and np.array_equal(recorded, source),
                    "Wire mismatch",
                )
            curr = np.rint(service * 3).astype(int)
            errors = np.abs(y[:, :, None] - curr)
            diff = errors - np.abs(y[:, :, None] - base)
            for name, mask in subsets.items():
                info = dict(phase=phase, subset=name, minutes=wait, n=int(mask.sum() * 8))
                gaps = []
                for i in range(4):
                    sw = source[mask, :, i] != at[mask, :, i]
                    current = measure(y, curr[:, :, i], source[:, :, i], mask)
                    intervals = uncertainty(block, mask, diff[:, :, i])
                    gaps.append(intervals["delta"])
                    points.append(
                        dict(
                            **info,
                            cycle=i,
                            **current,
                            direct=int((source[mask, :, i] == i).sum()),
                            new_source=int(sw.sum()),
                            replace_default=int((sw & (at[mask, :, i] < 0)).sum()),
                            changed=int((curr[mask, :, i] != base[mask, :, i]).sum()),
                            **intervals,
                        )
                    )
                for new, old in EDGES:
                    pair = (source[mask, :, new] == new) & (source[mask, :, old] == old)
                    d = errors[:, :, new] - errors[:, :, old]
                    st = uncertainty(block, mask, d)
                    change = uncertainty(block, mask, diff[:, :, new] - diff[:, :, old])
                    require(
                        abs(change["delta"] - (gaps[new] - gaps[old])) < 1e-12, "Wait decomposition"
                    )
                    tag = dict(**info, new=new, old=old)
                    edges.append(
                        dict(
                            **tag,
                            paired=int(pair.sum()),
                            changed=int((curr[mask, :, new] != curr[mask, :, old]).sum()),
                            **st,
                        )
                    )
                    effects.append(dict(**tag, wait_new=gaps[new], wait_old=gaps[old], **change))
    a.out.mkdir(parents=True, exist_ok=False)
    for k, rows in [("cycles", points), ("complete", edges), ("effects", effects)]:
        output(a.out / (k + ".csv"), rows)
    print("Checked", len(edges), "paired complete-service contrasts")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for key in ["data", "later", "out"]:
        p.add_argument(key, type=Path)
    run(p.parse_args())
