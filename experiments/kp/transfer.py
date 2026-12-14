"""Carry the frozen 2023–24 calibrators into a later, nonoverlapping target period."""

import argparse
import json
from pathlib import Path
import numpy as np
import pandas as pd
from scipy.special import expit
from threadpoolctl import threadpool_limits
from evaluate import (
    check_files,
    digest,
    forecasts,
    observations,
    policy,
    compare,
    require,
    output,
    DAYS,
    H,
    analyze,
    hit,
)
from calibrate import TRAIN, TEST, CUT, summarize

HERE = Path(__file__).resolve().parent
PLAN = "fad43601fda3746e47f522a652502d2eaa5ea97b0684517759efd831b273618f"
DATES = pd.date_range("2026-01-01", "2026-09-30", tz="UTC")


def shrink(older, newer, truth):
    """Exact lower weighted median. Integer thirds prevent a spurious tie break."""
    a, b, t = [np.rint(3 * v).astype("int64").ravel() for v in (older, newer, truth)]
    shift = b - a
    active = shift != 0
    if not active.any():
        return 0.0
    ratios = (t - a)[active] / shift[active]
    sort = np.argsort(ratios)
    weight = np.abs(shift[active][sort])
    idx = np.flatnonzero(2 * np.cumsum(weight) >= weight.sum())[0]
    return float(np.clip(ratios[sort[idx]], 0, 1))


def inputs(data, days, mode, training):
    x, post, modified, clock, _ = forecasts(data, days)
    if training:
        require(clock[TRAIN].max() < CUT.value, "Calibration split")
        x[TRAIN] = np.where(modified[TRAIN] < CUT.value, x[TRAIN], np.nan)
    deadline = clock if mode == "header" else clock + H // 12
    ready = post if mode == "header" else np.maximum(post, modified)
    _, s, used = policy(x, ready, deadline)
    return clock, s, used


def transform(cal, mode, dates, t, v, id_used):
    defaults = cal["defaults"]
    rows = []
    for j in range(4):
        x = v[:, :, j].ravel()
        used = id_used[:, :, j].ravel()
        data = dict(
            clock=mode,
            cycle=j,
            scheduled_utc=pd.to_datetime(t[:, :, j].ravel(), utc=True).strftime(
                "%Y-%m-%dT%H:%M:%SZ"
            ),
            target_utc=pd.date_range(dates[0], periods=len(x), freq="3h").strftime(
                "%Y-%m-%dT%H:%M:%SZ"
            ),
            used=used,
            mean=defaults["ols"],
            median=defaults["lad"],
            base_rate=defaults["prob"],
            constant2=2.0,
            raw=x,
        )
        for name in ("ols", "lad", "prob"):
            (spec,) = [
                c
                for c in cal["coefficients"]
                if c["clock"] == mode and c["cycle"] == j and c["model"] == name
            ]
            val = x * spec["slope"] + spec["intercept"]
            val = expit(val) if name == "prob" else np.clip(val, 0, 9)
            data[name] = np.where(used >= 0, val, defaults[name])
        data["binary"] = (x >= 5).astype(float)
        rows.append(pd.DataFrame(data))
    return pd.concat(rows, ignore_index=True)


