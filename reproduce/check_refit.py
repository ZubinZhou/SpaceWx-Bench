"""Audit the released receipts for the two D2 update streams, using the standard library."""
from argparse import ArgumentParser
from hashlib import sha256
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent


def sha(f):
    return sha256(f.read_bytes()).hexdigest()


def obj(file):
    return json.loads(file.read_bytes())


def need(ok,label):
    if not ok:
        raise ValueError(label)


def audit(public,base):
    files = public/"increment/retrain"
    x,m,z,c,e,t = [obj(files/(k+".json")) for k in
                    ("access","config","sealed","recheck","edition","forecasts")]
    sources = obj(base/"refresh/years.json")
    need(len(sources)==64 and sha(base/"refresh/years.json")==c["input_manifest"]==x["manifest"]==m["sources"]
         and sha(base/"refresh/cache.py")==x["provider"] and sha(base/"refresh/data/panel/clocks.json")
         ==c["calendar"]==m["calendar"],"Sources")
    need(sha(HERE/"refit_sources.py")==x["script"] and sha(HERE/"refit_coverage.py")==m["code"]==c["script"]
         and sha(HERE/"coverage-check.md")==m["plan"]==c["scope"]==x["scope"]
         and sha(HERE/"compare_refit.py")==t["script"],"Programs")
    need(sha(HERE/"check_edition.py")==e["tool"] and sha(base/"continuity/cache.py")==e["cache"] and
         sha(base/"continuity/version.json")==e["manifest"],"Retrieval code")
    version = obj(base/"continuity/version.json")
    need(x["fetch"] and x["matched"]==len(x["files"])==64 and not x["missing"] and
         e["status"]=="locked_prefix_verified" and e["bytes"]==2149056 and e["hours"]==6552 and
         e["url"]==version["url"] and e["sha256"]==sources["2026"]==version["prefix_sha256"] and
         e["provider_timestamp_required"]==version["last_modified"],"Pinned edition")
    hours=0
    for y in range(1963,2027):
        sub = y==2026
        key = "omni2_2026_Jan-Sep.dat" if sub else f"omni2_{y}.dat"
        row = x["files"][key]
        n = (273 if sub else 365+int(y%4==0))*24
        need(row["sha256"]==sources[str(y)] and row["source"]==("cache" if sub else "provider") and
             row["status"]=="matched" and row["hours"]==n and row["bytes"]==n*328,key)
        hours+=n
    need(x["hours"]==hours and x["bytes"]==328*hours and m["last"]==c["through"]==x["through"]==2026,"Coverage")
    need(sha(files/"config.json")==z["config"] and sha(files/"sealed.json")==c["seal"]==t["seal"]
         and set(t["annual"])==set(z["annual"])==set(map(str,range(1975,2027))),"Training seals")
    clocks = obj(base/"refresh/data/panel/clocks.json")
    for k,rec in t["annual"].items():
        r = clocks[k]
        need(r["n_test"]==rec["test"],k)
        status = dict(config=z["config"],year=int(k),fit=r["n_fit"],test=r["n_test"],prediction=rec["refit"],
                      training_release=r["train_release"],cutoff=r["cut"])
        signature = sha256((json.dumps(status,indent=2,sort_keys=True)+"\n").encode("ascii")).hexdigest()
        need(signature==z["annual"][k],"Annual prediction "+k)
    need(c["exact_counts"] and c["coverage_counts"]==416 and c["event_counts"]==832 and
         c["fits"]==416 and c["forecasts"]==1199680 and c["targets"]==149960 and c["numerical"],"Scope")
    need(set(c["comparisons"])=={"Dst","Kp","entry","occupancy","tree","wind","vector"},"Checks")
    for key,r in c["comparisons"].items():
        tol = 1.e-6 if key in ("Dst","Kp") else 1.e-8
        need(0<=r["max_error"]<=r["tolerance"]==tol and (r["actual"]==r["reference"])==r["data_equal"] and
             0<=r["changed"]<=r["cells"],key)
    cells = sum(c["comparisons"][k]["cells_full_years"] for k in ("tree","wind","vector"))
    need(cells==325584 and t["all"]["n"]==1199680 and t["through_2025"]["n"]==1182400
         and t["all"]["maximum"]<=1e-8 and t["sources"]==sha(base/"refresh/data/panel/seals.json"),
         "Prediction agreement")
    need(t["all"]["maximum"]==max(k["maximum"] for k in t["columns"].values())==
         max(k["maximum"] for k in t["annual"].values()) and t["all"]["changed"]==
         sum(k["changed"] for k in t["annual"].values())==sum(k["changed"] for k in t["columns"].values()),
         "Forecast comparison")
    print("Receipts agree. Hours",hours,"annual seals",len(t["annual"]),"fits",c["fits"],
          "forecasts",t["all"]["n"],"maximum absolute error",t["all"]["maximum"])


if __name__=="__main__":
    p=ArgumentParser(description=__doc__)
    p.add_argument("companions",type=Path)
    p.add_argument("--experiments",type=Path,default=HERE.parent/"experiments")
    a=p.parse_args()
    audit(a.companions,a.experiments)
