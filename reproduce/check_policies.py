"""Test the public CLI, joint signs, repeated physical targets and numerical edge cases."""
import argparse
import csv
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

import numpy as np
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"benchmark"))
from joint_bounds import joint_mse, from_csv, identify, nonnegative_outcomes


def require(ok,msg):
    if not ok:
        raise ValueError(msg)


def cases():
    example = from_csv(ROOT/"examples/shared-verification/example.csv",(125,1000))
    require(example["excluded"]==["BB"] and example["margins"]["BB"]==-2500.,"Example")
    x,y = [[0.,0.]],[[1.,1.]]
    missing = [float("nan")]
    identical = joint_mse(x,x,missing,[1],(0,1))
    require(identical["feasible"]==[] and identical["winners"]==["tie","tie"],"Tied services")
    equal = joint_mse(x,y,missing,[1],(0,1))
    require(equal["excluded"]==["AB","BA"] and equal["feasible"]==["AA","BB"],"Same unknown")
    opposite = joint_mse([[0.,1.]],[[1.,0.]],missing,[1],(0,1))
    require(opposite["excluded"]==["AA","BB"],"Opposite slopes")
    repeated = joint_mse(x+y,y+x,missing*2,[1,1],(0,1),["x","x"])
    require(repeated==identical,"Repeated targets must share the outcome")
    cancelled = joint_mse(x+y,y+x,missing*2,[1,1],(0,1),["x","z"])
    require(cancelled["feasible"]==["AA","BB"],"Separate targets are free")
    edge = joint_mse(x,y,missing,[1],(.5,1.))
    require(edge["tie_possible"]==[True,True] and edge["feasible"]==["BB"]
            and edge["winners"]==["unresolved","unresolved"],"Strict winner versus tie")
    obs = joint_mse(x,y,[3.],[1],(0.,1.))
    require(obs["bounds"]==[[5.,5.],[5.,5.]],"A known outcome must not be clipped")
    zero = joint_mse(x+y,y+x,[3.,float("nan")],[1,0],(0.,1.))
    require(zero==obs,"Zero weight")
    fixed = joint_mse(x,y,missing,[1],(3.,3.))
    require(fixed==obs,"Singleton support")
    tied = identify([1e-10,2e-10],np.empty((0,2)))
    require(tied["feasible"]==[] and tied["winners"]==["tie","tie"],"Tolerance")
    free = nonnegative_outcomes([0.],[10.],missing,[1.],cap=10.)
    require(free["first_tie_cap"]==5. and free["uncapped"]=="unresolved"
            and free["bounds"]==[-100.,100.],"Upper cap")
    certain = nonnegative_outcomes([0.],[-1.],missing,[1.])
    require(certain["first_tie_cap"] is None and certain["uncapped"]=="A","No finite cap")
    zero = nonnegative_outcomes([0.,2.],[2.,0.],missing*2,[1.,1.],target_ids=["x","x"])
    require(zero["first_tie_cap"]==0. and zero["uncapped"]=="tie","Shared target cap")
    invalid = [(x,y,missing,[-1],(0,1)),(x,y,missing,[0],(0,1)),(x,y,missing,[1],(1,0)),
               (x,y,missing,[1],(0,np.inf)),(x,y,missing,[1],(0,1),[""]),
               (x,y,missing,[1],(0,1),[]),(x,y,[np.inf],[1],(0,1)),(x,y,[],[1],(0,1)),
               (x,[[np.nan,1.]],missing,[1],(0,1)),(x,y,[.2],[np.inf],(0,1)),
               (x+y,y+x,[1.,2.],[1,1],(0,1),["x","x"]),
               (x+y,y+x,[1.,np.nan],[1,1],(0,1),["x","x"])]
    for values in invalid:
        try:
            joint_mse(*values)
        except ValueError:
            continue
        raise AssertionError("Invalid service arguments accepted")
    return dict(edge_cases=14,invalid_rejected=len(invalid))


