"""Compare fixed D4 forecasts under two products and bound their joint sensitivity."""

from pathlib import Path
import argparse
import json
import numpy as np
import pandas as pd
from availability import states, chain
from evaluate import (
    DAYS,
    EDGES,
    H,
    blocks,
    digest,
    forecasts,
    observations,
    output,
    policy,
    require,
)
from wire_score import lookup, HERE
from dgd import SEAL

DGD_LOCK = "d626b4b3fd2d26b921bd800b6c48fa0d91a894d511534f23ad1ab6d11296d777"
MODELS = ("gfz", "dgd", "daily", "bin")
BIG = 100000000


def files():
    lock = HERE / "dgd_sources.json"
    require(digest(lock) == DGD_LOCK, "DGD files")
    cfg = json.loads(lock.read_bytes())
    require(digest(HERE / "network.md") == cfg["protocol"] == SEAL, "Design")
    for n, h in cfg["forecasts"].items():
        require(digest(HERE / n) == h, "New forecast copy")
    for folder, ref in [("data", "panel.json"), ("data-2026", "later.json")]:
        for n, h in json.loads((HERE / ref).read_bytes()).items():
            require(digest(HERE / folder / n) == h, "D4 panel")
    require(digest(HERE / "estimated.csv") == cfg["estimated_sha256"], "DGD projection")


def delta_info(diff, ok, block):
    n = int(ok.sum())
    if not n:
        return {}
    code, mult = block
    nblock = mult.shape[1]
    q = np.where(ok, diff, 0)
    bn = np.bincount(code, weights=ok.sum(1), minlength=nblock)
    totals = np.bincount(code, weights=q.sum(1), minlength=nblock)
    effect = totals.sum() / (3 * n)
    k = int(np.count_nonzero(totals))
    out = dict(delta=effect, net_loss_blocks=k, nonzero=int(np.count_nonzero(q)))
    den = n - bn
    if np.all(den > 0):
        omit = (totals.sum() - totals) / (3 * den)
        out.update(delete_min=omit.min(), delete_max=omit.max())
    if k >= 2:
        res = mult @ np.column_stack((totals, bn))
        use = res[:, 1] > 0
        if use.mean() >= 0.95:
            out["low"], out["high"] = np.quantile(res[use, 0] / (3 * res[use, 1]), [0.025, 0.975])
    return out


def results(p, q, truth, block):
    """p (new) minus q (old) on identical bins for both products, in thirds."""
    ok = np.isfinite(p) & np.isfinite(q)
    n = int(ok.sum())
    change = ok & (p != q)
    a, b = [np.rint(np.where(ok, v, 0) * 3).astype(int) for v in (p, q)]
    info = dict(n=n, changed=int(change.sum()))
    dif = []
    for source, y in zip(("gfz", "dgd"), truth):
        d = np.abs(a - y) - np.abs(b - y)
        dif.append(d)
        values = delta_info(d, ok, block)
        values.update(
            positive=int((ok & (y >= 15)).sum()),
            improved=int((ok & (d < 0)).sum()),
            worsened=int((ok & (d > 0)).sum()),
        )
        for label, x in (("new", a), ("old", b)):
            values.update(
                {
                    label + "_mae": np.abs((x - y)[ok]).mean() / 3 if n else None,
                    label + "_hits": int((ok & (x >= 15) & (y >= 15)).sum()),
                    label + "_false_alarms": int((ok & (x >= 15) & (y < 15)).sum()),
                    label + "_misses": int((ok & (x < 15) & (y >= 15)).sum()),
                }
            )
        info.update({source + "_" + k: v for k, v in values.items()})
    diff = dif[1] - dif[0]
    info.update({"shift_" + k: v for k, v in delta_info(diff, ok, block).items()})
    if n:
        require(
            abs(info["shift_delta"] - info["dgd_delta"] + info["gfz_delta"]) < 1.0e-12,
            "Matched contrasts",
        )
        info["discordant_outcome"] = int((ok & (truth[0] != truth[1])).sum())
        info["discordant_event"] = int((ok & ((truth[0] >= 15) != (truth[1] >= 15))).sum())
    return info


