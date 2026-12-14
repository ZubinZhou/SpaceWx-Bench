"""Small chronological Kp benchmark, with an outcome-free issue file and a separate scoring step."""

import argparse
from email.utils import parsedate_to_datetime
import json
from pathlib import Path
import numpy as np
import pandas as pd
from sklearn.linear_model import LinearRegression, LogisticRegression, QuantileRegressor
from sklearn.metrics import average_precision_score
from threadpoolctl import threadpool_limits
from evaluate import (
    check_files,
    digest,
    forecasts,
    DAYS,
    H,
    require,
    policy,
    output,
    observations,
    compare,
    hit,
)

HERE = Path(__file__).resolve().parent
CUT = pd.Timestamp("2025-02-01", tz="UTC")
TRAIN = DAYS.year < 2025
TEST = DAYS >= CUT + pd.Timedelta(days=2)
PROTOCOL = "1d7a0ea04a278aba0b8a94c5978c865158b7f47cb85efcab7004da5c5a02f499"


def predict(data, out):
    require(digest(HERE / "calibration.md") == PROTOCOL, "Changed calibration protocol")
    check_files(data)
    meta = json.loads((HERE / "sources.json").read_bytes())
    for y in (2023, 2024):
        require(parsedate_to_datetime(meta["modified"][f"Kp_def{y}.wdc"]) < CUT, "Label version")
    x, post, modified, t, _ = forecasts(data)
    require(t[TEST].min() >= CUT.value and t[TRAIN].max() < CUT.value, "Time split")
    train = pd.read_csv(data / "observations.csv", nrows=int(TRAIN.sum() * 8))
    require(train.target_utc.max() == "2024-12-31T21:00:00Z", "Training data")
    y = train.kp_thirds.to_numpy() / 3
    mean, med, rate = y.mean(), np.median(y), (y >= 5).mean()
    x[TRAIN] = np.where(modified[TRAIN] < CUT.value, x[TRAIN], np.nan)
    records, results = [], []
    for scenario in ("header", "stamp5"):
        clock = t if scenario == "header" else t + H // 12
        ready = post if scenario == "header" else np.maximum(post, modified)
        _, v, source = policy(x, ready, clock)
        for j in range(4):
            eligible = source[TRAIN, :, j].ravel() >= 0
            tr = v[TRAIN, :, j].reshape(-1, 1)[eligible]
            z = v[TEST, :, j].reshape(-1, 1)
            usable = source[TEST, :, j].ravel() >= 0
            p = {
                "mean": np.full(len(z), mean),
                "median": np.full(len(z), med),
                "base_rate": np.full(len(z), rate),
                "constant2": np.full(len(z), 2.0),
                "raw": z.ravel(),
            }
            for name, est, m, default in [
                ("ols", LinearRegression(), y, mean),
                ("lad", QuantileRegressor(quantile=0.5, alpha=0.0, solver="highs"), y, med),
                ("prob", LogisticRegression(C=1.0, max_iter=1000, tol=1e-9), y >= 5, rate),
            ]:
                est.fit(tr, m[eligible])
                val = (
                    est.predict_proba(z)[:, 1]
                    if name == "prob"
                    else np.clip(est.predict(z), 0.0, 9.0)
                )
                p[name] = np.where(usable, val, default)
                records.append(
                    dict(
                        clock=scenario,
                        cycle=j,
                        model=name,
                        n=len(tr),
                        test_n=len(z),
                        available=int(usable.sum()),
                        intercept=np.asarray(est.intercept_).item(),
                        slope=est.coef_.item(),
                    )
                )
            p["binary"] = (p["raw"] >= 5).astype(float)
            results.append(
                pd.DataFrame(
                    dict(
                        clock=scenario,
                        cycle=j,
                        scheduled_utc=pd.to_datetime(t[TEST, :, j].ravel(), utc=True).strftime(
                            "%Y-%m-%dT%H:%M:%SZ"
                        ),
                        target_utc=pd.date_range(DAYS[TEST][0], periods=len(z), freq="3h").strftime(
                            "%Y-%m-%dT%H:%M:%SZ"
                        ),
                        used=source[TEST, :, j].ravel(),
                        **p,
                    )
                )
            )
    out.mkdir(exist_ok=False, parents=True)
    output(out / "coefficients.csv", records)
    # Preserve full precision for transfer to a disjoint period.
    (out / "parameters.json").write_bytes(
        (
            json.dumps(
                dict(coefficients=records, defaults=dict(ols=mean, lad=med, prob=rate)), indent=2
            )
            + "\n"
        ).encode()
    )
    pred = out / "forecasts.csv"
    pd.concat(results, ignore_index=True).to_csv(pred, index=False, lineterminator="\n", mode="x")
    (out / "seal.json").write_bytes(
        (
            json.dumps(
                dict(
                    protocol=PROTOCOL,
                    cutoff=CUT.isoformat(),
                    observations=digest(data / "observations.csv"),
                    forecast=digest(pred),
                ),
                indent=2,
            )
            + "\n"
        ).encode()
    )
    print("Sealed", sum(len(q) for q in results), "historical forecast rows")


