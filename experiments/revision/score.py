"""Historical multi-lead verification. Use forecasts at their own issue, never re-date them."""

import argparse
from hashlib import sha256
import json
from pathlib import Path

import numpy as np
import pandas as pd

SEED = 6102026
REPS = 10000
TRANSFER = ("solo", "psp")
LEADS = (24, 48, 72)
PROTOCOL = "3d88edb881b64162b2f52ba61425090785dbe65c0c58c6cec9f8f25be5e77d7f"


def require(ok, msg):
    if not ok:
        raise ValueError(msg)


def sha(path):
    return sha256(path.read_bytes()).hexdigest()


def write(out, name, rows):
    pd.DataFrame(rows).to_csv(
        out / (name + ".csv"), mode="x", index=False, lineterminator="\n", float_format="%.12g"
    )


def read(run):
    seal = json.loads((run / "seal.json").read_bytes())
    obs = json.loads((run / "observations.json").read_bytes())
    require(
        seal["protocol"] == PROTOCOL
        and seal["predictions"] == obs["predictions"] == sha(run / "predictions.csv")
        and obs["evaluation"] == sha(run / "evaluation.csv"),
        "Run changed",
    )
    d = pd.read_csv(run / "evaluation.csv", float_precision="round_trip", dtype={"group": str})
    require(
        d.drop(columns="truth").equals(
            pd.read_csv(run / "predictions.csv", float_precision="round_trip", dtype={"group": str})
        ),
        "Predictions changed",
    )
    require(
        not d.duplicated(["task", "target_utc", "lead"]).any() and set(d.lead) == set(LEADS), "Keys"
    )
    require(
        (
            pd.to_datetime(d.target_utc, utc=True) - pd.to_datetime(d.issue_utc, utc=True)
            == pd.to_timedelta(d.lead, unit="h")
        ).all(),
        "Clock",
    )
    require(
        (d.groupby(["task", "target_utc"]).truth.nunique(dropna=False) == 1).all(),
        "Inconsistent truth",
    )
    return d


def policies(d, col="strict"):
    """Can operate on a schedule with no truth. Only inspect issued values for this target."""
    name = d.task.unique().item()
    k = ["target_utc"] + (["group"] if name in TRANSFER else [])
    q = d[d.lead == 24].copy()
    for j in (48, 72):
        b = d.loc[d.lead == j, k + ["issue_utc", col]].rename(
            columns={"issue_utc": f"t{j}", col: f"p{j}"}
        )
        q = q.merge(b, on=k, how="left", validate="one_to_one")
        require((q[f"t{j}"].isna() | (q[f"t{j}"] < q.issue_utc)).all(), "Forecast from future")
    q["aligned"] = q.t72.notna() & (True if name == "Wind" else q.t48.notna())
    if name == "Wind":
        require(q.t48.isna().all(), "Wind phase")
    q["used"] = np.select([q[col].notna(), q.p48.notna(), q.p72.notna()], [24, 48, 72], default=0)
    q["earlier"] = q.p48.fillna(q.p72)
    q["direct"] = q[col].fillna(q.base)
    q["carry"] = q[col].fillna(q.earlier).fillna(q.base)
    q["now"] = q[col].fillna(q.current)
    q["carry_now"] = q[col].fillna(q.earlier).fillna(q.current)
    q["mean"] = q[col].fillna(q.constant)
    q["carry_mean"] = q[col].fillna(q.earlier).fillna(q.constant)
    q["relaxed"] = q.flex.fillna(q.base)
    q["flex_first"] = q.flex.fillna(q.earlier).fillna(q.base)
    q["old_first"] = q[col].fillna(q.earlier).fillna(q.flex).fillna(q.base)
    require(
        q[["carry", "direct", "now", "carry_now", "relaxed"]].notna().all().all(), "Open service"
    )
    return q