def costs(values, y):
    """Exact extrema of loss(new) - loss(old), indexed by the two selected sources.

    Source 4 is Kp 2. Observed copies have fixed forecasts. Values within a
    restored file can vary from third 0 to 27, conditional on its one time.
    The same bin label and the same selected source cancel when both match.
    """
    obs = y[:, :, None]
    all_x = np.column_stack((values, np.full(values.shape[0], 6)))
    err = np.abs(obs - all_x[None, :, :])
    lo = np.where(np.isfinite(err), err, 0)
    hi = np.where(np.isfinite(err), err, np.maximum(obs, 27 - obs))
    diff = lo[:, :, :, None] - hi[:, :, None, :]
    diff[:, :, np.arange(5), np.arange(5)] = 0
    # The other extremum is the negative minimum with the two services swapped.
    s = diff.sum(axis=1)
    low = np.stack((s[0], s[1], s.min(axis=0), diff.min(axis=0).sum(axis=0))).astype(np.int32)
    return np.stack((low, low.transpose(0, 2, 1)), axis=-1)


def transition(left, right, table):
    options = np.column_stack((np.repeat(left, len(right), axis=0), np.tile(right, (len(left), 1))))
    j = np.arange(4)
    src = np.where(options[:, None, :] + j <= j[:, None], j, -1).max(axis=2)
    a = src[:, [p for p, q in EDGES]]
    b = src[:, [q for p, q in EDGES]]
    raw = table[:, a, b, :].transpose(1, 2, 0, 3)
    return raw.reshape(len(left), len(right), -1)


