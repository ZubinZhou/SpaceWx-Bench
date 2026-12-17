"""Create two separate pointwise CSV submissions from entrant.py prepare."""

from pathlib import Path
import argparse
import csv
import math
import os

for name in ("MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS"):
    os.environ[name] = "1"
import numpy as np


def read(path):
    with path.open(encoding="utf8", newline="") as f:
        return list(csv.DictReader(f))


def write(rows, out):
    with out.open("x", encoding="utf8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["id", "p"], lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


def features(row, logit):
    u = float(row["native"])
    if logit:
        u = max(1e-6, min(1 - 1e-6, u))
        u = math.log(u / (1 - u))
    return u, float(row["bulletin_kp"])


def fit(train, h, logit):
    rows = [r for r in train if int(r["lead_h"]) == h]
    x = np.array([features(r, logit) for r in rows])
    y = np.array([float(r["y"]) for r in rows])
    mu = x.mean(0)
    scale = x.std(0)
    z = (x - mu) / scale
    beta = np.linalg.solve(
        z.T @ z + 0.001 * len(rows) * np.eye(2), z.T @ (y - y.mean())
    )
    w = beta / scale
    off = y.mean() - mu @ w

    def predict(row):
        x0, x1 = features(row, logit)
        return float(max(0, min(1, off + x0 * w[0] + x1 * w[1])))

    return predict


def create(data, out):
    train = read(data / "train.csv")
    queries = read(data / "queries.csv")
    if len(train) != 3288 or len(queries) != 29868:
        raise ValueError("Expected the fixed matched calendar")
    out.mkdir(parents=True, exist_ok=False)
    for label in ("ridge", "logit"):
        model = {h: fit(train, h, label == "logit") for h in [24, 48]}
        write(
            (dict(id=r["id"], p=model[int(r["lead_h"])](r)) for r in queries),
            out / (label + ".csv"),
        )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("data", type=Path)
    p.add_argument("out", type=Path)
    a = p.parse_args()
    create(a.data, a.out)
