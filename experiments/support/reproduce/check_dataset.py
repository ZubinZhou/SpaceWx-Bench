"""Compare one stand-alone dataset with the same environment's full CPU replay.

This local regression test checks every fold array, forecast and score. It also
recovers a feature-only submission without using the reconstruction ledgers.
"""
import argparse
import csv
from hashlib import sha256
import json
from pathlib import Path
from statistics import median
import sys
from tempfile import TemporaryDirectory

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/"benchmark"))
from folds import COUNTS, TASKS, predict, require


def read(file):
    return json.loads(file.read_bytes())


def digest(file):
    return sha256(file.read_bytes()).hexdigest()


def table(file):
    with file.open(encoding="utf8", newline="") as f:
        return list(csv.DictReader(f))


def median_fit(train):
    """Reimplement the six-hour example using only the public callback."""
    def forecast(case):
        values = [float(x) for x in case.x[-6:, 0] if np.isfinite(x)]
        return median(values) if len(values) >= 3 else None
    return forecast


def check(run, full):
    local = read(run/"summary.json")
    dataset = local["dataset"]
    wanted = {"D1": ("wind-field-grid",), "D2": ("dst-grid",),
              "D3": ("psp-to-solo-grid","solo-to-psp-grid")}[dataset]
    files = {"D1":"input-grid/d1/ledger.csv","D2":"dst-grid/inputs/grid.csv","D3":"input-grid/d3/ledger.csv"}
    for k,name in files.items():
        if k != dataset:
            require(not (run/name).exists(), "Unrelated ledger")
        else:
            require(digest(run/name)==digest(full/"calendar"/name), "Calendar differs")
    rows = [r for r in read(full/"calendar/summary.json")["rows"] if r["dataset"] == dataset]
    require(local["rows"] == rows and len(rows) == len(wanted)+int(dataset=="D1"), "Study scores")
    meta = read(run/"folds/folds.json")
    ref = read(full/"folds/folds.json")
    scores = read(run/"example.json")
    require(set(meta["tasks"]) == set(scores) == set(wanted), "Unexpected task or direction")
    for k in ("version","hours_before_issue"):
        require(ref[k]==meta[k], "Fold format")
    if dataset != "D3":
        for k in ("kit_sha256","manifest_sha256"):
            require(ref[k]==meta[k], "Membership source")
    else:
        require(meta["kit_sha256"] is meta["manifest_sha256"] is None, "Unexpected kit")
    tasks = {}
    for task in wanted:
        entries = meta["tasks"][task]
        require(entries == ref["tasks"][task], "Training or test splits changed")
        require([r["fold"] for r in entries] == list(TASKS[task]), "Missing or reordered split")
        fields = 0
        for spec in entries:
            name = Path("folds")/task/(spec["fold"]+".npz")
            require(digest(run/name)==spec["sha256"]==digest(full/name), "Changed fold archive")
            with np.load(run/name, allow_pickle=False) as a, np.load(full/name, allow_pickle=False) as b:
                require(set(a.files)==set(b.files) and len(a.files)==8, "Changed feature schema")
                for key in a.files:
                    x, y = a[key], b[key]
                    require(x.dtype==y.dtype and x.shape==y.shape and x.tobytes()==y.tobytes(), "Fold array")
                    fields += x.size
        prediction = Path("fitted")/(task+".csv")
        score = Path("fitted/scores")/(task+".json")
        require(digest(run/prediction)==digest(full/prediction), "Example forecast")
        require(read(run/score)==read(full/score) and scores[task]==read(full/score)["calendar_summary"],
                "Example score")
        with TemporaryDirectory() as tmp:
            output = Path(tmp)/"forecast.csv"
            report = predict(run/"folds", task, median_fit, output)
            a, b = table(output), table(full/"median"/(task+".csv"))
            require(len(a)==len(b)==report["issued"] and report["scheduled"]==COUNTS[task],"Median count")
            maximum = 0.
            for x, y in zip(a, b, strict=True):
                require(x["issue_utc"]==y["issue_utc"] and x["target_utc"]==y["target_utc"], "Median support")
                error = abs(float(x["prediction"])-float(y["prediction"]))
                require(np.isfinite(error) and error<1e-8, "Median value")
                maximum = max(maximum,error)
        tasks[task] = dict(folds=len(entries), array_values=fields, scheduled=COUNTS[task],
                           issued=len(table(run/prediction)), median_issued=report["issued"],
                           median_maximum_difference=maximum)
    return dict(status="passed", dataset=dataset, comparisons=len(rows), tasks=tasks)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--run", required=True, type=Path, help="One --dataset replay with --example")
    p.add_argument("--full", required=True, type=Path, help="Full replay_paper output")
    p.add_argument("--out", type=Path, help="Optional new JSON report")
    args = p.parse_args()
    obj = check(args.run, args.full)
    text = json.dumps(obj, indent=2, allow_nan=False)
    if args.out:
        with args.out.open("x", encoding="utf8", newline="\n") as f:
            f.write(text+"\n")
    print(text)