def verify(run):
    stats = cases()
    check = json.loads((run/"transfer/joint.json").read_bytes())
    lookup = {(r["panel"],r["contrast"]):r for r in check if r["phase"]=="00"}
    reports = json.loads((run/"study/comparisons.json").read_bytes())
    cal = run/"calendar"
    count = 0
    with TemporaryDirectory() as tmp:
        folder = Path(tmp)
        def evaluate(task,a,b,*extra):
            nonlocal count
            count += 1
            out = folder/(str(count)+".json")
            cmd = [sys.executable,"-B",ROOT/"reproduce/run_calendar.py","policies","--task",task,
                   "--run",cal,"--a",a,"--b",b,"--out",out,*extra]
            subprocess.run(cmd,check=True)
            return json.loads(out.read_bytes())
        for task,mission in [("psp-to-solo-grid","solo"),("solo-to-psp-grid","psp")]:
            d3 = cal/"input-grid/d3"
            strict = d3/(mission+"-ar_kms.csv")
            soft = d3/(mission+"-relaxed_ar_kms.csv")
            med = run/"study"/(mission+"-median12.csv")
            for contrast,a,b in (("control",soft,strict),("models",strict,med)):
                rep = evaluate(task,a,b)
                ref = lookup[mission,contrast]
                result = rep["shared_verification"][0]
                require(result["first"]=="fixed-400" and result["second"]=="last-then-400",
                        "Fallback ordering")
                for key in ("winners","tie_possible","unknowns_with_effect","separate","feasible","excluded"):
                    require(result[key]==ref[key],"Public joint ranking mismatch")
                for key in ("bounds","margins"):
                    for left,right in [(result,ref)]+([(result["wider_limits"],ref["wider_limits"])]
                                                      if contrast=="control" else []):
                        a0,b0 = left[key],right[key]
                        if key=="margins":
                            a0,b0 = [a0[k] for k in sorted(a0)],[b0[k] for k in sorted(b0)]
                        np.testing.assert_allclose(a0,b0,atol=1e-7,rtol=0)
                require(rep==reports[mission+"_"+contrast],"CLI and programmatic scores differ")
            # A custom fallback must cover every time and produce three pairwise reports.
            alt = folder/(mission+"-alternate.csv")
            with (ROOT/"benchmark/origins"/(task+".csv")).open(encoding="utf8") as src, \
                 alt.open("x",encoding="utf8",newline="") as dst:
                table = csv.writer(dst,lineterminator="\n")
                table.writerow(["issue_utc","target_utc","prediction"])
                for row in csv.DictReader(src):
                    table.writerow([row["issue_utc"],row["target_utc"],450.])
            custom = evaluate(task,soft,strict,"--alternate",alt)
            require(len(custom["shared_verification"])==3,"Custom fallback")
        for task,target,base,alternate in [
            ("wind-field-grid","wind","input-grid/d1/strict.csv",[]),
            ("dst-grid","dst","dst-grid/examples/strict_tree.csv",["--alternate",run/"dst-ridge/ridge.csv"])]:
            r = evaluate(task,run/"median"/(task+".csv"),cal/base,*alternate)
            require(not r["shared_verification"] and r["target"]==target,"Unregistered physical support")
        with (run/"wind-history/limits.csv").open(encoding="utf8") as f:
            limits = [r for r in csv.DictReader(f) if r["era"]=="original"]
        base = cal/"input-grid/d1"
        for role,one,two in (("control",base/"filled.csv",base/"strict.csv"),
                             ("models",base/"strict.csv",run/"study/wind-field24.csv")):
            check = evaluate("wind-field-grid",one,two)
            for ref in limits:
                if ref["contrast"]!=role:
                    continue
                key = {"strong":"field-ridge","persistence":"persistence","mean":"training-mean"}[ref["fallback"]]
                val = check["policies"][key]["nonnegative_outcomes"]
                require(val["uncapped"]==ref["uncapped"],"Wind decision")
                for k in ("lower_slope","upper_slope","intercept","first_tie_cap"):
                    np.testing.assert_allclose(val[k],float(ref[k]),atol=1e-7,rtol=0)
        require(count==10,"CLI coverage")
    return dict(status="passed",cli_runs=count,**stats)


if __name__=="__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--run",required=True,type=Path)
    p.add_argument("--out",required=True,type=Path)
    args = p.parse_args()
    report = verify(args.run)
    with args.out.open("x",encoding="utf8",newline="\n") as f:
        json.dump(report,f,indent=2)
        f.write("\n")
    print(report)
