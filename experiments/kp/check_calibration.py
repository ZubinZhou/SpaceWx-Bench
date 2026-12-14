"""Independent chronology, fitted-optimum and score checks. Does not fit any estimator."""

import argparse
import csv
from datetime import datetime
from email.utils import parsedate_to_datetime
from hashlib import sha256
import json
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
CUT = "2025-02-01T00:00:00Z"
CHECKS = 0


def need(ok, why):
    if not ok:
        raise ValueError(why)


def same(a, b, eps=2.0e-9):
    global CHECKS
    if not np.allclose(a, b, rtol=eps, atol=eps):
        raise ValueError(f"Numerical mismatch {np.max(np.abs(np.asarray(a) - np.asarray(b)))}")
    CHECKS += 1


def read(path):
    return pd.read_csv(path, float_precision="round_trip")


def records(folder, before, end, train):
    truth = {}
    with (folder / "observations.csv").open(encoding="utf8") as f:
        for row in csv.DictReader(f):
            if before <= row["target_utc"] < end:
                truth[row["target_utc"]] = int(row["kp_thirds"]) / 3
    all_obs = {k: [] for k in truth}
    with (folder / "updates.csv").open(encoding="utf8") as f:
        for r in csv.DictReader(f):
            t = r["target_utc"]
            if t not in all_obs:
                continue
            need(int(r["cycle"]) == len(all_obs[t]), "Update order")
            released = bool(r["issued_utc"]) and (not train or r["modified_utc"] < CUT)
            if train:
                need(t < CUT and r["scheduled_utc"] < CUT, "Fit label outside development period")
            else:
                need(r["scheduled_utc"] > CUT, "Predicted before fit")
            all_obs[t].append(
                (
                    r["scheduled_utc"],
                    r["issued_utc"],
                    r["modified_utc"],
                    int(r["kp_thirds"]) / 3 if released else None,
                )
            )
    return all_obs, np.array(list(truth.values()))


def service(data, mode):
    choice = np.full((4, len(data)), -1, dtype=int)
    values = np.full_like(choice, 2.0, dtype=float)
    for i, updates in enumerate(data.values()):
        need(len(updates) == 4, "Cycle count")
        for step, (deadline, *_) in enumerate(updates):
            if mode == "stamp5":
                deadline = deadline.replace(":30:00Z", ":35:00Z")
            for j, (clock, post, mt, val) in enumerate(updates):
                if (
                    val is None
                    or clock > deadline
                    or post > deadline
                    or (mode == "stamp5" and mt > deadline)
                ):
                    continue
                choice[step, i] = j
                values[step, i] = val
    return choice, values


def verify_optimum(x, y, method, a, b):
    # Stationarity in the two coefficients. LAD has a subgradient interval at kinks.
    z = np.column_stack([np.ones(len(x)), x])
    v = a + b * x
    if method == "prob":
        g = z.T @ (1 / (1 + np.exp(-v)) - (y >= 5)) + [0, b]
        need(np.max(np.abs(g / len(x))) < 1.0e-6, "Logistic objective")
    if method == "ols":
        same(z.T @ (v - y) / len(x), [0, 0], eps=1.0e-8)
    if method == "lad":
        error = v - y
        off = np.abs(error) > 1.0e-7
        signs = z[off].T @ np.sign(error[off])
        on = z[~off]
        # In two dimensions, membership in the sum of symmetric line segments
        # can be checked along normals of the distinct segment generators.
        need(len(on) > 0, "LAD check needs a fitted knot")
        normals = np.unique(on[:, 1])
        for direction in [np.array([1.0, 0.0])] + [np.array([k, -1.0]) for k in normals]:
            need(abs(signs @ direction) <= np.abs(on @ direction).sum() + 1.0e-6, "LAD optimality")


def check_weights(raw, y, w):
    a, b = raw[2:]
    keep = a != b
    breaks = [0.0, 1.0] + np.clip((y - a)[keep] / (b - a)[keep], 0, 1).tolist()
    error = lambda v: np.mean(np.abs(a + v * (b - a) - y))
    best = min(error(v) for v in breaks)
    same(error(w), best)
    same(w, min(v for v in breaks if error(v) < best + 1.0e-12))


def check_metric(r, y, p):
    if r.method in ("binary", "prob", "base_rate"):
        same(r.brier, ((p - (y >= 5)) ** 2).mean())
        pp = 0.0
        event = y >= 5
        for u in np.unique(p):
            pp += np.mean(event[p >= u]) * np.sum(event & (p == u))
        same(r.ap, pp / event.sum())
        same(r.observed, event.mean())
        same(r.avg_probability, p.mean())
    else:
        same(r.n, len(y))
        same(r.mae, np.abs(y - p).mean())
        same(r.rmse, np.sqrt(((y - p) ** 2).mean()))
        same(r.hits, ((y >= 5) & (p >= 5)).sum())
        same(r.false_alarms, ((y < 5) & (p >= 5)).sum())
        same(r.misses, ((y >= 5) & (p < 5)).sum())
        same(r.correct_negatives, ((y < 5) & (p < 5)).sum())


