"""Rebuild the seven paired tests from loss totals. Python 3.11, NumPy 2.2.6."""
import csv
import os
from pathlib import Path
for flag in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[flag] = "1"
import numpy as np
from resolution import B, mde

def read(name):
    path = Path(__file__).resolve().parent / "results" / name
    with path.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))

def evaluate(t, blocks):
    span = 0 if t == "D3" else 28
    rng = np.random.default_rng(20261219 + int(t[1]) * 100 + span)
    panels = []
    for direction in sorted({r["direction"] for r in blocks}):
        rows = [r for r in blocks if r["direction"] == direction]
        rows.sort(key=lambda r: int(r["block"]))
        strata = np.array([int(r["stratum"]) for r in rows])
        n = np.array([int(r["n"]) for r in rows])
        loss = np.array([[float(r["ridge_sum"]), float(r["lightgbm_sum"])] for r in rows])
        if t == "D3":
            loss /= n[:, None]
            n = np.ones_like(n)
        # First row gives the observed score, subsequent rows the paired draws.
        w = np.ones((B+1, len(n)))
        for year in np.unique(strata):
            idx = np.flatnonzero(strata == year)
            k = len(idx)
            w[1:, idx] = rng.multinomial(k, np.full(k, 1/k), size=B)
        scores = (w @ loss) / (w @ n)[:, None]
        panels.append(np.sqrt(scores) if t in ("D1", "D2", "D3") else scores)
    ridge, tree = np.mean(panels, axis=0).T
    return mde(ridge[0]-tree[0], ridge[1:]-tree[1:])

def main():
    blocks = read("blocks.csv")
    paper = read("resolution.csv")
    results = {}
    if len(paper) != 7 or len(blocks) != 217 or sum(int(r["n"]) for r in blocks) != 23489:
        raise ValueError("Incomplete block or comparison table")
    for ref in paper:
        t = ref["task"]
        group = [r for r in blocks if r["task"] == t]
        if len(group) != int(ref["clusters"]):
            raise ValueError("Unexpected block count for " + t)
        results[t] = evaluate(t, group)
    adj = 0
    for i, row in enumerate(sorted(results.values(), key=lambda r: r["p_boot"])):
        adj = max(adj, min(1., (7-i) * row["p_boot"]))
        row["p_holm"] = adj
    print("Task    Ridge - LightGBM      95% interval        Holm p    MDE+      MDE-")
    for ref in paper:
        row = results[ref["task"]]
        fields = "advantage lo hi p_holm mde80_gain mde80_loss p_boot se".split()
        for k in fields:
            np.testing.assert_allclose(row[k], float(ref[k]), atol=1e-9, rtol=0,
                                       err_msg=ref["task"] + " " + k)
        print("%s   %14.6f   [%10.6f,%10.6f]  %.6f  %.6f  %.6f" %
              (ref["task"], *(row[k] for k in fields[:6])))
    print("Table 3 reproduced from 217 blocks with 20,000 paired draws per task.")

if __name__ == "__main__":
    main()

