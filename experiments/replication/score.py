"""Score the fixed combination and the interaction with updating the base models."""

from argparse import ArgumentParser
from collections import defaultdict
from functools import lru_cache
from pathlib import Path
from math import fsum

import numpy as np
import pandas as pd
from threadpoolctl import threadpool_limits

from reuse import K, ERAS, KP, digest, stamp, START, END, fixed, require, unpack
from evaluate import BINS, metrics, read
from score_exceedance import METHODS, PAIRS
from weighted import apply_counts

GFZ = "b013ac067e6c6f30f8597d05fcf3bc60eebf04676e1aca54a4b4eb42043c34cf"


@lru_cache(None)
def bootstrap(q):
    return np.random.default_rng(140727).multinomial(q, np.full(q, 1 / q), 10000)


def effects(issues, mask, series):
    # Paired differences of per-decision losses. Keep zero-support blocks in the design.
    group = (issues.dayofyear.to_numpy() - 1) // 28
    count = int(group[-1]) + 1
    n = mask.sum()
    blocks = np.zeros((count, len(series) + 1))
    for j in range(count):
        use = (group == j) & mask
        blocks[j, 0] = use.sum()
        for i, (_, delta, _) in enumerate(series):
            blocks[j, i + 1] = fsum(delta[use])
    replicated = apply_counts(bootstrap(count), blocks)
    reduced = blocks.sum(axis=0) - blocks
    ok = replicated[:, 0] > 0
    for i, (key, delta, changed) in enumerate(series):
        col = i + 1
        active = np.count_nonzero(blocks[:, col])
        row = dict(
            **key,
            n=int(n),
            changed=int((changed & mask).sum()),
            blocks=count,
            active_blocks=int(active),
            draws=int(ok.sum()),
        )
        if n:
            row["delta"] = fsum(delta[mask]) / int(n)
        if active >= 2 and ok.mean() >= 0.95:
            row["low"], row["high"] = np.quantile(
                replicated[ok, col] / replicated[ok, 0], [0.025, 0.975]
            )
        if active >= 2 and (reduced[:, 0] > 0).all():
            estimates = reduced[:, col] / reduced[:, 0]
            row["delete_min"] = estimates.min()
            row["delete_max"] = estimates.max()
        yield row


def measure(outputs, key, y, q):
    outputs["scores"].append(dict(**key, **metrics(y, q, True)))
    for lo, hi in zip(BINS[:-1], BINS[1:]):
        sel = (q >= lo) & (q < hi)
        outputs["reliability"].append(
            dict(
                **key,
                lo=lo,
                hi=min(hi, 1.0),
                n=sel.sum(),
                mean=q[sel].mean() if sel.any() else None,
                rate=y[sel].mean() if sel.any() else None,
            )
        )
    for ratio in (1, 5, 10, 20):
        hit = q >= 1 / (1 + ratio)
        tp = int(y[hit].sum())
        fp = int(hit.sum()) - tp
        fn = int(y.sum()) - tp
        tn = len(q) - tp - fp - fn
        outputs["costs"].append(
            dict(
                **key,
                miss_cost=ratio,
                n=len(q),
                hits=tp,
                false_alarms=fp,
                misses=fn,
                correct_negatives=tn,
                cost_per_bin=(fp + ratio * fn) / len(q) if len(q) else None,
            )
        )


