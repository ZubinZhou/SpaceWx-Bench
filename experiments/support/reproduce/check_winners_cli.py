"""Check the public multi-entry interface and one-dimensional analytic oracles."""
import argparse
import csv
import json
from itertools import combinations
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"benchmark"))
from possible_winners import analyze,from_csv


def check(ok,reason):
    if not ok:
        raise AssertionError(reason)


def tiny():
    toy = from_csv(ROOT/"examples/shared-verification/three-services.csv",[0.,1.])
    first = toy["policies"][0]
    check(first["contenders"]==["L","H","C"] and first["possible"]==["L","H"]
          and first["entries"]["C"]["upper"]==-.15625,"A contender that cannot win")
    check(first["min_regret"]==["C"],"Regret is distinct from first place")
    check({tuple(x["winners"]) for x in toy["joint"] if x["feasible"]=="no"}
          =={("L","H"),("H","L")},"Impossible cross-policy switches")
    p = np.array([[[0.,1.],[0.,1.]],[[1.,0.],[1.,0.]]])
    def repeated(ids, y=(np.nan,np.nan), w=(1,1)):
        return analyze(["X","Y"],p,y,w,[0,1],ids)
    tie = repeated(["x","x"])
    check(tie["policies"][0]["possible"]==[] and tie["policies"][0]["top_tie"]==["X","Y"]
          and not tie["joint"],"A repeated target must cancel")
    check(repeated(["x","y"])["policies"][0]["possible"]==["X","Y"],"Independent targets")
    edge = repeated([1,2],w=[1,0])
    check(edge["policies"][0]["possible"]==["X","Y"],"Zero weight")
    clipped = repeated([1,2],y=[-2,3])
    check(clipped["policies"][1]["guaranteed"]==["X"],"Do not clip observed outcomes")
    for bad in (lambda:repeated(["x","x"],[0,1]),lambda:repeated(["x","x"],[0,np.nan]),
                lambda:repeated(["x",""]),lambda:repeated([0,1],w=[0,0]),
                lambda:repeated([0,1],w=[1,-1]),lambda:repeated([0,1],y=[0,np.inf]),
                lambda:analyze(["X","X"],p,[0,0],[1,1],[0,1]),
                lambda:analyze(["X","Y"],p,[0,0],[1,1],[1,0])):
        try:
            bad()
        except ValueError:
            continue
        raise AssertionError("Invalid input accepted")


def one_unknown():
    # All pairwise loss differences are lines in this one hidden value.
    # Enumerating their intersections and the intervening open intervals
    # recovers all possible first places without optimization.
    rng = np.random.default_rng(90211)
    for n in range(2,6):
        names = list("ABCDE"[:n])
        for _ in range(12):
            p = rng.normal(size=(5,2,n))
            y = np.array([np.nan,np.nan,*rng.normal(size=3)])
            w = rng.integers(1,10,size=5)
            report = analyze(names,p,y,w,[-1,1],["x","x","y","z","a"])
            def loss(s):
                values = np.where(np.isnan(y),s,y)
                return np.average((p-values[:,None,None])**2,weights=w,axis=0)
            ends = [loss(-1),loss(1)]
            knots = {-1.,1.}
            for j in range(2):
                for a,b in combinations(range(n),2):
                    u,v = [l[j,a]-l[j,b] for l in ends]
                    if u*v<0:
                        knots.add((u+v)/(u-v))
            order = sorted(knots)
            joint = set()
            for l,r in zip(order,order[1:]):
                winners = loss(.5*(l+r)).argmin(axis=1)
                joint.add(tuple(names[i] for i in winners))
            computed = {tuple(r["winners"]) for r in report["joint"] if r["feasible"]=="yes"}
            check(joint==computed,"Exhaustive intersection check")
            for j,policy in enumerate(report["policies"]):
                check(set(policy["possible"])=={t[j] for t in joint},"Single-policy projection")
                regret = np.maximum(*(a[j]-a[j].min() for a in ends))
                np.testing.assert_allclose(regret,[policy["entries"][k]["worst_regret"] for k in names],
                                           atol=1.e-9,rtol=0.)