def pair(d, a, b, mask=None, scale=1):
    use = d.truth.notna() & d[a].notna() & d[b].notna()
    if mask is not None:
        use &= mask
    transfer = d.task.iloc[0] in TRANSFER
    time = pd.to_datetime(d.issue_utc, utc=True)
    block = d.group if transfer else time.dt.year * 100 + (time.dt.dayofyear - 1) // 28
    # For subgroups, sample from the entire original schedule including empty blocks.
    ab = np.abs(d[[a, b]].to_numpy() - d.truth.to_numpy()[:, None])
    array = np.column_stack([ab**2, ab, np.ones(len(d))])
    array[~use] = 0
    agg = pd.DataFrame(array).groupby(block.to_numpy(), sort=True).sum()
    x = agg.to_numpy()
    if transfer:
        x = x / np.maximum(1, x[:, 4:])
    n = int(use.sum())
    info = dict(
        n=n,
        changed=int((use & (d[a] != d[b])).sum()),
        blocks=int((x[:, 4] > 0).sum()),
        active_blocks=int(block[use & (d[a] != d[b])].nunique()),
    )
    if not n:
        return info

    def metrics(matrix):
        m = matrix[:, :4] / matrix[:, 4:]
        return np.column_stack([np.sqrt(m[:, 0]), np.sqrt(m[:, 1]), m[:, 2:]])

    total = x.sum(axis=0, keepdims=True)
    point = metrics(total)[0]
    info.update(
        rmse_a=point[0],
        rmse_b=point[1],
        delta=point[0] - point[1],
        mae_a=point[2],
        mae_b=point[3],
        mae_delta=point[2] - point[3],
    )
    if info["blocks"] < 2:
        return info
    deleted = total - x
    deleted = metrics(deleted[deleted[:, 4] > 0])
    info.update(
        delete_min=min(deleted[:, 0] - deleted[:, 1]), delete_max=max(deleted[:, 0] - deleted[:, 1])
    )
    if info["active_blocks"] < 2:
        return info
    rng = np.random.default_rng(SEED)
    w = np.zeros((REPS, len(x)))
    strata = np.zeros(len(x), dtype=int) if transfer else agg.index.to_numpy() // 100
    for y in np.unique(strata):
        m = strata == y
        count = int(m.sum())
        w[:, m] = rng.multinomial(count, np.full(count, 1.0 / count), size=REPS)
    draws = w @ x
    draws = draws[draws[:, 4] > 0]
    if len(draws) < 0.95 * REPS:
        return info
    v = metrics(draws)
    lo, hi = np.quantile(v[:, 0] - v[:, 1], [0.025, 0.975])
    l2, h2 = np.quantile(v[:, 2] - v[:, 3], [0.025, 0.975])
    info.update(low=lo, high=hi, mae_low=l2, mae_high=h2)
    if scale > 1:
        info["adjusted_low"], info["adjusted_high"] = np.quantile(
            v[:, 0] - v[:, 1], [0.025 / scale, 1 - 0.025 / scale]
        )
    return info


def bounds(d, a, b, equal_leads=False):
    """Sharp under a box, preserving one value per physical (mission, hour)."""
    require(d.task.unique().item() in TRANSFER, "No speed bounds for other quantities")
    require(d[[a, b]].notna().all().all(), "Incomplete service")
    parts = ["lead", "group"] if equal_leads else ["group"]
    w = 1 / d.groupby(parts).issue_utc.transform("size")
    if equal_leads:
        w /= d.groupby("lead").group.transform("nunique") * d.lead.nunique()
    else:
        w /= d.group.nunique()
    require(abs(w.sum() - 1) < 1.0e-10, "Invalid weights")
    y = d.truth
    known = ((d[a] - y) ** 2 - (d[b] - y) ** 2) * w
    const = known.sum() + ((d[a] ** 2 - d[b] ** 2) * w)[y.isna()].sum()
    beta = (2 * (d[b] - d[a]) * w)[y.isna()]
    groups = beta.groupby(d.loc[beta.index, "target_utc"]).sum()

    def extrema(z):
        return float(const + np.minimum(125 * z, 1000 * z).sum()), float(
            const + np.maximum(125 * z, 1000 * z).sum()
        )

    lo, hi = extrema(groups)
    wrong_lo, wrong_hi = extrema(beta)
    require(wrong_lo <= lo + 1.0e-8 and hi <= wrong_hi + 1.0e-8, "Inconsistent shared bounds")
    return dict(
        unknown_rows=len(beta),
        unknown_hours=len(groups),
        nonzero_rows=int((beta != 0).sum()),
        active_hours=int((groups != 0).sum()),
        lower=lo,
        upper=hi,
        separate_lower=wrong_lo,
        separate_upper=wrong_hi,
    )