def one(outputs, meta, key, data, truth):
    current, held = (data[data.fit_year == yr].reset_index(drop=True) for yr in (2026, 2025))
    same = [
        "issue_utc",
        "target_utc",
        "structural",
        "source_utc",
        "printed_utc",
        "second_utc",
        "kp_thirds",
    ]
    require(current[same].equals(held[same]), "Different archives across base fits")
    k = key["lead"]
    lo = START + 24 * key["skip_days"]
    require(
        current.issue_utc.tolist() == [stamp(t) for t in range(lo, END - k, 3)]
        and current.target_utc.tolist() == [stamp(t) for t in range(lo + k, END, 3)],
        "Test grid",
    )
    issue = pd.DatetimeIndex(pd.to_datetime(current.issue_utc, utc=True))
    has = current.source_utc.notna().to_numpy()
    require(
        np.array_equal(current.kp_thirds.notna(), has)
        and current.target_utc.isin(truth.index).all(),
        "Support",
    )
    y = (truth.reindex(current.target_utc).to_numpy() >= 15).astype(float)
    (record,) = [v for v in meta["parameters"] if v["lead"] == k and v["clock"] == key["clock"]]
    outputs["coverage"].append(
        dict(
            **key,
            n=len(y),
            positive=y.sum(),
            structural=current.structural.sum(),
            missing=len(y) - has.sum() - current.structural.sum(),
            matched=has.sum(),
            matched_positive=y[has].sum(),
            fit_common=record["paired"],
            fit_positive=record["paired_positive"],
        )
    )
    scores = {}
    for mode, df in (("update", current), ("hold", held)):
        values = {n: df[n].to_numpy() for n in METHODS}
        require(
            all(np.isfinite(v).all() and v.min() >= 0 and v.max() <= 1 for v in values.values()),
            "Probability",
        )
        scores[mode] = values
    for scope, mask in (("complete", np.ones(len(y), bool)), ("paired", has)):
        tag = dict(**key, scope=scope)
        diffs = []
        interaction = []
        losses = {}
        for mode, values in scores.items():
            base = dict(**tag, fit=mode)
            losses[mode] = {}
            for name, q in values.items():
                measure(outputs, dict(**base, method=name), y[mask], q[mask])
                losses[mode][name] = (q - y) ** 2
            for a, b in PAIRS:
                diffs.append(
                    (
                        dict(**base, a=a, b=b),
                        losses[mode][a] - losses[mode][b],
                        values[a] != values[b],
                    )
                )
        for name in METHODS:
            interaction.append(
                (
                    dict(**tag, method=name),
                    losses["update"][name] - losses["hold"][name],
                    scores["update"][name] != scores["hold"][name],
                )
            )
        joint = lambda mode: losses[mode]["joint"] - losses[mode]["matched"]
        delta = joint("update") - joint("hold")
        interaction.append((dict(**tag, method="joint_minus_matched"), delta, delta != 0))
        outputs["gaps"].extend(effects(issue, mask, diffs))
        outputs["retraining"].extend(effects(issue, mask, interaction))


def run(reference, forecasts, out):
    old = fixed(reference)
    seal, f = unpack(forecasts, "forecast")
    require(
        seal["rows"] == len(f) == 39024 and set(f.fit_year) == {2025, 2026}, "Expected two panels"
    )
    path = KP / "data-2026/observations.csv"
    require(digest(path) == GFZ, "Verifying archive")
    truth = read(path).set_index("target_utc", verify_integrity=True)["kp_thirds"]
    outputs = defaultdict(list)
    for k in K:
        for clock in ERAS:
            for skip in (0, 3):
                rows = f[
                    (f.lead == k) & (f.clock == clock) & (f.issue_utc >= stamp(START + 24 * skip))
                ]
                one(outputs, old, dict(lead=k, clock=clock, skip_days=skip), rows, truth)
    out.mkdir(parents=True, exist_ok=False)
    for name, rows in outputs.items():
        pd.DataFrame(rows).to_csv(
            out / (name + ".csv"), index=False, mode="x", lineterminator="\n", float_format="%.12g"
        )
        print(name, len(rows), digest(out / (name + ".csv")))


if __name__ == "__main__":
    p = ArgumentParser(description=__doc__)
    for name in ("reference", "forecasts", "out"):
        p.add_argument("--" + name, type=Path, required=True)
    args = p.parse_args()
    with threadpool_limits(limits=1):
        run(**vars(args))
