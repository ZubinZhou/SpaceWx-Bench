"""Validate acquisition priorities offline, with optional real calendar examples."""
import argparse
import csv
from itertools import combinations
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"benchmark"))
from review_priority import priorities


def check(ok,why):
    if not ok:
        raise AssertionError(why)


def invalid():
    def call(p=(((1.,2.),),((2.,3.),)),w=(.5,.5),mask=(True,False),ids=("a","b"),
             metric="mae",box=None,k=1):
        return priorities(p,w,mask,ids,metric,box,k)
    errors = (dict(p=[[1.,2.]]),dict(p=[[[1.,np.inf]],[[2.,3.]]]),dict(w=[1.2,-.2]),
              dict(mask=(1,0)),dict(mask=(True,)),dict(ids=("a","a")),dict(ids=(" ","b")),
              dict(ids="ab"),dict(k=True),dict(k=-1),dict(k=1.5),dict(metric="mse"),
              dict(metric="mse",box=[1,0]),dict(metric="mse",box=[1,np.inf]),
              dict(box=[0,1]),dict(w=[.5,.6]),dict(metric="rmse"))
    for kwargs in errors:
        try:
            call(**kwargs)
        except ValueError:
            continue
        raise AssertionError("Invalid case accepted "+repr(kwargs))
    check(not call(k=0)["order"] and not call(mask=[False,False])["order"], "Empty review")
    check(call(ids=("z","b"),mask=(True,True))["order"][0]["target"]=="b","Tie order")
    return len(errors)


def repeat():
    # One shared target cancels the MSE slope. MAE can peak at an interior knot.
    v = np.array([[[0.,1.]],[[2.,1.]]])
    def widths(p):
        return [priorities(p,[.5,.5],[True]*2,["x"]*2,k,box,1)["initial_width"]
                for k,box in (("mse",[0,2]),("mae",None))]
    check(widths(v)==[0.,1.],"Shared MAE knot")
    check(widths(np.array([[[0.,1.]],[[1.,0.]]]))==[0.,0.],"Shared cancellation")
    rng = np.random.default_rng(67502)
    count = 0
    for models in range(2,6):
        for _ in range(8):
            p = rng.normal(size=(7,2,models))
            w = rng.integers(1,6,size=7).astype(float)
            w[2] = 0.
            w /= w.sum()
            ids = np.array(list("abbcdde"))
            mask = ids!="c"
            for metric,box in (("mse",(-1.,4.)),("mae",None)):
                # Substitute every endpoint or MAE knot for the whole group,
                # then enumerate all one- and two-target budgets.
                literal = {}
                for name in sorted(set(ids[mask])):
                    use = ids == name
                    x,b = p[use],w[use]
                    outcomes = np.ravel(x) if box is None else box
                    delta = x[None]-np.array(outcomes)[:,None,None,None]
                    err = delta**2 if box else np.abs(delta)
                    risk = (err*b[None,:,None,None]).sum(axis=1)
                    literal[name] = sum(float(np.ptp(risk[:,:,i]-risk[:,:,j],axis=0).sum())
                                        for i,j in combinations(range(models),2))
                for k in (1,2):
                    best = max(sum(literal[q] for q in s) for s in combinations(literal,k))
                    result = priorities(p,w,mask,ids,metric,box,k)
                    chosen = [item["target"] for item in result["order"]]
                    check(len(set(chosen))==k and set(chosen)<=set(literal),"Target uniqueness")
                    np.testing.assert_allclose([result["removed_width"],sum(literal[q] for q in chosen),
                                               result["initial_width"]],[best,best,sum(literal.values())],
                                               rtol=1.e-12,atol=1.e-12)
                    count += 1
    return count


def calendars(run):
    cal = run/"calendar"
    root = cal/"input-grid"
    wind = root/"d1"
    dst = cal/"dst-grid/examples"
    with (run/"review/natural.csv").open(encoding="utf8",newline="") as f:
        expected = {r["panel"]:r for r in csv.DictReader(f) if r["phase"]=="00"}
    with TemporaryDirectory() as temp:
        calls = 0
        def board(task, files, k, extra=(), invalid=False):
            nonlocal calls
            calls += 1
            path = Path(temp)/f"test{calls}.json"
            args = [sys.executable,"-B",ROOT/"reproduce/run_calendar.py","winners",
                    "--task",task,"--run",cal,"--out",path,"--review-hours",str(k),*extra]
            for i,v in enumerate(files):
                args.extend(["--entry",str(i),v])
            proc = subprocess.run(args,capture_output=True,text=True)
            if invalid:
                check(proc.returncode!=0 and not path.exists(), "Expected rejected example")
                return
            check(proc.returncode==0,proc.stderr[-700:])
            return json.loads(path.read_bytes())["review"]
        for m,name in (("psp","solo-to-psp-grid"),("solo","psp-to-solo-grid")):
            files = [root/"d3"/(m+"-relaxed_ar_kms.csv"),root/"d3"/(m+"-ar_kms.csv"),
                     run/"study"/(m+"-median12.csv")]
            for k,label in ((1,"one"),(5,"five")):
                decision = board(name,files,k)
                for metric,detail in decision.items():
                    record = expected[m]
                    check(detail["targets"]==int(record["unknown"]) and
                          detail["informative"]==int(record["informative"]),"Calendar count")
                    np.testing.assert_allclose([detail["removed_fraction"],detail["initial_width"]],
                        [float(record[label+"_fraction"]),float(record[metric+"_width"])],
                        rtol=1.e-10,atol=1.e-11)
        wind_files = [wind/"filled.csv",wind/"strict.csv",run/"study/wind-field24.csv"]
        alt = ["--wind-cap","25"]
        report = board("wind-field-grid",wind_files,3,alt)
        check(all(v["targets"]==21 and len(v["order"])==3 for v in report.values()), "Wind")
        board("wind-field-grid",wind_files,-1,alt,True)
        board("wind-field-grid",wind_files,1,invalid=True)
        files = [dst/"native_tree.csv",dst/"strict_tree.csv",run/"dst-ridge/ridge.csv"]
        complete = board("dst-grid",files,3)
        check(all(not v["order"] and v["targets"]==0 and v["removed_fraction"] is None
                  for v in complete.values()),"Full Dst")
        return calls


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--run",type=Path,help="Omit to run without data")
    p.add_argument("--out",type=Path)
    args = p.parse_args()
    report = dict(status="passed", bad_inputs=invalid(),enumerated_budgets=repeat(),
                  calendar_calls=calendars(args.run) if args.run else 0)
    if args.out:
        with args.out.open("x",encoding="utf8",newline="\n") as f:
            f.write(json.dumps(report,indent=2)+"\n")
    print(report)