def score(data, out):
    check_files(data)
    seal = json.loads((out / "seal.json").read_bytes())
    require(
        seal["forecast"] == digest(out / "forecasts.csv") and seal["protocol"] == PROTOCOL,
        "Forecast identity",
    )
    d = pd.read_csv(out / "forecasts.csv", float_precision="round_trip")
    y = observations(data)[TEST]
    summarize(d, y, DAYS[TEST], out, 20251217)


def summarize(d, y, dates, out, seed):
    event = (y >= 5).astype(float)
    indices = np.arange(len(y)) // 28
    n = indices.max() + 1
    blocks = (
        indices,
        np.random.default_rng(seed).multinomial(n, np.ones(n) / n, size=10000).astype(float),
    )
    details, paired = [], []
    for clock, q in d.groupby("clock"):
        last = None
        for j, g in q.groupby("cycle"):
            require(
                len(g) == y.size
                and g.target_utc.tolist()
                == pd.date_range(dates[0], periods=y.size, freq="3h")
                .strftime("%Y-%m-%dT%H:%M:%SZ")
                .tolist(),
                "Test targets",
            )
            values = {
                c: g[c].to_numpy().reshape(y.shape)
                for c in [
                    "mean",
                    "median",
                    "constant2",
                    "raw",
                    "ols",
                    "lad",
                    "base_rate",
                    "prob",
                    "binary",
                ]
            }
            for method, z in values.items():
                if method in ("prob", "base_rate", "binary"):
                    res = dict(
                        brier=((z - event) ** 2).mean(),
                        ap=average_precision_score(event.ravel(), z.ravel()),
                        avg_probability=z.mean(),
                        observed=event.mean(),
                    )
                else:
                    res = dict(
                        mae=np.abs(z - y).mean(),
                        rmse=np.sqrt(((z - y) ** 2).mean()),
                        **hit(z, y, 5),
                    )
                details.append(dict(clock=clock, cycle=j, method=method, **res))
            for a, b in [
                ("raw", "constant2"),
                ("raw", "median"),
                ("lad", "raw"),
                ("lad", "median"),
                ("ols", "raw"),
                ("ols", "mean"),
                ("prob", "binary"),
                ("prob", "base_rate"),
                ("prob", "previous_prob"),
            ]:
                if b == "previous_prob" and last is None:
                    continue
                v = values[a]
                w = values[b] if b != "previous_prob" else last
                if a == "prob":
                    comp = compare((v - event) ** 2, (w - event) ** 2, np.zeros_like(y), blocks)
                else:
                    comp = compare(v, w, y, blocks)
                paired.append(
                    dict(
                        clock=clock,
                        cycle=j,
                        a=a,
                        b=b,
                        metric="Brier" if a == "prob" else "MAE",
                        delta=comp["delta"],
                        low=comp.get("low"),
                        high=comp.get("high"),
                        changed=comp["changed"],
                        delete_min=comp.get("delete_min"),
                        delete_max=comp.get("delete_max"),
                    )
                )
            last = values["prob"]
    output(out / "scores.csv", details)
    output(out / "comparisons.csv", paired)
    print("Scored", len(details), "method and cycle combinations,", len(paired), "contrasts")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("stage", choices=["predict", "score"])
    p.add_argument("data", type=Path)
    p.add_argument("out", type=Path)
    a = p.parse_args()
    with threadpool_limits(limits=1):
        (predict if a.stage == "predict" else score)(a.data, a.out)
