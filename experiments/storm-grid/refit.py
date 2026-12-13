"""Rebuild D2 storm readouts from public D2 folds and optional Surya features.

The default CPU check refits the scalar model. Pass --features DIRECTORY to
add the shared image head. At no point does fitting require the hourly test labels.
"""

import argparse
import hashlib
import json
from datetime import timedelta
from pathlib import Path

import numpy as np
from sklearn.decomposition import PCA
from sklearn.linear_model import Ridge
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from threadpoolctl import threadpool_info, threadpool_limits

from score import POLICIES, dt, keyed, locked, read, records, require, sha


COLUMNS = ("dst_nt", "plasma_speed_kms", "proton_density_cm3", "bz_gsm_nt", "field_mag_avg_nt")
FEATURE_MANIFEST = "940533ea1627b0610b9dd8165c78c0c62e15b4f8ac2c12af9d7ef938b10c4b73"
WEIGHT = "7cac7599a371a3a1c61ba133aa192db987fa9efb0ab88a0ccc3119220c498bf1"
SOURCE = "625e4c167b6f4d9c6fd2235a5db111e81937251e910457884e0acdce9159dbf5"
EXTRACTORS = {
    "ef4adff619dc1619eb460d4a40bfdb5d7b6fa975f82f6217e2909d2d0721052b",
    "1154a47c527987844fc45c47ae043b4d26166c9ff98df2b498b6226ce8372ea1",
}


def digest(x, dtype):
    return hashlib.sha256(np.asarray(x, dtype=dtype).tobytes()).hexdigest()


def load_vectors(study, paths):
    require(sha(study / "native.json") == FEATURE_MANIFEST, "Native frame manifest differs")
    vectors = {}
    for t, row in read(study / "native.json").items():
        filename = t.replace(":", "") + ".json"
        files = [p / filename for p in paths if (p / filename).is_file()]
        require(bool(files), "Missing feature " + t)
        item = read(files[0])
        require(item["anchor_utc"] == t and item["data"] == row["data"], "Mismatched frame pair " + t)
        require(
            item["checkpoint_sha256"] == WEIGHT
            and item["source_sha256"] == SOURCE
            and item["extractor_sha256"] in EXTRACTORS,
            "Surya source changed",
        )
        require(
            item["inference_dtype"] == "autocast_bfloat16"
            and item["representation"] == "native_4096_last_token_layer_spatial_mean",
            "Changed feature extraction",
        )
        vector = np.asarray(item["features"], dtype="<f4")
        require(
            vector.shape == (1280,)
            and np.isfinite(vector).all()
            and digest(vector, "<f4") == row["feature_sha256"],
            "Unexpected image feature " + t,
        )
        vectors[t] = vector.astype(np.float64)
    return vectors


def extract(train, fold_file, proof):
    times = np.array(
        [np.datetime64(t.removesuffix("Z"), "ns").astype("int64") for t in sorted(train)]
    )
    with np.load(fold_file, allow_pickle=False) as fold:
        ids = np.searchsorted(fold["tr_time"], times)
        require(np.array_equal(fold["tr_time"][ids], times), "Missing training case")
        x = fold["tr_x"][ids].reshape(len(ids), 120)
        y = fold["tr_y"][ids]
    for k, v, form in (("issue", times, "<i8"), ("scalar", x, "<f8"), ("target", y, "<f8")):
        require(digest(v, form) == proof["train_" + k + "_sha256"], "Training array differs " + k)
    require(
        np.isfinite(x).all()
        and np.isfinite(y).all()
        and all(dt(t) + timedelta(hours=26) < dt(proof["cutoff"]) for t in train),
        "Training cutoff",
    )
    return x, y


def history(folder):
    cache = {}
    for r in records(folder / "features.csv"):
        key = dt(r["issue_utc"])
        require(
            key not in cache and dt(r["source_hour_utc"]) == key - timedelta(hours=2),
            "Wrong input time",
        )
        row = [float(r[c]) if r[c] else np.nan for c in COLUMNS]
        require(
            all(int(r[c + "_missing"]) == int(np.isnan(val)) for c, val in zip(COLUMNS, row)),
            "Missing flag differs",
        )
        cache[key] = row
    return cache


def test_array(issues, cache):
    x = [[cache[dt(t) - timedelta(hours=k)] for k in range(23, -1, -1)] for t in issues]
    out = np.array(x, dtype=np.float32)
    # The original OMNI2 reader emits +0 for the signed zero values in text Bz.
    out[out == 0] = 0
    return out


def fill(raw, x, method):
    """Every observation used is at or before the corresponding lag."""
    if method == "carry":
        index = np.arange(24)[None, :, None]
        last = np.maximum.accumulate(np.where(np.isfinite(raw), index, -1), axis=1)
        older = np.take_along_axis(raw, last.clip(min=0), axis=1)
        raw = np.where(last >= 0, older, np.nan)
    flat = raw.reshape(len(raw), 120)
    return np.where(np.isnan(flat), x.mean(axis=0), flat)