def study(d, out):
    out.mkdir(exist_ok=False, parents=True)
    leads, comparisons, counts, ranges, detail = [], [], [], [], []
    for name, panel in d.groupby("task", sort=False):
        good = panel.loc[panel.truth.notna()].groupby("issue_utc").size()
        common = panel.issue_utc.isin(good[good == 3].index)
        panel = panel.copy()
        panel["direct"] = panel.strict.fillna(panel.base)
        panel["relaxed"] = panel.flex.fillna(panel.base)
        for k, q in panel.groupby("lead"):
            for subset, mask in [("all", q.lead == k), ("same_issue", common.loc[q.index])]:
                for method in [
                    "strict",
                    "flex",
                    "direct",
                    "relaxed",
                    "base",
                    "current",
                    "last",
                    "constant",
                ]:
                    selected = mask & q[method].notna()
                    result = pair(q, method, "base", mask)
                    leads.append(
                        dict(
                            task=name,
                            lead=k,
                            subset=subset,
                            method=method,
                            scheduled=int(mask.sum()),
                            observed=int((mask & q.truth.notna()).sum()),
                            issued=int(selected.sum()),
                            **result,
                        )
                    )
        if name in TRANSFER:
            ranges.append(
                dict(
                    task=name,
                    scope="equal_leads",
                    a="relaxed",
                    b="direct",
                    **bounds(panel, "relaxed", "direct", True),
                )
            )
        q = policies(panel)
        detail.append(q)
        for scope, cond in [("aligned", q.aligned), ("all", q.used >= 0)]:
            r = q.loc[cond].reset_index(drop=True)
            swap = r.used.isin([48, 72])
            counts.append(
                dict(
                    task=name,
                    scope=scope,
                    n=len(r),
                    observed=int(r.truth.notna().sum()),
                    absent=int(r.strict.isna().sum()),
                    from48=int((r.used == 48).sum()),
                    from72=int((r.used == 72).sum()),
                    verified48=int(((r.used == 48) & r.truth.notna()).sum()),
                    verified72=int(((r.used == 72) & r.truth.notna()).sum()),
                    unresolved=int((r.used == 0).sum()),
                    cross_year=int(
                        (
                            (r.used == 48) & (r.t48.str[:4] != r.issue_utc.str[:4])
                            | (r.used == 72) & (r.t72.str[:4] != r.issue_utc.str[:4])
                        ).sum()
                    ),
                )
            )
            for a, b in [
                ("carry", "direct"),
                ("carry", "relaxed"),
                ("carry", "now"),
                ("carry", "mean"),
                ("carry_now", "now"),
                ("carry_mean", "mean"),
                ("old_first", "flex_first"),
                ("flex_first", "relaxed"),
                ("relaxed", "direct"),
                ("carry", "constant"),
                ("carry", "current"),
                ("carry", "last"),
            ]:
                prefix = dict(task=name, scope=scope, a=a, b=b)
                main = a == "carry" and b == "direct"
                if name in TRANSFER:
                    ranges.append(dict(**prefix, **bounds(r, a, b)))
                cuts = [("total", None)]
                if scope == "aligned" and (
                    main
                    or (a, b)
                    in [("carry", "relaxed"), ("carry_now", "now"), ("carry_mean", "mean")]
                ):
                    cuts += [
                        ("replaced", swap),
                        ("from48", r.used == 48),
                        ("from72", r.used == 72),
                        ("missed", r.strict.isna()),
                    ]
                    if name not in TRANSFER:
                        cuts += [(y, r.group == y) for y in sorted(r.group.unique())]
                    if name == "Dst":
                        cuts += [("Dst<=-100", r.truth <= -100), ("no_May_storm", ~r.episode)]
                for sub, mask in cuts:
                    res = pair(
                        r,
                        a,
                        b,
                        mask,
                        scale=4 if main and sub == "total" and scope == "aligned" else 1,
                    )
                    comparisons.append(dict(**prefix, subset=sub, **res))
        print("Scored", name, flush=True)
    write(out, "horizons", leads)
    write(out, "coverage", counts)
    write(out, "services", comparisons)
    write(out, "bounds", ranges)
    # Private predictions and labels for audit. Never publish the cache.
    write(out, "target_ledger", pd.concat(detail, ignore_index=True))


def add_episode(d, calendar):
    old = pd.read_csv(calendar / "dst-grid/inputs/grid.csv")
    x = old[old.episode_id == "2024-05-10T19:00:00Z"]
    require(len(x) == 26, "Storm definition changed")
    d["episode"] = (d.task == "Dst") & d.target_utc.isin(x.target_utc)
    return d


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for x in ["run", "calendar", "out"]:
        p.add_argument("--" + x, type=Path, required=True)
    a = p.parse_args()
    study(add_episode(read(a.run), a.calendar), a.out)