def envelopes(arrival, matrix, truth):
    """Min-plus dynamic program. Budget counts distinct restored copies across dates."""
    n = len(matrix)
    require(
        len(arrival) == n + 1 and truth.shape == (2, n, matrix.shape[1]), "File and target chain"
    )
    left, weight = states(arrival[0], True)
    size = len(EDGES) * len(MODELS) * 2
    history = np.full((len(left), int(weight.max()) + 1, size), BIG, dtype=np.int32)
    history[np.arange(len(left)), weight] = 0
    for t in range(n):
        right, w = states(arrival[t + 1], True)
        edge = transition(left, right, costs(matrix[t], truth[:, t]))
        width = history.shape[1]
        new = np.full((len(right), width + int(w.max()), size), BIG, dtype=np.int32)
        for k, c in enumerate(w):
            new[k, c : c + width] = np.min(history + edge[:, k, None, :], axis=0)
        left, history = right, new
    out = np.minimum.accumulate(history.min(axis=0), axis=0).reshape(-1, len(EDGES), len(MODELS), 2)
    out[:, :, :, 1] *= -1
    require(len(out) == 1 + int((arrival < 0).sum()), "Budget range")
    require(
        np.all(out[..., 0] <= out[..., 1]) and np.all(np.abs(out) < BIG // 2), "Feasible intervals"
    )
    return out


def mix(baseline, shift):
    """Fewest changed units that strictly overturn a nonzero point estimate."""
    if baseline == 0:
        return None
    trial = abs(int(baseline)) + np.cumsum(np.sort(np.sign(baseline) * shift))
    idx = np.flatnonzero(trial < 0)
    return int(idx[0]) + 1 if len(idx) else None


def reverse(lo, hi, p):
    if p == 0:
        return None
    rev = np.flatnonzero(hi > 0 if p < 0 else lo < 0)
    return int(rev[0]) if len(rev) else None


def ranges(phase, truth, arrival, matrix, service, availability):
    n = truth[0].size
    result = envelopes(arrival, matrix, truth)
    fixed = availability[(availability.model == "delayed") & (availability.radius == 9)]
    pred = np.rint(3 * service).astype(int)
    rows = []
    for e, (j, i) in enumerate(EDGES):
        losses = np.abs(pred[:, :, j] - truth) - np.abs(pred[:, :, i] - truth)
        original = int(losses[0].sum())
        shift = losses[1] - losses[0]
        fixed_pair = fixed[(fixed.new == j) & (fixed.old == i)].sort_values("budget")
        z = result[:, e]
        require(
            np.array_equal(
                np.rint(fixed_pair[["lower", "upper"]].to_numpy() * 3 * n).astype(int), z[:, 0]
            ),
            "Baseline GFZ recursion",
        )
        require(
            np.all(z[0, 0] == original) and np.all(z[0, 1] == losses[1].sum()), "Product endpoints"
        )
        env = np.column_stack([z[:, :2, 0].min(axis=1), z[:, :2, 1].max(axis=1)])
        for k, groups in [(2, shift.sum(axis=1)), (3, shift.ravel())]:
            endpoints = [
                original + np.minimum(groups, 0).sum(),
                original + np.maximum(groups, 0).sum(),
            ]
            require(np.array_equal(z[0, k], endpoints), "Zero-budget mixed labels")
            outer = z[:, k]
            require(
                (outer[:, 0] <= env[:, 0]).all() and (outer[:, 1] >= env[:, 1]).all(),
                "Nested label uncertainty",
            )
            env = outer
        common = dict(
            phase=phase,
            new=j,
            old=i,
            n=n,
            baseline=original / (3 * n),
            missing_files=len(z) - 1,
            days_to_reverse=mix(original, shift.sum(axis=1)),
            bins_to_reverse=mix(original, shift.ravel()),
        )
        for b in range(len(z)):
            row = dict(**common, budget=b)
            for idx, m in enumerate(MODELS):
                row[m + "_lower"] = z[b, idx, 0] / (3 * n)
                row[m + "_upper"] = z[b, idx, 1] / (3 * n)
                row[m + "_files_to_reverse"] = reverse(z[:, idx, 0], z[:, idx, 1], original)
            rows.append(row)
    return rows


def run(a):
    files()
    data = pd.read_csv(HERE / "estimated.csv")
    index = pd.date_range("2023-01-01", "2026-10-01", inclusive="left", freq="3h", tz="UTC")
    require(
        np.array_equal(index.strftime("%Y-%m-%dT%H:%M:%SZ"), data.target_utc)
        and data.estimated_thirds.between(0, 27).all(),
        "DGD coverage",
    )
    labels = data.set_index("target_utc", verify_integrity=True).estimated_thirds
    scores, geometry, agreement, joint = [], [], [], []
    for phase, folder, days in [
        ("kp", "data", DAYS),
        ("kp-2026", "data-2026", pd.date_range("2026-01-01", "2026-09-30", tz="UTC")),
    ]:
        path = HERE / folder
        x, post, modified, clock, _ = forecasts(path, days)
        _, _, _, _, (z, stamp, unused) = lookup(path, days)
        require(np.array_equal(unused, clock), "Clock mismatch")
        modes = {
            "header": policy(x, post, clock),
            "modified_5": policy(x, np.maximum(post, modified), clock + H // 12),
            **{f"wmo_{g}": policy(z, stamp, clock + g * H // 60) for g in [0, 1, 5, 60]},
        }
        y = observations(path, days)
        keys = pd.read_csv(path / "observations.csv").target_utc
        gfz = np.rint(3 * y).astype(int)
        dgd = labels.loc[keys].to_numpy().reshape(y.shape)
        truth = np.stack((gfz, dgd))
        for year in ["all", *np.unique(days.year)]:
            take = np.ones(len(days), dtype=bool) if year == "all" else days.year == year
            g, h = gfz[take], dgd[take]
            agreement.append(
                dict(
                    phase=phase,
                    year=year,
                    n=g.size,
                    days=len(g),
                    equal=int((g == h).sum()),
                    higher=int((h > g).sum()),
                    lower=int((h < g).sum()),
                    mae=np.abs(g - h).mean() / 3,
                    bias=(h - g).mean() / 3,
                    gfz_positive=int((g >= 15).sum()),
                    dgd_positive=int((h >= 15).sum()),
                    only_gfz=int(((g >= 15) & (h < 15)).sum()),
                    only_dgd=int(((g < 15) & (h >= 15)).sum()),
                    days_differ=int((g != h).any(axis=1).sum()),
                )
            )
        counts = np.bincount((gfz * 28 + dgd).ravel(), minlength=28 * 28)
        for k, n in enumerate(counts):
            joint.append(dict(phase=phase, gfz_thirds=k // 28, dgd_thirds=k % 28, n=n))
        b = blocks(days)
        for key, (direct, service, _) in modes.items():
            for name, p in [("paired", direct), ("complete", service)]:
                for new, old in EDGES:
                    scores.append(
                        dict(
                            phase=phase,
                            clock=key,
                            cohort=name,
                            new=new,
                            old=old,
                            **results(p[:, :, new], p[:, :, old], truth, b),
                        )
                    )
        arrival, _, _ = chain(x, post, clock, y)
        avail = pd.read_csv(a.outputs / phase / "availability.csv")
        geometry.extend(ranges(phase, truth, arrival, np.rint(3 * x), modes["header"][1], avail))
    a.out.mkdir(exist_ok=False, parents=True)
    for name, r in (
        ("estimates", scores),
        ("envelopes", geometry),
        ("agreement", agreement),
        ("joint", joint),
    ):
        output(a.out / (name + ".csv"), r)
    print(len(scores), "contrasts", len(geometry), "joint envelopes", len(labels), "paired labels")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("outputs", type=Path, help="Existing D4 output folder containing both periods")
    p.add_argument("out", type=Path)
    run(p.parse_args())