def audit(train_set, dates, calibration, transfer):
    core, truth = records(train_set, "2023", "2025", True)
    need(len(truth) == 5848, "Train size")
    times = json.loads((HERE / "sources.json").read_bytes())["modified"]
    for name in ["Kp_def2023.wdc", "Kp_def2024.wdc"]:
        need(
            parsedate_to_datetime(times[name]) < datetime.fromisoformat(CUT.replace("Z", "+00:00")),
            "Annual product not available",
        )
    params = json.loads((calibration / "parameters.json").read_bytes())
    cfg = read(calibration / "coefficients.csv")
    seal = json.loads((transfer / "seal.json").read_bytes())
    need(
        sha256((calibration / "parameters.json").read_bytes()).hexdigest() == seal["parameters"],
        "Fit changed",
    )
    defaults = {"ols": truth.mean(), "lad": np.median(truth), "prob": (truth >= 5).mean()}
    for name, value in defaults.items():
        same(params["defaults"][name], value)
    samples = [
        (calibration, train_set, "2025-02-03", "2026", 2656),
        (transfer, dates, "2026", "2026-10-01", 2184),
    ]
    blends = read(transfer / "blend.csv")
    hits = 0
    for mode in ["header", "stamp5"]:
        idx, candidates = service(core, mode)
        w = seal["weights"][mode]["w"]
        check_weights(candidates, truth, w)
        same(seal["weights"][mode]["changed"], np.count_nonzero(candidates[2] != candidates[3]))
        for j in range(4):
            eligible = idx[j] >= 0
            for rule in ["ols", "lad", "prob"]:
                (item,) = [
                    r
                    for r in params["coefficients"]
                    if r["clock"] == mode and r["cycle"] == j and r["model"] == rule
                ]
                (row,) = cfg[
                    (cfg.clock == mode) & (cfg.cycle == j) & (cfg.model == rule)
                ].itertuples()
                same(row.n, eligible.sum())
                same(row.intercept, item["intercept"])
                same(row.slope, item["slope"])
                verify_optimum(
                    candidates[j, eligible], truth[eligible], rule, item["intercept"], item["slope"]
                )
        for folder, source, beg, end, size in samples:
            data, y = records(source, beg, end, False)
            need(len(y) == size, "Test size")
            p = read(folder / "forecasts.csv")
            scores = read(folder / "scores.csv")
            need(len(p) == size * 8 and len(scores) == 72, "Test rows")
            idx, raw = service(data, mode)
            for j in range(4):
                z = p[(p.clock == mode) & (p.cycle == j)]
                need(
                    z.target_utc.tolist() == list(data)
                    and z.scheduled_utc.tolist() == [r[j][0] for r in data.values()],
                    "Forecast calendar",
                )
                same(z.used, idx[j])
                same(z.raw, raw[j])
                same(z.binary, (raw[j] >= 5).astype(int))
                same(z.constant2, 2.0)
                for rule, column in [("ols", "mean"), ("lad", "median"), ("prob", "base_rate")]:
                    (item,) = [
                        r
                        for r in params["coefficients"]
                        if r["clock"] == mode and r["cycle"] == j and r["model"] == rule
                    ]
                    same(z[column], defaults[rule])
                    v = raw[j] * item["slope"] + item["intercept"]
                    v = 1 / (1 + np.exp(-v)) if rule == "prob" else v.clip(0, 9)
                    same(z[rule], np.where(idx[j] >= 0, v, defaults[rule]))
                for row in scores[(scores.clock == mode) & (scores.cycle == j)].itertuples():
                    check_metric(row, y, z[row.method].to_numpy())
                hits += len(z)
            for r in blends[blends.clock == mode].itertuples():
                if (r.split == "2025-dev") != (folder == calibration):
                    continue
                start = 16 if r.split == "2026-Jan3" else 0
                a, b = raw[2:, start:]
                values = {"older": a, "newer": b, "half": (a + b) / 2, "weighted": a + w * (b - a)}
                target = y[start:]
                same(r.n, len(target))
                same(r.mae_a, abs(values[r.a] - target).mean())
                same(r.mae_b, abs(values[r.b] - target).mean())
                same(r.delta, r.mae_a - r.mae_b)
                same(r.hits, ((target >= r.thirds / 3) & (values[r.a] >= r.thirds / 3)).sum())
    return dict(
        status="passed",
        rows=hits,
        fit_optima=24,
        blend_optima=2,
        checks=CHECKS,
        scope="Independent eligibility, numerical optima, calibrated predictions and aggregate scores.",
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for key in ["data", "later", "cal", "transfer"]:
        p.add_argument(key, type=Path)
    a = p.parse_args()
    print(json.dumps(audit(a.data, a.later, a.cal, a.transfer), indent=2))
