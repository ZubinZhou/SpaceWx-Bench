"""Second implementation for report_limits.py. No model or scoring imports."""
from argparse import ArgumentParser
from collections import defaultdict
import csv
from datetime import datetime, timedelta
from decimal import Decimal
from hashlib import sha256
from io import StringIO
from itertools import accumulate, product
import json
import math
from pathlib import Path
from zipfile import ZipFile

ZIP = "e596cb1de71e3d4c1177fbc6e8976f9030fbcdae5619ab406727dcc2662283e7"
U = 10**10
DT = datetime.fromisoformat
LEADS = [21,45,69]
FIXED = (0,900,1800,3000,3600,10800)


def require(ok,msg):
    if not ok:
        raise ValueError(msg)


def rows(text):
    return list(csv.DictReader(StringIO(text)))


def table(f):
    return rows(f.read_text(encoding="utf8"))


def named(rr, key):
    obj = {r[key]:r for r in rr}
    require(len(obj)==len(rr), "Duplicate "+key)
    return obj


def number(x):
    return int(Decimal(x)*U)


def check_value(value, total, n):
    require(abs(number(value)*n-total)*2<=n, ("Rounding",value,total,n))


def substitute(features,obj):
    # Direct scalar evaluation from stored parameters, including orthogonal increments.
    xx = [(features[name]-mu)/sig for name,mu,sig in
          zip(obj["names"],obj["mean"],obj["scale"],strict=True)]
    pred = math.fsum([features["x"],obj["intercept"]]+
                     [a*b for a,b in zip(xx,obj["coef"],strict=True)])
    if "innovation" in obj:
        a = obj["innovation"]
        residual = features["step"]-math.fsum(q*z for q,z in zip(a["proj"],[1]+xx,strict=True))
        pred += a["slope"]*(residual-a["center"])/a["scale"]
    return int(round(pred*U))


