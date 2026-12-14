"""Retrain and seal base probabilities for 2026. Never read the verifying 2026 Kp column."""

from argparse import ArgumentParser
from pathlib import Path
from io import BytesIO
import json
import sys
import warnings
import numpy as np
import pandas as pd
from sklearn.exceptions import ConvergenceWarning
from threadpoolctl import threadpool_limits

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "epochs"))
from fit import archives, digest, features, grid, hash_array, hour, infer, K, require, stamp, design
from evaluate import read
from reuse import fixed, freeze, store_csv, SPEC, START, END, SEAL


def test_only(old, prefix):
    origin, raw, labels = old
    require(len(raw) == len(labels) == START - origin, "Original observation end")
    meta = json.loads((HERE.parent / "continuity/version.json").read_bytes())
    require(
        digest(prefix) == meta["prefix_sha256"] and meta["hours"] == END - START, "Changed prefix"
    )
    cfg = design()
    require(cfg["feature_columns"] == [40, 24, 23, 16, 8], "Unexpected columns")
    # Read only the timestamp and five input variables in the new year.
    buf = np.loadtxt(BytesIO(prefix.read_bytes()), usecols=[0, 1, 2, *cfg["feature_columns"]])
    j = np.arange(END - START)
    require(
        len(buf) == len(j)
        and np.all(buf[:, 0] == 2026)
        and np.array_equal(buf[:, 1], 1 + j // 24)
        and np.array_equal(buf[:, 2], j % 24),
        "Unexpected calendar",
    )
    extra = buf[:, 3:].copy()
    extra[np.isclose(extra, cfg["fill_codes"], atol=0.001)] = np.nan
    require(np.isfinite(extra[:, 0]).all() and not np.isinf(extra).any(), "Bad inputs")
    return origin, np.vstack((raw, extra)), labels


def one(source, k, base_year, past, old, extension, first):
    origin, raw, labels = source
    cutoff = hour(base_year - 1, 12, 5)
    train = np.arange(hour(base_year - 11), cutoff - k - 4, 3, dtype=np.int64)
    t = np.arange(START, END - k, 3, dtype=np.int64)
    require(train[-1] + k + 4 < cutoff < START and t[-1] + k + 3 == END, "Label support")
    x = features(origin, raw[: cutoff - origin], train)
    kraft = labels[train + k - origin]
    event = (kraft >= 5).astype(np.int64)
    z = features(origin, raw[: t[-1] - origin - 1], t)
    old_grid = grid("recent", 2025, "Kp", k)
    held = base_year == 2025
    selected = first[0] if held else first[1]
    (meta,) = [
        r
        for r in selected["folds"]
        if r["task"] == "Kp" and r["year"] == base_year and r["lead"] == k
    ]
    (new,) = [r for r in first[1]["folds"] if r["task"] == "Kp" and r["lead"] == k]
    check = {
        "n": len(train),
        "times": hash_array(train, "<i8"),
        "x": hash_array(x),
        "y": hash_array(kraft),
        "cutoff": stamp(cutoff),
        "last_available": stamp(train[-1] + k + 4),
    }
    require(all(meta[field] == v for field, v in check.items()), "Different rolling training data")
    require(hash_array(z) == new["z"] and new["valid"] == len(t), "Changed forecast inputs")
    if held:
        before = features(origin, raw[: old_grid[-1] - origin - 1], old_grid)
        (seed,) = [r for r in old["annual"] if r["lead"] == k and r["year"] == 2025]
        require(
            hash_array(before) == seed["z"] == meta["z"]
            and hash_array(event, "<i8") == seed["y"]
            and seed["x"] == check["x"],
            "Original binary fit",
        )
        # Obtain the 2025 and 2026 predictions from the very same fitted models.
        both = np.vstack((before, z))
    else:
        both = z
    pred, ok = infer("entry", x, event, both)
    reg, _ = infer("Kp", x, kraft, both)
    require(hash_array(train[ok], "<i8") == meta["complete_times"], "Changed complete cases")
    pred["mean_forecast"] = reg["native"]
    frame = pd.DataFrame(pred)
    nprev = len(old_grid) if held else 0
    if held:
        previous = past[(past.lead == k) & past.issue_utc.str.startswith("2025-")]
        require(previous.issue_utc.tolist() == [stamp(i) for i in old_grid], "Prior calendar")
        for c in frame.columns:
            require(
                np.allclose(
                    frame[c].to_numpy()[:nprev],
                    previous[c].to_numpy(),
                    rtol=0,
                    atol=5e-13,
                    equal_nan=True,
                ),
                "Held refit " + c,
            )
    out = frame.iloc[nprev:].reset_index(drop=True)
    out.insert(0, "issue_utc", [stamp(i) for i in t])
    out.insert(1, "target_utc", [stamp(i + k) for i in t])
    out.insert(2, "lead", k)
    out.insert(3, "fit_year", base_year)
    if not held:
        annual = extension[(extension.task == "Kp") & (extension.lead == k)]
        require(
            out.issue_utc.tolist() == annual.issue_utc.tolist()
            and out.target_utc.tolist() == annual.target_utc.tolist()
            and np.array_equal(out.mean_forecast.to_numpy(), annual.native.to_numpy()),
            "Unexpected mean regression",
        )
    return out, dict(
        fit_year=base_year,
        lead=k,
        **check,
        complete=meta["complete"],
        binary=hash_array(event, "<i8"),
        test=len(t),
        test_inputs=hash_array(z),
        prior_checked=nprev,
        positive=int(event.sum()),
        positive_complete=int(event[ok].sum()),
    )


def fit(a):
    parent = a.reference / "forecasts"
    old = fixed(a.reference)
    prev = parent / "exceedance/annual.csv"
    require(digest(prev) == old["files"]["annual.csv"], "Prior classifier outputs")
    prior = read(prev)
    # The shared reader also accepts two earlier archives. They remain unused here.
    a.cache = a.history = None
    source = test_only(archives(a, "recent"), a.prefix)
    history = parent / "rolling/forecast.json"
    fresh = parent / "continuity/extension.json"
    require(
        digest(history) == "d048ae20b4428553f3780a25a018a69c03c6e215315e7d4e117e03654a66fb89"
        and digest(fresh) == "fca1e95b84b36aa2fdbc453565536150ca918852897287d8d2e836567381f545",
        "Annual metadata",
    )
    first = [json.loads(p.read_bytes()) for p in (history, fresh)]
    path = parent / "continuity/extension.csv.gz"
    import gzip
    from hashlib import sha256

    raw = gzip.decompress(path.read_bytes())
    require(sha256(raw).hexdigest() == first[1]["sha256"], "2026 annual predictions")
    extension = read(BytesIO(raw))
    frames = []
    evidence = []
    for k in K:
        for year in (2026, 2025):
            rows, proof = one(source, k, year, prior, old, extension, first)
            frames.append(rows)
            evidence.append(proof)
            print("Base fits", year, k, len(rows), flush=True)
    a.out.mkdir(exist_ok=False, parents=True)
    b = pd.concat(frames, ignore_index=True)
    require(
        len(b) == 13008 and not b.duplicated(["fit_year", "issue_utc", "lead"]).any(),
        "Incomplete panel",
    )
    seal = store_csv(a.out / "base.csv.gz", b)
    freeze(
        a.out / "base.json",
        dict(protocol=SPEC, calibration=SEAL, evidence=evidence, uncompressed=seal),
    )
    print("Base forecast seal", seal)


if __name__ == "__main__":
    p = ArgumentParser(description=__doc__)
    for k in ("recent", "prefix", "reference", "out"):
        p.add_argument("--" + k, type=Path, required=True)
    warnings.filterwarnings("error", category=ConvergenceWarning)
    with threadpool_limits(limits=1):
        fit(p.parse_args())
