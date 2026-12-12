"""Audit repeated Surya two-image inputs and evaluate forecasts on fold-new anchors."""
import argparse
from datetime import datetime, timedelta
import gzip
import json
from pathlib import Path
import sys
import tempfile

def read_fold_file(path):
    return json.loads(gzip.decompress(path.read_bytes()))

def clock(timestamp):
    return datetime.strptime(timestamp,"%Y-%m-%dT%H:%M:%SZ")

def age_hours(origin, anchor):
    return (clock(origin)-clock(anchor)).total_seconds()/3600

def age_summary(mapping, np):
    ages=[age_hours(t,a) for t,a in mapping.items()]
    if not ages:return None
    if min(ages)<=0:raise ValueError("Future image anchor")
    return dict(min=min(ages),median=float(np.median(ages)),max=max(ages))

def run(core, surya, replay, out):
    import numpy as np
    sys.path.insert(0,str(core.resolve()))
    import benchmark as b
    b.verify()
    f=read_fold_file(surya/"folds.json.gz")
    registered=json.loads((surya/"input_manifest.json").read_bytes())
    expected_tasks={"c1_wind_b72":"c1", "c2_dst24":"c2"}
    if f.keys()!=expected_tasks.keys():raise ValueError("Unexpected task manifest")
    for t,entry in registered.items():
        date=clock(t)
        keys=[(date+timedelta(hours=h)).strftime("%Y/%m/%Y%m%d_%H%M.nc") for h in [-1,0]]
        if keys!=[r["key"] for r in entry["data"]]:raise ValueError(t)
    by_task={}
    with tempfile.TemporaryDirectory() as tmp:
        for key,folds in f.items():
            task=expected_tasks[key]
            counts={}
            kept={}
            known={}
            for year,fold in sorted(folds.items()):
                train=fold["train"]
                test=fold["test"]
                train_anchors=set(train.values())
                test_anchors=set(test.values())
                if not ((train_anchors|test_anchors)<=registered.keys()):
                    raise ValueError("Unknown NetCDF pair")
                if set(train)&set(test) or not all(t[:4]==year for t in test):
                    raise ValueError("Overlapping origin split")
                overlap=train_anchors&test_anchors
                details=[]
                for a in sorted(overlap):
                    rows={}
                    for name, roster in [("train",train),("test",test)]:
                        times=sorted(i for i,v in roster.items() if v==a)
                        rows[name]=dict(issues=len(times),first=times[0],last=times[-1])
                    details.append(dict(anchor=a,**rows))
                unknown={i:v for i,v in test.items() if v not in overlap}
                if kept.keys()&unknown.keys() or known.keys()&test.keys():raise ValueError(year)
                kept.update(unknown)
                known.update(test)
                counts[year]=dict(train_issues=len(train),unique_train_anchors=len(train_anchors),
                    test_issues=len(test),unique_test_anchors=len(test_anchors),
                    shared_anchors=len(overlap),test_issues_on_shared_anchor=len(test)-len(unknown),
                    fold_new_anchors=len(test_anchors-overlap),test_issues_on_fold_new_anchor=len(unknown),
                    test_image_age_hours=age_summary(test,np),fold_new_test_image_age_hours=age_summary(unknown,np),
                    details=details)
            source=replay/"examples"/task/"surya_plus_scalar_ridge.csv"
            rows=b.read(source)
            if len(rows)!=len(known) or {r["issue_utc"] for r in rows}!=known.keys():
                raise ValueError("Study forecast roster mismatch")
            subset=Path(tmp)/(task+".csv")
            b.write(subset,b.FIELDS,[[r[k] for k in b.FIELDS] for r in rows if r["issue_utc"] in kept])
            orig=b.score(replay,task,source,partial=True)
            new=b.score(replay,task,subset,partial=True)
            if new["matched"]!=len(kept):raise ValueError("Changed scoring support")
            by_task[task]=dict(folds=counts,original_score=orig,fold_new_score=new,
                               submitted_forecast_sha256=b.digest(source),
                               kept_forecast_sha256=b.digest(subset))
    audit=dict(scope="historical Surya study forecast and registered reference on matched public issues",
               unit="one anchor is a pair of native 4096 x 4096 frames, 13 channels each, at anchor minus 60 minutes and anchor",
               age="issue minus nominal latest frame UTC, hours, weighted by test issue",
               rule="Within each fold exclude test issues whose exact two-frame anchor occurred at least once in that fold's train set",
               tasks=by_task,input_manifest_sha256=b.digest(surya/"input_manifest.json"),
               folds_sha256=b.digest(surya/"folds.json.gz"))
    out.write_bytes((json.dumps(audit,indent=2,sort_keys=True)+"\n").encode())
    for task,t in by_task.items():
        print(task,t["fold_new_score"]["matched"],t["fold_new_score"]["delta"],t["fold_new_score"]["ci95"])

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for name in ["core","surya","replay","out"]:
        p.add_argument("--"+name,required=True,type=Path)
    a=p.parse_args()
    run(a.core,a.surya,a.replay,a.out)
