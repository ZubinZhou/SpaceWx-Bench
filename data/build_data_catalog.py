"""Build compact study-forecast tables from the core release without observation caches."""
import argparse, csv, gzip, hashlib, io, json
from collections import Counter
from pathlib import Path

def read(path):
    with path.open(encoding="utf8",newline="") as handle:
        return list(csv.DictReader(handle))

def save_csv(path, header, rows):
    data = io.StringIO(newline="")
    writer = csv.writer(data,lineterminator="\n")
    writer.writerow(header)
    writer.writerows(rows)
    with path.open("xb") as raw:
        with gzip.GzipFile(fileobj=raw,mode="wb",filename="",mtime=0) as dest:
            dest.write(data.getvalue().encode("utf8"))

def build(core,out):
    out.mkdir(parents=True,exist_ok=True)
    forecasts = []
    origins = []
    for task in ("c1","c2","c5-solo","c5-psp"):
        roster = read(core/"origins"/(task+".csv"))
        units = "km/s" if task.startswith("c5") else "nT"
        origins.extend((task,r["issue_utc"],r["target_utc"],units) for r in roster)
    registry = json.loads((core/"r2/predictions/prediction_manifest.json").read_bytes())
    for task in ("c1","c2"):
        for name,details in registry["tasks"][task]["methods"].items():
            file=core/"r2"/details["path"]
            if hashlib.sha256(file.read_bytes()).hexdigest()!=details["sha256"]:
                raise ValueError(file)
            forecasts.extend((task,name,r["issue_utc"],r["target_utc"],r["prediction_nt"],"nT")
                             for r in read(file))
    for group,methods in (("small",("forest","hgb","gru")),("bolt",("bolt",)),("chronos2",("chronos2",))):
        for r in read(core/"c5/results"/(group+".csv")):
            task = "c5-"+r["mission"]
            clocks = [r[k].replace("+00:00","Z") for k in ("issue","target")]
            forecasts.extend((task,name,*clocks,r[name],"km/s") for name in methods)
    legal={(t,i,a) for t,i,a,_ in origins}
    keys={(t,m,i) for t,m,i,_,_,_ in forecasts}
    if len(legal)!=len(origins) or len(keys)!=len(forecasts) or any((t,i,a) not in legal for t,_,i,a,_,_ in forecasts):
        raise ValueError("Forecasts or rosters contain duplicate or unregistered keys")
    save_csv(out/"origins.csv.gz",["task","issue_utc","target_utc","unit"],sorted(origins))
    save_csv(out/"forecasts.csv.gz",["task","method","issue_utc","target_utc","prediction","unit"],sorted(forecasts))
    totals=Counter((t,m) for t,m,*_ in forecasts)
    report=dict(issues=len(origins),forecast_rows=len(forecasts),
                per_task_method=[dict(task=t,method=m,count=n) for (t,m),n in sorted(totals.items())])
    with (out/"counts.json").open("x",encoding="utf8") as f:
        json.dump(report,f,indent=2)
        f.write("\n")
if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--core",type=Path,required=True)
    p.add_argument("--out",type=Path,required=True)
    args=p.parse_args()
    build(args.core,args.out)