def predict(data, later, calibration, out):
    check_files(data)
    # Deliberately do not open a verifying file for DATES.
    require(
        digest(later / "updates.csv")
        == json.loads((later / "updates.json").read_bytes())["updates"],
        "Later panel",
    )
    require(
        digest(calibration / "forecasts.csv")
        == json.loads((calibration / "seal.json").read_bytes())["forecast"],
        "Development seal",
    )
    cfg = json.loads((calibration / "parameters.json").read_bytes())
    known = pd.read_csv(calibration / "forecasts.csv", float_precision="round_trip")
    y = (
        pd.read_csv(data / "observations.csv", nrows=int(TRAIN.sum() * 8))
        .kp_thirds.to_numpy()
        .reshape(-1, 8)
        / 3
    )
    result, weights = [], {}
    for mode in ("header", "stamp5"):
        t, v, ids = inputs(data, DAYS, mode, True)
        # Require exact keys and identical 2025 predictions to numerical precision.
        prev = transform(cfg, mode, DAYS[TEST], t[TEST], v[TEST], ids[TEST])
        pd.testing.assert_frame_equal(
            prev, known[known.clock == mode].reset_index(drop=True), atol=1.0e-12, rtol=0
        )
        weight = shrink(v[TRAIN, :, 2], v[TRAIN, :, 3], y)
        weights[mode] = dict(
            w=weight, n=y.size, changed=int((v[TRAIN, :, 2] != v[TRAIN, :, 3]).sum())
        )
        a = inputs(later, DATES, mode, False)
        require(a[0].min() >= CUT.value, "New forecast before fit cutoff")
        result.append(transform(cfg, mode, DATES, *a))
    out.mkdir(exist_ok=False, parents=True)
    pred = out / "forecasts.csv"
    pd.concat(result, ignore_index=True).to_csv(pred, index=False, mode="x", lineterminator="\n")
    seal = dict(
        protocol=PLAN,
        updates=digest(later / "updates.csv"),
        forecast=digest(pred),
        parameters=digest(calibration / "parameters.json"),
        weights=weights,
    )
    (out / "seal.json").write_bytes((json.dumps(seal, indent=2) + "\n").encode())
    print(
        "Sealed",
        len(result) * len(DATES) * 32,
        "forecast rows and both weights before verification",
    )


def compare_blends(d, y, days, weights, split):
    ids = np.arange(len(days)) // 28
    n = ids[-1] + 1
    block = (
        ids,
        np.random.default_rng(140326).multinomial(n, np.ones(n) / n, size=10000).astype(float),
    )
    for mode, p in d.groupby("clock"):
        a, b = [p[p.cycle == j].raw.to_numpy().reshape(y.shape) for j in (2, 3)]
        w = weights[mode]["w"]
        for name, val in [
            ("older", a),
            ("newer", b),
            ("half", (a + b) / 2),
            ("weighted", a + w * (b - a)),
        ]:
            for other, ref in [("older", a), ("newer", b)]:
                comp = compare(val, ref, y, block)
                for tau in (15, 14):
                    z = hit(val, y, tau / 3)
                    yield dict(
                        split=split,
                        clock=mode,
                        a=name,
                        b=other,
                        w=w,
                        thirds=tau,
                        **comp,
                        hits=z["hits"],
                        misses=z["misses"],
                        false_alarms=z["false_alarms"],
                    )


def score(data, later, calibration, out):
    seal = json.loads((out / "seal.json").read_bytes())
    require(
        seal["protocol"] == PLAN
        and digest(out / "forecasts.csv") == seal["forecast"]
        and digest(calibration / "parameters.json") == seal["parameters"]
        and digest(later / "updates.csv") == seal["updates"],
        "Seal mismatch",
    )
    lock = json.loads((HERE / "later.json").read_bytes())
    for name, value in lock.items():
        require(digest(later / name) == value, "Changed " + name)
    check_files(data)
    y = observations(later, DATES)
    pred = pd.read_csv(out / "forecasts.csv", float_precision="round_trip")
    summarize(pred, y, DATES, out, 140326)
    analyze(later, out / "raw", DATES)
    old = pd.read_csv(calibration / "forecasts.csv", float_precision="round_trip")
    rows = list(
        compare_blends(old, observations(data)[TEST], DAYS[TEST], seal["weights"], "2025-dev")
    )
    rows += list(compare_blends(pred, y, DATES, seal["weights"], "2026"))
    rows += list(
        compare_blends(
            pred[pred.target_utc >= "2026-01-03"], y[2:], DATES[2:], seal["weights"], "2026-Jan3"
        )
    )
    output(out / "blend.csv", rows)
    part = out / "separate"
    part.mkdir(exist_ok=False)
    summarize(pred[pred.target_utc >= "2026-01-03"], y[2:], DATES[2:], part, 140326)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("stage", choices=["predict", "score"])
    for n in ("data", "later", "calibration", "out"):
        p.add_argument(n, type=Path)
    args = p.parse_args()
    require(digest(HERE / "holdout.md") == PLAN, "Plan changed")
    with threadpool_limits(limits=1):
        (predict if args.stage == "predict" else score)(
            args.data, args.later, args.calibration, args.out
        )
