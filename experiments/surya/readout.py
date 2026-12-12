"""Rebuild the published Surya readouts from public observations and freshly computed features."""
import argparse
import csv
import gzip
import hashlib
import json
from pathlib import Path
import sys
from types import SimpleNamespace
from zipfile import ZipFile

import numpy as np
from sklearn.decomposition import PCA
from sklearn.linear_model import Ridge
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from threadpoolctl import threadpool_limits

BASE = Path(__file__).resolve().parent
WEIGHT_SHA = "7cac7599a371a3a1c61ba133aa192db987fa9efb0ab88a0ccc3119220c498bf1"
CODE_SHA = "625e4c167b6f4d9c6fd2235a5db111e81937251e910457884e0acdce9159dbf5"

def load_features(directory):
    manifest = json.loads((BASE/"input_manifest.json").read_bytes())
    features = {}
    for anchor, expected in manifest.items():
        file = directory/(anchor.replace(":","")+".json")
        value = json.loads(file.read_bytes())
        if value["anchor_utc"] != anchor or value["data"] != expected["data"]:
            raise ValueError("Mismatched inputs at "+anchor)
        if value["checkpoint_sha256"] != WEIGHT_SHA or value["source_sha256"] != CODE_SHA:
            raise ValueError("Mismatched model at "+anchor)
        if value["inference_dtype"] != "autocast_bfloat16" or value["representation"] != "native_4096_last_token_layer_spatial_mean":
            raise ValueError("Mismatched representation at "+anchor)
        vector = np.asarray(value["features"],dtype="<f4")
        if vector.shape != (1280,) or not np.isfinite(vector).all():
            raise ValueError("Invalid feature values at "+anchor)
        if value["extractor_sha256"] not in {
                "ef4adff619dc1619eb460d4a40bfdb5d7b6fa975f82f6217e2909d2d0721052b",
                "1154a47c527987844fc45c47ae043b4d26166c9ff98df2b498b6226ce8372ea1"}:
            raise ValueError("Unknown extraction procedure at "+anchor)
        if hashlib.sha256(vector.tobytes()).hexdigest()!=expected["feature_sha256"]:
            raise ValueError("Representation differs from the registered reference at "+anchor)
        features[anchor]=vector.astype(np.float64)
    return features

def windows(values):
    return np.ascontiguousarray(values.reshape(len(values),-1,24)[:,:,::-1].transpose(0,2,1)).reshape(len(values),-1)

def run(args):
    kit = args.kit.resolve()
    r2 = kit/"r2"
    toolkit = r2/"toolkit"
    sys.path[:0] = [str(kit), str(r2), str(toolkit)]
    import replay
    import benchmark
    import rebuild_public_subset as rebuild
    from public_roster import TASKS, public_rows
    benchmark.verify()
    features = load_features(args.features)
    name, baseline, lead = TASKS[args.task]
    folds = json.loads(gzip.decompress((BASE/"folds.json.gz").read_bytes()))[name]
    config = SimpleNamespace(source=args.source.resolve(),candidate=toolkit)
    manifest=r2/"public_manifest.zip"
    with ZipFile(manifest) as bundle:
        rebuild.verify_manifest(manifest)
        origin_rows,_=public_rows(bundle,args.task)
        targets={r["issue_utc"]:r["target_hour_start_utc"] for r in origin_rows}
        fold_registry=json.loads(bundle.read("folds.json"))[name]
        if args.task=="c1":
            window, labels, _, versions=rebuild.wind_pipeline(config,bundle,replay)
            permitted={y:set(d["target_valid_fit_origins_utc"]) for y,d in fold_registry.items()}
        else:
            window, labels, _, versions=rebuild.dst_pipeline(config,bundle,replay)
            membership=replay.record_rows(bundle,"c2_training_memberships.jsonl.gz")
            permitted={y:{r["issue_utc"] for r in membership if int(y) in r["tree_fit_years"]} for y in folds}
    rows=[]; receipt={}
    for year,fold in sorted(folds.items()):
        train=sorted(fold["train"]);test=sorted(fold["test"])
        tr=replay.clocks(train); te=replay.clocks(test)
        if set(train)-permitted[year] or set(test)-set(targets) or set(test)&set(train):
            raise ValueError("Unregistered or overlapping train/test origins")
        cutoff=replay.clocks([fold_registry[year]["fit_cutoff_utc"]])[0]
        if np.any(tr+(lead+2)*replay.HOUR>=cutoff) or any(not s.startswith(year) for s in test):
            raise ValueError("Frozen time split violated")
        for subset in (fold["train"],fold["test"]):
            if np.any(replay.clocks(subset.values())>=replay.clocks(subset.keys())):
                raise ValueError("Image anchor follows issue")
        train_anchors=sorted(set(fold["train"].values()))
        x, z, y = windows(window(tr)), windows(window(te)), labels(tr)
        if not (np.isfinite(x).all() and np.isfinite(z).all() and np.isfinite(y).all()):
            raise ValueError("Invalid public training target or window")
        # Fit PCA once per distinct training image pair. Ridge uses the registered per-issue rows.
        with threadpool_limits(limits=2):
            pca = PCA(n_components=16,svd_solver="full").fit(np.stack([features[a] for a in train_anchors]))
            def embed(roster,clocks):
                return pca.transform(np.stack([features[roster[t]] for t in clocks]))
            X=np.column_stack((x,embed(fold["train"],train)))
            Z=np.column_stack((z,embed(fold["test"],test)))
            ridge=make_pipeline(StandardScaler(),Ridge(alpha=1.0)).fit(X,y)
            pred=ridge.predict(Z)
        rows.extend((t,targets[t],float(p)) for t,p in zip(test,pred))
        receipt[year]=dict(train_origins=len(train),train_anchors=len(train_anchors),test_origins=len(test),
                           fit_issue_sha256=replay.array_hash(tr,"<i8"),fit_target_sha256=replay.array_hash(y,"<f8"),
                           fit_scalar_sha256=replay.array_hash(x,"<f8"),test_scalar_sha256=replay.array_hash(z,"<f8"))
    args.out.mkdir(exist_ok=False,parents=True)
    benchmark.write(args.out/"submission.csv",benchmark.FIELDS,rows)
    score=benchmark.score(args.run,args.task,args.out/"submission.csv",partial=True)
    reference=r2/"predictions"/args.task/"surya_plus_scalar_ridge.csv"
    with reference.open(newline="",encoding="utf8") as f:
        expected=list(csv.DictReader(f))
    if [(x["issue_utc"],x["target_utc"]) for x in expected] != [x[:2] for x in rows]:
        raise ValueError("Different test issues")
    max_abs=float(np.max(np.abs(np.array([x[2] for x in rows])-np.array([float(x["prediction_nt"]) for x in expected]))))
    report=dict(task=args.task,folds=receipt,versions=versions,score=score,
                max_abs_difference_to_registered_forecasts_nt=max_abs,
                absolute_forecast_tolerance_nt=1e-5,within_tolerance=max_abs<1e-5)
    benchmark.save(args.out/"receipt.json",report)
    print(args.task,score["matched"],score["delta"],max_abs,flush=True)
    if max_abs>=1e-5:
        raise ValueError("Forecast tolerance exceeded")

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--task",required=True,choices=("c1","c2"))
    for name in ("kit","source","run","features","out"):
        p.add_argument("--"+name,required=True,type=Path)
    run(p.parse_args())