def examples(run):
    cal = run/"calendar"
    inp = cal/"input-grid"
    wind = inp/"d1"
    dst = cal/"dst-grid/examples"
    ridge = run/"dst-ridge/ridge.csv"
    with TemporaryDirectory() as tmp:
        i = 0
        def call(task,items,extra=(),bad=False):
            nonlocal i
            i += 1
            path = Path(tmp)/f"entry{i}.json"
            cmd = [sys.executable,"-B",ROOT/"reproduce/run_calendar.py","winners","--run",cal,
                   "--task",task,"--out",path,*extra]
            for k,p in items:
                cmd.extend(["--entry",k,p])
            proc = subprocess.run(cmd,capture_output=True,text=True)
            if bad:
                check(proc.returncode!=0 and not path.exists(),"Expected refusal")
                return
            check(proc.returncode==0,proc.stderr[-900:])
            return json.loads(path.read_bytes())
        with (run/"transfer/winners.csv").open(newline="",encoding="utf8") as f:
            rows = list(csv.DictReader(f))
        for m,task in (("psp","solo-to-psp-grid"),("solo","psp-to-solo-grid")):
            items = list(zip("RSM",[inp/"d3"/(m+"-relaxed_ar_kms.csv"),inp/"d3"/(m+"-ar_kms.csv"),
                                    run/"study"/(m+"-median12.csv")]))
            result = call(task,items)
            extended = call(task,items,["--near-first"])
            costs = {}
            for pair in extended["ranking"]["joint"]:
                costs["".join(pair["winners"])] = pair.pop("near_first")
                lo,hi = costs["".join(pair["winners"])]["minimum_rmse_excess_bounds"]
                check(0 <= lo <= hi and (pair["feasible"] != "yes" or hi < 1.e-7), "Pair tolerance")
            check(extended == result, "Optional cost changed the underlying comparison")
            if m == "psp":
                low,high = costs["SS"]["minimum_rmse_excess_bounds"]
                check(.228 < low <= high < .234, "PSP joint first place tolerance")
            for key,policy in zip(result["fallbacks"],result["ranking"]["policies"]):
                sub = "constant" if key=="fixed-400" else "last"
                row, = [x for x in rows if x["panel"]==m and x["policy"]==sub and x["low"]=="125"
                        and x["phase"]=="00"]
                check("".join(policy["possible"])==row["possible"],"Published winners")
                for name,v in policy["entries"].items():
                    check(abs(v["worst_regret"]-float(row["regret_"+name]))<1.e-6,"Published regret")
        d1 = [("filled",wind/"filled.csv"),("strict",wind/"strict.csv"),("field",run/"study/wind-field24.csv")]
        result = call("wind-field-grid",d1,["--wind-cap","25"])
        check(result["common"]==491 and result["ranking"]["unknown_targets"]==21,"Wind masks")
        extra = call("wind-field-grid",d1,["--wind-cap","25","--near-first"])
        check(all("near_first" in v for v in extra["ranking"]["joint"]), "Missing Wind costs")
        call("wind-field-grid",d1,bad=True)
        call("wind-field-grid",d1[:1],["--wind-cap","25"],True)
        call("wind-field-grid",d1+[d1[0]],["--wind-cap","25"],True)
        d2 = [("native",dst/"native_tree.csv"),("strict",dst/"strict_tree.csv"),("ridge",ridge)]
        single = call("dst-grid",d2)
        check(single["fallbacks"]==["persistence"] and single["common"]==8055 and
              single["ranking"]["policies"][0]["guaranteed"]==["native"],"Complete Dst task")
        both = call("dst-grid",d2,["--alternate",ridge])
        check(len(both["ranking"]["joint"])==1 and both["ranking"]["limits"] is None,"Alternative rule")
        call("dst-grid",d2,["--near-first"],True)
        cost = call("dst-grid",d2,["--alternate",ridge,"--near-first"])
        check(cost["ranking"]["joint"][0]["near_first"]["minimum_rmse_excess_bounds"] == [0.,0.],
              "Complete Dst data")
        call("dst-grid",d2,["--alternate",dst/"strict_tree.csv"],True)
        call("dst-grid",d2,["--wind-cap","5"],True)
        return i


if __name__=="__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--run",type=Path,help="Omit for the offline, data-free test")
    p.add_argument("--out",type=Path)
    args = p.parse_args()
    tiny()
    one_unknown()
    receipt = dict(status="passed",intersection_problems=48,invalid_inputs_rejected=8,
                   calendar_cli_runs=examples(args.run) if args.run else 0)
    if args.out:
        with args.out.open("x",encoding="utf8",newline="\n") as f:
            json.dump(receipt,f,indent=2)
            f.write("\n")
    print(receipt)
