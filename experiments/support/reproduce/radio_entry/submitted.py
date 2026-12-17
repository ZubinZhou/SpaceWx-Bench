"""Standalone D6 predictor. Standard library only. No benchmark imports.

Usage: python -IBS submitted.py INPUT OUTPUT [--fit-level]
This file reads just task.json, train.csv and test.csv from one arm.
"""
import argparse
import csv
from datetime import datetime, timedelta
from hashlib import sha256
import json
from math import fsum,sqrt
from pathlib import Path

KEY = ("target_utc","lead","decision_utc")
HISTORY = ("lag1","lag2","lag3","lag4","lag5","lag6","lag7","rot27","rot54")


def require(ok,why):
    if not ok:
        raise ValueError(why)


def table(folder,metadata,train):
    part = "train" if train else "test"
    path = folder/(part+".csv")
    require(sha256(path.read_bytes()).hexdigest()==metadata[part],"Data version")
    with path.open(encoding="ascii",newline="") as f:
        records=list(csv.DictReader(f,strict=True))
    require(records and metadata["arm"] in ("base","plus"),"Arm")
    h=int(records[0]["lead"])
    fields = HISTORY+(("old1","old2") if metadata["older"] else ())
    allowed = set(KEY)|{"x","pair","latest_release"}|set(fields)|{s+"_absent" for s in fields}
    if train:
        allowed |= {"label_release","observed"}
    if metadata["arm"]=="plus":
        allowed.add("step")
    dates = set()
    for r in records:
        require(set(r)==allowed and int(r["lead"])==h,"Unexpected fields or lead")
        issue = r["decision_utc"]
        target = r["target_utc"]
        require(r["latest_release"]<=issue<target and target not in dates,"Late or duplicate key")
        require(datetime.fromisoformat(target)-datetime.fromisoformat(issue)==timedelta(hours=h),"Lead")
        if train:
            require(target<r["label_release"]<metadata["cutoff"] and r["pair"]=="1","Training release")
        else:
            require(metadata["cutoff"]<issue,"Test cutoff")
        dates.add(target)
    return records,h


def dot(a,b):
    return fsum(x*y for x,y in zip(a,b,strict=True))


def ridge(columns,changes):
    # Solve (Z'Z + 10 I) b = Z'y with scalar Cholesky. The centered intercept
    # is already handled outside this function. The penalty makes the system positive definite.
    n=len(columns)
    lower=[[0.]*n for _ in columns]
    for i in range(n):
        for j in range(i+1):
            x = dot(columns[i],columns[j])-dot(lower[i][:j],lower[j][:j])
            lower[i][j] = sqrt(x+10.) if i==j else x/lower[j][j]
    y=[]
    for i,c in enumerate(columns):
        y.append((dot(c,changes)-dot(lower[i][:i],y))/lower[i][i])
    b=[0.]*n
    for i in reversed(range(n)):
        after = fsum(lower[j][i]*b[j] for j in range(i+1,n))
        b[i]=(y[i]-after)/lower[i][i]
    return b


def train_model(train,h,meta,level):
    names=["x"] if level else []
    old = {21:("old1","old2"),45:("old1",),69:()}[h] if meta["older"] else ()
    for s in HISTORY+old:
        names.extend([s,s+"_absent"])
    if meta["arm"]=="plus":
        names.append("step")
    means,cols = [],[]
    for name in names:
        values = [int(r[name]) for r in train]
        if min(values)==max(values):
            continue
        avg = fsum(values)/len(values)
        std = sqrt(fsum((x-avg)**2 for x in values)/len(values))
        means.append((name,avg,std))
        cols.append([(x-avg)/std for x in values])
    change = [int(r["observed"])-int(r["x"]) for r in train]
    intercept = fsum(change)/len(change)
    weights = ridge(cols,[x-intercept for x in change])

    def predict(r):
        x = int(r["x"])
        if r["pair"]=="0":
            return x
        z = [(int(r[name])-avg)/std for name,avg,std in means]
        return x+intercept+dot(z,weights)
    return predict


def submit(folder,out,level):
    meta=json.loads((folder/"task.json").read_bytes())
    train,h=table(folder,meta,True)
    predict=train_model(train,h,meta,level)
    test,lead=table(folder,meta,False)
    require(lead==h,"Different target")
    out.parent.mkdir(parents=True,exist_ok=True)
    with out.open("x",encoding="ascii",newline="") as f:
        writer=csv.writer(f,lineterminator="\n")
        writer.writerow((*KEY,"as_of_utc","prediction"))
        for r in test:
            writer.writerow((*(r[k] for k in KEY),r["latest_release"],format(predict(r),".12f")))


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("input",type=Path)
    p.add_argument("output",type=Path)
    p.add_argument("--fit-level",action="store_true")
    a=p.parse_args()
    submit(a.input,a.output,a.fit_level)
