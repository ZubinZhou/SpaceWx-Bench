"""Recompute the calendar checks and verify the released numerical controls."""
import argparse
import csv
import json
import subprocess
import sys
from pathlib import Path
from radio import EXP, write, np, main as radio, stats

HERE=EXP/"validation"
BASE=HERE/"results"


def rows(f):
    with f.open(encoding="utf8",newline="") as h:
        return list(csv.DictReader(h))


def require(cond,message):
    if not cond:
        raise ValueError(message)


def check_scalar(path):
    refs=rows(EXP/"resource/tests/cut.csv")
    for r in rows(path):
        if r["model"] in ("classic","rule"):
            prior,=[x for x in refs if x["panel"]==r["panel"] and x["after"]=="all"]
            k="matched" if r["model"]=="classic" else "rule"
            require(abs(float(r["loss"])-float(prior[k]))<1e-8,"Scalar reference mismatch")


def paired(root):
    selected=[]
    for table,name in [("radio/radio_checks.csv","ridge_attenuation"),("events/flare.csv","edited_event")]:
        r,=[r for r in rows(root/table) if r["contrast"]==name and r["lag"]=="27"]
        selected.append(r)
    selected.sort(key=lambda r:float(r["p"]))
    adjusted=0
    for i,r in enumerate(selected):
        adjusted=max(adjusted,min(1,(len(selected)-i)*float(r["p"])))
        r["holm_two"]=adjusted
    write(root/"contrasts.csv",selected)


def verify(root,nonlinear):
    def compare(f):
        ref=rows(BASE/f.name)
        if not nonlinear and f.name.startswith("radio"):
            ref=[x for x in ref if (x.get("model","ridge")=="ridge" and
                                   not x.get("contrast","").startswith(("mlp","hist")))]
        new=rows(f)
        require(len(ref)==len(new)>0,f.name)
        for x,y in zip(ref,new):
            require(x.keys()==y.keys(),f.name)
            for k in x:
                if x[k]!=y[k]:
                    require(np.isclose(float(x[k]),float(y[k]),rtol=1e-6,atol=1e-8),str((f,k,x[k],y[k])))
    for folder in ["radio","events"]:
        for f in (root/folder).glob("*.csv"):
            compare(f)
    compare(root/"contrasts.csv")
    check_scalar(BASE/"scalar.csv")
    # Independent calculation of the Bartlett variance with a small, gapped example.
    idx=np.array([0,1,7,8,9,60])
    x=np.array([2.,1.,3.,4.,5.,8.])
    for r in stats("test",idx,x):
        weights=np.maximum(1-abs(idx[:,None]-idx)/(1+r["lag"]),0)
        e=x-x.mean()
        require(np.isclose(r["se"]**2,e@weights@e/len(e)**2),"Bartlett identity")
    print("Verified two paired contrasts, 12 protocols, event replays, scalar references and D6 controls.")


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out",type=Path,required=True)
    parser.add_argument("--nonlinear",action="store_true",help="Also refit histogram boosting and MLP with scikit-learn")
    args=parser.parse_args()
    out=args.out.resolve()
    if out.exists() or not __debug__:
        parser.error("Use a new output path and run without Python optimization flags")
    out.mkdir(parents=True)
    subprocess.run([sys.executable,"-B",HERE/"metadata.py"],check=True)
    subprocess.run([sys.executable,"-B",HERE/"events.py",out/"events"],check=True)
    radio(out/"radio",args.nonlinear)
    paired(out)
    verify(out,args.nonlinear)
    print("Read",out/"contrasts.csv")
