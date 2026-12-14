"""Connect every annual prediction hash from the two raw-file refits."""
from argparse import ArgumentParser
from hashlib import sha256
import json
from pathlib import Path

HERE=Path(__file__).resolve().parent


def require(x,key):
    if not x:
        raise ValueError(key)


def obj(p):
    return json.loads(p.read_bytes())


def sha(p):
    return sha256(p.read_bytes()).hexdigest()


def audit(companions,experiments):
    full=companions/"increment/retrain"
    reduced=full/"through-2025"
    config=obj(reduced/"config.json")
    reports=obj(reduced/"through-score.json")
    earlier=obj(reduced/"through-access.json")
    locked=obj(reduced/"sealed.json")
    portable=obj(full/"forecasts.json")
    provider=obj(full/"access.json")
    years=obj(experiments/"refresh/years.json")
    clocks=experiments/"refresh/data/panel/clocks.json"
    reference=obj(clocks)
    require(config==dict(obj(full/"config.json"),last=2025) and
            config["calendar"]==sha(clocks)==reports["calendar"] and
            config["plan"]==sha(HERE/"coverage-check.md")==earlier["scope"]==reports["scope"] and
            config["code"]==sha(HERE/"refit_coverage.py")==reports["script"] and
            sha(HERE/"refit_sources.py")==earlier["script"] and
            sha(experiments/"refresh/cache.py")==earlier["provider"] and
            config["sources"]==sha(experiments/"refresh/years.json")==reports["input_manifest"]
            ==earlier["manifest"],"Programs, schedule and input list")
    require(reports["through"]==earlier["through"]==2025 and
            earlier["matched"]==len(earlier["files"])==63 and not earlier["fetch"] and
            not earlier["missing"] and earlier["hours"]==552264 and
            earlier["bytes"]==181142592,"Complete years only")
    for y in range(1963,2026):
        name=f"omni2_{y}.dat"
        record=earlier["files"][name]
        require(record==dict(provider["files"][name],source="cache") and
                record["sha256"]==years[str(y)] and record["status"]=="matched" and
                record["hours"]==24*(365+int(y%4==0)) and
                record["bytes"]==record["hours"]*328,name)
    require(sha(reduced/"sealed.json")==reports["seal"] and
            sha(reduced/"config.json")==locked["config"] and
            sha(full/"sealed.json")==portable["seal"],"Run seals")
    seals=obj(full/"sealed.json")
    require(set(locked["annual"])==set(map(str,range(1975,2026))) and
            len(seals["annual"])==52,"Test years")
    total=0
    for year in locked["annual"]:
        info=reference[year]
        size=info["n_test"]
        require(portable["annual"][year]["test"]==size,year)
        # The run identifiers differ. Check the SAME prediction identity against
        # each original seal using that run's own configuration digest.
        for run in (locked,seals):
            rec=dict(config=run["config"],year=int(year),fit=info["n_fit"],test=size,
                     prediction=portable["annual"][year]["refit"],
                     training_release=info["train_release"],cutoff=info["cut"])
            encoded=(json.dumps(rec,indent=2,sort_keys=True)+"\n").encode("ascii")
            require(sha256(encoded).hexdigest()==run["annual"][year],"Prediction "+year)
        total+=size
    require(reports["targets"]==total==147800 and reports["forecasts"]==8*total and
            reports["fits"]==reports["coverage_counts"]==408 and reports["event_counts"]==816 and
            reports["exact_counts"] and reports["numerical"],"Result counts")
    panel=reports["comparisons"]
    require(set(panel)=={"Dst","Kp","entry","occupancy","wind","vector","tree"},"Output groups")
    raw=aux=changed=0
    for k,r in panel.items():
        require(r["cells"]==r["cells_full_years"] and
                0<=r["max_error"]<=r["tolerance"]==(1e-6 if k in ("Dst","Kp") else 1e-8) and
                0<=r["changed"]<=r["cells"] and (r["actual"]==r["reference"])==r["data_equal"],k)
        if k in ("tree","vector","wind"):
            aux+=r["cells"]
            changed+=r["changed"]
        else:
            require(r["data_equal"] and r["max_error"]==r["changed"]==0,k)
            raw+=r["cells"]
    require(raw==3264 and aux==325584 and changed==36856,"Joint totals")
    print("Matched 51 prediction hashes.",total,"targets.",raw,"exact loss sums.",
          changed,"of",aux,"auxiliary cells differ within tolerance.")


if __name__=="__main__":
    p=ArgumentParser(description=__doc__)
    p.add_argument("companions",type=Path)
    p.add_argument("--experiments",type=Path,default=HERE.parent/"experiments")
    a=p.parse_args()
    audit(a.companions,a.experiments)