def independent(z):
    radio = "experiments/radio/data/"
    models = "experiments/increment/data/radio/"
    read = lambda name:rows(z.read(name).decode())
    labels = {r["date"]:U*int(r["flux"]) for r in read(radio+"daily.csv") if r["primary"]=="1"}
    archive = {r["doc"]:r for r in read(radio+"documents.csv") if r["kind"]=="RSGA"}
    obs = {}
    for r in read(radio+"report.csv"):
        if r["status"]=="ready":
            d = archive[r["doc"]]
            release = max(DT(d["issued_utc"])+timedelta(seconds=59),DT(d["archive_utc"]))
            require(release==DT(r["release"]) and d["status"]=="ready","Release")
            obs[r["date"]] = r["doc"],release,int(r["flux"])
    series = {(r["doc"],r["date"]):int(r["flux"]) for r in read(radio+"values.csv")
              if r["doc"] in archive and r["flux"] and int(r["flux"])>0}
    curves = read(models+"predictions.csv")
    offsets = read(models+"translated.csv")
    require(len(curves)==len(offsets)==3012,"Panel size")
    initial = json.loads(z.read(models+"estimates.json"))
    extra = json.loads(z.read(models+"offsets.json"))
    bank = defaultdict(dict)
    missed = defaultdict(int)
    seen = {}
    altered = {}
    for a,b in zip(curves,offsets,strict=True):
        time,target,h = DT(a["decision_utc"]),DT(a["target_utc"]),int(a["lead"])
        for col in ["decision_utc","target_utc","lead"]:
            require(b[col]==a[col],"Joined key")
        require(time+timedelta(hours=h)==target and time.hour==23, "Time key")
        yy = target.date().isoformat()
        today = time.date().isoformat()
        idx = (yy,h)
        require(idx not in seen,"Duplicated key")
        seen[idx] = True
        v = {k:number(x) for k,x in (a|b).items() if k not in ("decision_utc","target_utc","lead")}
        if today not in obs or obs[today][1]>time or (obs[today][0],yy) not in series:
            require(len(set(v.values()))==1,"Fallback")
            missed[h]+=1
            continue
        doc,stamp,x = obs[today]
        require(v["x"]==x*U and v["f"]==series[doc,yy]*U,"Current pair")
        s = int((time-stamp).total_seconds())+1
        require(1<=s<=10800,"Issue beyond grid")
        def collect(deleted):
            features = {"x":x,"duplicate":x,"step":series[doc,yy]-x}
            def fetch(key,date,day=None):
                old = obs.get(date.date().isoformat())
                value = None
                if old and old[1]<=time and old[0]!=deleted:
                    value = old[2] if day is None else series.get((old[0],day))
                features[key] = 0 if value is None else value-x
                features[key+"_absent"] = int(value is None)
            for j in range(1,8):
                fetch("lag"+str(j),time-timedelta(days=j))
            for j in [27,54]:
                fetch("rot"+str(j),target-timedelta(days=j))
            for j in [1,2]:
                fetch("old"+str(j),time-timedelta(days=j),yy)
            other = [(time+timedelta(days=j)).date().isoformat() for j in (1,2,3) if j!=(h+3)//24]
            for j,t in enumerate(other,1):
                fetch("other"+str(j),time,t)
            return features
        maybe = [(id0,int((time-ts).total_seconds())+1) for day,(id0,ts,_) in obs.items()
                 if day<today and time-timedelta(hours=3)<ts<=time]
        require(len(maybe)<=1,"Additional delayed history")
        fold = yy[:4]+"-"+str(h)
        objects = initial[fold]|extra[fold]
        for lost in [None]+[r[0] for r in maybe]:
            vec = collect(lost)
            vv = {k:substitute(vec,o) for k,o in objects.items()}
            if lost is None:
                require(max(abs(v[k]-p) for k,p in vv.items())<=1,"Stored model")
                vv = dict(v)
            else:
                vv.update({k:v[k] for k in ("x","f","half")})
            vv["trend"] = x*U-vec["lag"+str((h+3)//24)]*(U//2)
            if lost is not None:
                altered[h] = (today,lost,yy,vv)
            rec = bank[(s,doc,tuple(maybe))].setdefault(h,{})
            rec[bool(lost)] = {k:abs(m-labels[yy]) for k,m in vv.items()}
    require(dict(missed)=={h:21 for h in LEADS} and len(altered)==3,"Delivery coverage")
    return bank,altered


def audit(bank,older,result,reference):
    wanted = named([r for r in table(reference) if r["family"]=="combined" and r["width"]=="56"],"contrast")
    spec = {}
    for key in wanted:
        h,arms = key.split("_",1)
        a,b = arms.split("-vs-")
        spec[key] = {int(h):(a,b)}
    for b in ["G","Q","H","P","f","S"]:
        spec["all_"+b] = {}
        for h in LEADS:
            tag = ({"Q":"G","P":"H"}.get(b,b) if h==69 else b)
            spec["all_"+b][h] = ("f","x") if b=="f" else (tag+"_plus",tag)
    require(len(spec)==62 and len(bank)==985,"Arms or files")
    for item in table(result/"older.csv"):
        today,doc,target,v = older[int(item["lead"])]
        require(item["target"][:10]==target and item["decision"][:10]==today and doc==item["lost"],"date")
        require(max(abs(number(item[k])-v[k]) for k in v)<=1,"Reissued loss")
    summary = named(table(result/"bounds.csv"),"contrast")
    require(set(summary)==set(spec),"Missing contrasts")
    records = table(result/"changes.csv")
    changes = {(x["contrast"],int(x["cap"])):x for x in records}
    examples = table(result/"examples.csv")
    samples = {(x["contrast"],x["level"]):x for x in examples}
    caps = sorted(set(FIXED)|{k[0] for k in bank}|{s for _,_,v in bank for _,s in v})
    require(len(changes)==len(records)==len(caps)*62,"Rows")
    require(len(samples)==len(examples)==2*sum(bool(v["first_strict"]) for v in summary.values()),"Witness")
    fields = 0
    for tag,parts in spec.items():
        base = summary[tag]
        n = 1004*len(parts)
        vals = []
        for (t,current,old),cases in bank.items():
            deltas,mods = [],[]
            for h,(a,b) in parts.items():
                if h in cases:
                    v = cases[h][False]
                    deltas.append(v[a]-v[b])
                    if old:
                        u = cases[h][True]
                        mods.append(u[a]-u[b])
            vals.append((t,current,old,deltas,mods))
        mu = sum(sum(dx) for _,_,_,dx,_ in vals)
        check_value(base["estimate"],mu,n)
        if tag in wanted:
            check_value(wanted[tag]["estimate"],mu,n)
        require(int(base["n"])==n and mu!=0, "Denominator")
        sign = 1 if mu>0 else -1
        times = {}
        for cap in caps:
            lo = hi = common = lo_i = hi_i = movable = 0
            profits = []
            for t,_,old,dx,mods in vals:
                ordinary = sum(dx)
                can = t<=cap
                prior = bool(old and old[0][1]<=cap)
                require(not prior or can, "Old-only time ordering assumption")
                movable += int(can)+int(prior)
                # At this date one may lose the entire current issue OR only the older one.
                # Withdrawing both leaves the same difference (zero) as withdrawing the current.
                options = [dx]
                if can:
                    options.append([0]*len(dx))
                if prior:
                    options.append(mods)
                mn = min(sum(x) for x in options)
                mx = max(sum(x) for x in options)
                lo += mn
                hi += mx
                common += 0 if can else ordinary
                lo_i += sum(min(x) for x in zip(*options,strict=True))
                hi_i += sum(max(x) for x in zip(*options,strict=True))
                profits.append(max(sign*(ordinary-mn),sign*(ordinary-mx)))
            row = changes[tag,cap]
            require(int(row["n"])==n and int(row["removable"])==movable, "Clock counts")
            for k,u in zip(("lower","upper","common","independent_lower","independent_upper"),
                           (lo,hi,common,lo_i,hi_i),strict=True):
                check_value(row[k],u,n)
                fields+=1
                if cap in FIXED[1:] and k in ("lower","upper","common"):
                    check_value(base[k+"_"+str(cap)],u,n)
                    fields+=1
            for typ,val in [("uniform",common),("first",lo if sign==1 else hi)]:
                if val*sign<=0:
                    times.setdefault(typ+"_nonstrict",cap)
                if val*sign<0:
                    times.setdefault(typ+"_strict",cap)
            for flag,sec in (("first",times.get("first_strict")),("cap",10800)):
                if sec!=cap or "first_strict" not in times:
                    continue
                threshold = next(i for i,v in enumerate(accumulate(sorted(profits,reverse=True)),1)
                                 if v>abs(mu))
                example = samples[tag,flag]
                files = set(example["files"].split("|"))
                require(int(example["seconds"])==cap and int(base["files_"+flag])==threshold
                        and len(files)==threshold==int(example["cost"]),"Minimum cost")
                total = 0
                for t,current,old,dx,mods in vals:
                    if current in files:
                        files.remove(current)
                        require(t<=cap,"Infeasible delay")
                    elif old and old[0][0] in files:
                        files.remove(old[0][0])
                        require(old[0][1]<=cap,"Infeasible old delay")
                        total+=sum(mods)
                    else:
                        total+=sum(dx)
                check_value(example["reverse"],total,n)
                require(not files and sign*total<0,"Invalid reversal")
            if cap==10800:
                for k in ["first_strict","first_nonstrict","uniform_strict","uniform_nonstrict"]:
                    require(base[k]==str(times.get(k,"")),"Wrong threshold")
    return dict(contrasts=len(spec),cases=len(seen_keys(bank)),caps=caps,numeric_checks=fields,
                examples=len(samples),independent_method="scalar linear prediction and sorted daily losses")


def seen_keys(bank):
    return {(file,h) for (_,file,_),v in bank.items() for h in v}


def main():
    p = ArgumentParser(description=__doc__)
    p.add_argument("zip",type=Path)
    p.add_argument("intervals",type=Path)
    p.add_argument("limits",type=Path)
    p.add_argument("receipt",type=Path)
    a = p.parse_args()
    require(sha256(a.zip.read_bytes()).hexdigest()==ZIP,"Wrong ZIP")
    require(sha256(a.intervals.read_bytes()).hexdigest()=="45a6c691243b3bd3bb72cf5eb49b3cba574532bdee7256d8a818679b02e717ad",
            "Expected the original 56-contrast table")
    proof = json.loads((a.limits/"arrival.json").read_bytes())
    for k,d in proof["tables"].items():
        require(sha256((a.limits/(k+".csv")).read_bytes()).hexdigest()==d["sha256"],"Table hash")
    with ZipFile(a.zip) as z:
        bank,older = independent(z)
    result = audit(bank,older,a.limits,a.intervals)
    result.update(script=sha256(Path(__file__).read_bytes()).hexdigest(),
                  run=sha256((a.limits/"arrival.json").read_bytes()).hexdigest())
    with a.receipt.open("x",encoding="ascii",newline="\n") as fp:
        fp.write(json.dumps(result,indent=2,sort_keys=True)+"\n")
    print(result)


if __name__=="__main__":
    main()
