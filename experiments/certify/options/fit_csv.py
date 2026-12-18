"""Standalone model example. Reads only two published CSVs. No rank or evaluator import."""

import csv, sys
from pathlib import Path
import numpy as np


def features(rows):
    a = np.array(
        [[float(r[k]) for k in ("native", "bulletin_kp", "age_h")] for r in rows]
    )
    p = np.clip(a[:, 0], 1e-6, 1 - 1e-6)
    return np.column_stack([np.log(p / (1 - p)), a[:, 1:], a[:, 1] * a[:, 2]])


def predict(train, query, k):
    w = np.array([float(r["sample_weight"]) for r in train])
    y = np.array([int(r["y"]) for r in train])
    x = features(train)[:, :k]
    mu = np.average(x, 0, weights=w)
    sd = np.sqrt(np.average((x - mu) ** 2, 0, weights=w))

    def design(x):
        return np.column_stack([np.ones(len(x)), (x - mu) / sd])

    X = design(x)
    beta = np.zeros(k + 1)
    reg = np.diag([0.0] + [1.0] * k)

    def loss(b):
        z = X @ b
        return w @ (np.logaddexp(0, z) - y * z) + 0.5 * b @ reg @ b

    for _ in range(80):
        prob = 1 / (1 + np.exp(-X @ beta))
        grad = X.T @ (w * (prob - y)) + reg @ beta
        if abs(grad).max() < 1e-8:
            break
        step = np.linalg.solve((X.T * (w * prob * (1 - prob))) @ X + reg, grad)
        scale = 1.0
        while loss(beta - scale * step) > loss(beta) + 1e-11:
            scale *= 0.5
            if scale < 1e-9:
                raise ArithmeticError("line search")
        beta -= scale * step
    assert abs(grad).max() < 1e-6
    return 1 / (1 + np.exp(-design(features(query)[:, :k]) @ beta))


if __name__ == "__main__":
    source, out = map(Path, sys.argv[1:])
    out.mkdir()

    def read(key):
        with (source / (key + "_options.csv")).open(newline="") as f:
            return list(csv.DictReader(f))

    t, q = read("train"), read("query")
    assert "rank" not in q[0] and "y" not in q[0]
    for k, label in [(2, "base"), (4, "age")]:
        with (out / (label + ".csv")).open("x", newline="") as f:
            writer = csv.writer(f, lineterminator="\n")
            writer.writerow(["id", "p"])
            for h in ["24", "48"]:
                sel = lambda rows: [r for r in rows if r["lead_h"] == h]
                sub = sel(q)
                writer.writerows(zip([r["id"] for r in sub], predict(sel(t), sub, k)))