def fit_images(vectors, train, test, x, y):
    # Unique anchors get equal PCA weight. Training cases get two half-weight rows.
    views = ("recent", "old")
    keys = sorted({a for pair in train.values() for a in pair.values()})
    basis = PCA(n_components=16, svd_solver="full").fit(np.stack([vectors[k] for k in keys]))

    def design(pairs, arm):
        return basis.transform(np.stack([vectors[pairs[t][arm]] for t in sorted(pairs)]))

    design_matrix = np.vstack([np.column_stack([x, design(train, k)]) for k in views])
    model = make_pipeline(StandardScaler(), Ridge(alpha=1.0))
    model.fit(design_matrix, np.tile(y, 2), ridge__sample_weight=np.full(2 * len(y), 0.5))
    return model, {k: design(test, k) for k in views}


def reconstruct(run, study, paths):
    before = read(study / "before.json")
    proof = locked(study)
    require(
        sha(study / "before.json") == proof["inputs"]
        and sha(study / "forecasts.csv") == proof["forecasts"],
        "Changed forecast or input digest",
    )
    for k in ("assignments.json", "train.json", "native.json"):
        require(sha(study / k) == before["hashes"][k], "Changed " + k)
    training = read(study / "train.json")
    pairs = read(study / "assignments.json")
    vectors = load_vectors(study, paths) if paths else None
    cache = history(
        ((run / "calendar") if (run / "calendar/dst-grid").is_dir() else run) / "dst-grid/inputs"
    )
    forecasts = records(study / "forecasts.csv")
    expected = {m: keyed([r for r in forecasts if r["policy"] == m], "issue_utc") for m in POLICIES}
    require(
        len(forecasts) == 420
        and len(pairs) == 210
        and all(set(v) == set(pairs) for v in expected.values()),
        "Changed test set",
    )
    counts = {}
    differences = {}
    for year, train in training.items():
        x, y = extract(train, run / "folds/dst-grid" / (year + ".npz"), proof["train"][year])
        test = {t: d for t, d in pairs.items() if t[:4] == year}
        issues = sorted(test)
        raw = test_array(issues, cache)
        require(digest(raw, "<f4") == proof["test"][year]["unfilled"], "Changed test inputs")
        counts[year] = {
            "train": len(train),
            "test": len(test),
            "missing_cells": int(np.isnan(raw).sum()),
        }
        base = make_pipeline(StandardScaler(), Ridge(alpha=1.0)).fit(x, y)
        if vectors:
            fitted, image_x = fit_images(vectors, train, test, x, y)
        for m in POLICIES:
            fixed = fill(raw, x, m)
            require(digest(fixed, "<f4") == proof["test"][year][m], "Filled history differs " + m)
            pred = {"scalar": base.predict(fixed)}
            if vectors:
                for view, mat in image_x.items():
                    pred["shared_" + view] = fitted.predict(np.column_stack((fixed, mat)))
            for name, result in pred.items():
                target = np.array([float(expected[m][t][name]) for t in issues])
                delta = float(np.max(np.abs(result - target)))
                require(np.isfinite(delta), "Nonfinite prediction")
                differences[name] = max(differences.get(name, 0.0), delta)
    return dict(
        counts=counts,
        native_vectors=len(vectors or {}),
        maximum_absolute_difference_nt=differences,
        total_forecasts_checked=420 * len(differences),
    )


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--run", type=Path, required=True)
    p.add_argument("--study", type=Path, required=True)
    p.add_argument(
        "--features", type=Path, nargs="+", help="Folders with independently extracted vectors"
    )
    p.add_argument("--out", type=Path, required=True)
    a = p.parse_args()
    with threadpool_limits(limits=2):
        result = reconstruct(a.run, a.study, a.features)
        kernels = sorted(
            [
                dict(
                    version=k.get("version"),
                    architecture=k.get("architecture"),
                    threads=k.get("num_threads"),
                )
                for k in threadpool_info()
                if k.get("internal_api") == "openblas"
            ],
            key=lambda k: str(k["version"]),
        )
    # A cross-platform refit uses float32 for the legacy scalar head and float64 for images.
    tolerances = {"scalar": 0.001, "shared_old": 1.0e-7, "shared_recent": 1.0e-7}
    require(
        all(v <= tolerances[k] for k, v in result["maximum_absolute_difference_nt"].items()),
        "Refit exceeds tolerance. The original scalar head is single precision. "
        "See README for tested OpenBLAS settings on AVX2/FMA hosts. " + str(result),
    )
    result.update(
        status="passed", tolerance_nt=tolerances, openblas=kernels, code_sha256=sha(Path(__file__))
    )
    a.out.parent.mkdir(exist_ok=True, parents=True)
    with a.out.open("x", encoding="utf8") as out:
        json.dump(result, out, indent=2, allow_nan=False)
        out.write("\n")
    print(
        "Validated",
        result["total_forecasts_checked"],
        "forecasts",
        result["maximum_absolute_difference_nt"],
    )


if __name__ == "__main__":
    main()
