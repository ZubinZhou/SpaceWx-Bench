"""Rebuild Table 3 directly from the PSP-to-SolO fold and a local Torch interpreter."""

from pathlib import Path
import subprocess
import sys
import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "comparisons/code"))
from factorial import get
from base_exp import rd, save, ci


def run(interpreter):
    (split,) = [s for s in get("D3")[1] if s.fold == "psp-to-solo-grid"]
    a, v, t = split.train, split.val, split.test
    assert t.y is None and max(a.target) < min(v.issue) and max(v.target) < min(t.issue)
    assert (len(a.y), len(v.y), len(t.x)) == (77, 42, 522)
    np.savez("training.npz", x=a.x, y=a.y, w=a.weight, V=v.x, Y=v.y, W=v.weight, T=t.x)
    with open("epochs.log", "w") as log:
        subprocess.run(
            [interpreter, "-B", str(HERE / "matched.py")], stdout=log, check=True
        )
    truth = {
        (r["issue_utc"], r["target_utc"]): float(r["truth_kms"] or "nan")
        for r in rd(Path("local/D3/input-grid/d3/ledger.csv"))
        if r["mission"] == "solo"
    }
    y = np.array([truth[i, u] for i, u in zip(t.issue, t.target)])
    valid = np.isfinite(y)
    full = valid & np.isfinite(t.x).all(1)
    groups = np.unique(t.group[valid])
    n = len(groups)
    assert (valid.sum(), full.sum(), n) == (419, 304, 6)
    rng = np.random.default_rng(20261219)
    weights = rng.multinomial(n, np.ones(n) / n, size=3000) / n
    reference = rd(HERE / "controls/selection_d3_scores.csv")
    records = []
    for key in ("00", "01", "10", "11"):
        predictions = np.load(key + ".npz", allow_pickle=False)
        count = 0
        for model in ("DLinear", "PatchTST", "iTransformer"):
            labels = ["ridge"] + [f"{model}_{s}" for s in (17, 43, 101, 137, 211)]
            err = (np.column_stack([predictions[k] for k in labels]) - y[:, None]) ** 2
            by_orbit = np.array(
                [
                    [err[m & (t.group == g)].mean(0) for g in groups]
                    for m in (valid, full)
                ]
            )

            def gaps(w):
                rmse = np.sqrt(w @ by_orbit)
                return rmse[:, :, :1] - rmse[:, :, 1:]

            seeds = gaps(np.ones((1, n)) / n)[:, 0]
            orig, complete = seeds.mean(1)
            draw = gaps(weights).mean(2)
            low, high = ci(draw[1] - draw[0])
            flips = int((seeds[0] * seeds[1] < 0).sum())
            count += int(orig * complete < 0)
            rec = dict(
                gap=orig,
                complete_gap=complete,
                shift=complete - orig,
                low=low,
                high=high,
                flips_by_seed=flips,
            )
            records.append(dict(setting=key, model=model, **rec))
            save("table3", records)
            (ref,) = [
                r for r in reference if r["setting"] == key and r["model"] == model
            ]
            np.testing.assert_allclose(
                list(rec.values()),
                [float(ref[k]) for k in rec],
                atol=5e-4,
                rtol=0,
                err_msg=key + " " + model,
            )
        print("Table 3", key, count, "of 3 sign changes")


if __name__ == "__main__":
    run(sys.argv[1])
