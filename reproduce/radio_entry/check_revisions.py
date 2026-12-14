"""Check the revision analysis independently using released reports and test views."""
import os
for var in ["OMP_NUM_THREADS","MKL_NUM_THREADS","OPENBLAS_NUM_THREADS"]:
    os.environ[var]="1"
import argparse
import csv
from datetime import date, timedelta
from hashlib import sha256
import json
import math
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
INDICATORS = ("direct","half","P_total","P_number","P_rest","Q_total","Q_number","Q_rest")
DATES = [date.fromordinal(j) for j in range(date(2024,1,1).toordinal(),date(2026,10,1).toordinal())]
REPORTS = {
    "documents":"31eacda892585ed86c58c85af045d3f480ad61febf3a837192ac3979d11854d2",
    "report":"10c8ef7da92c5d40af79a8ee09a13f9f2df1314464598b421dc2a6a30c89fc8f",
    "values":"72197cb7b0cc85b955ad88771ea6e58e93a0587a9c2dbfcfe5c65404c7f4be5d",
}
VIEWS = "4e92e3188e713c215672f86183c3d2308812bb987ba820d1cff2e148c1d7471a"
PLAN = "bb70957c5fe30e4d53b5eb39ad65f4fe3e616740c3a29e1b2ab3eb8cd5cb167b"
PROGRAM = "90cc3ecd286cd5404eff4b55cc9d2453cecfe34464593d5f9b3fceedfcab089c"
LOCKS = {
    "menu/menu.csv": "39a8277da0c1606c477f87533deb7142f3c48d4488d35b5b46fb2df5fdf44ecc",
    "menu/sources.csv": "61b4b5381ee5c97cd684437ef6591db48fb2e56683599172ee15670eeb8b9352",
    "increment/data/radio/estimates.json": "459bd7179fb5ca7a8be3e2fffba747936e5adde78f8822de7ba6bd3f42cba5fb",
    "increment/data/radio/offsets.json": "bf12b0383041eefbbf19fffa2cf5d6918534c45ef3fac39e2f55e0e1f458467b",
    "increment/data/radio/predictions.csv": "cfda244622f96ad3a51b18cb255fd8695c48c65fd7edf84d1a9d2c48a92258f2",
    "increment/data/radio/translated.csv": "5d6cbc15432739de035b35b1ad9e862c5eb071993d9e3cbe0b32acb7182723a1",
    "radio/data/daily.csv":"acd31ae683b325a811f10122215a919ac7c49ebbd2be418f86b222089c9ee05b"
}


def need(value, why):
    if not value:
        raise ValueError(why)


def digest(p):
    return sha256(p.read_bytes()).hexdigest()


def obj(p):
    return json.loads(p.read_bytes())


def records(p):
    with p.open(encoding="ascii",newline="") as fp:
        return list(csv.DictReader(fp, strict=True))


def index(p,names,count):
    rows=records(p)
    mapped={tuple(r[k] for k in names.split()):r for r in rows}
    need(len(rows)==len(mapped)==count,"Identity or count: "+p.name)
    return mapped


def reports(folder):
    for k,v in REPORTS.items():
        need(digest(folder/(k+".csv"))==v,"RSGA "+k)
    observed={r["doc"]:r for r in records(folder/"report.csv") if r["status"]=="ready"}
    good={}
    for doc in records(folder/"documents.csv"):
        key=doc["doc"]
        if key in observed and doc["status"]=="ready":
            r=observed[key]
            need(doc["origin"]==r["date"] and doc["eligible_utc"]==r["release"] and
                 doc["kind"]=="RSGA","Report")
            good[key]=(r["date"],r["release"],int(r["flux"]))
    by_target={}
    for val in records(folder/"values.csv"):
        if val["doc"] not in good or not val["flux"]:
            continue
        origin,ready,x=good[val["doc"]]
        day=val["date"]
        k=(date.fromisoformat(day)-date.fromisoformat(origin)).days
        choices=by_target.setdefault(day,{})
        need(origin not in choices and 1<=k==int(val["position"])<=3,"Target")
        choices[origin]=(ready,x,int(val["flux"]))
    return by_target


def predict(record,weights,step):
    if record["pair"]=="0":
        return int(record["x"])
    fields={**record,"step":step}
    parts=[int(record["x"]),weights["intercept"]]
    for name,coef,mu,scale in zip(*(weights[k] for k in ("names","coef","mean","scale")),strict=True):
        parts.append(coef*((float(fields[name])-mu)/scale))
    return math.fsum(parts)


def build(root):
    views=root/"base/scores/views"
    ex=root/"base/source/experiments"
    need(digest(views/"views.json")==VIEWS,"Blind views")
    for k,v in LOCKS.items():
        p=(root/"base/scores" if k.startswith("menu/") else ex)/k
        need(digest(p)==v,"Source "+k)
    history=reports(ex/"radio/data")
    pars=ex/"increment/data/radio"
    rules=[(family,obj(pars/(model+".json")),index(pars/(panel+".csv"),"target_utc lead decision_utc",3012))
           for family,model,panel in (("P","estimates","predictions"),("Q","offsets","translated"))]
    estimates,errors={},[]
    for tag,signature in obj(views/"views.json")["folds"].items():
        path=views/tag
        need(digest(path/"fold.json")==signature and obj(path/"fold.json")["test_sha"]==digest(path/"test.csv"),
             "Test seal "+tag)
        for r in records(path/"test.csv"):
            h=int(r["lead"])
            day=date.fromisoformat(r["target_utc"][:10])
            origin=day-timedelta(days=h//24+1)
            cut=r["decision_utc"]
            need(r["target_utc"]==str(day)+"T20:00:00Z" and cut==str(origin)+"T23:00:00Z" and
                 r["latest_release"]<=cut and tag==f"{day.year}-{h}" and (h,day) not in estimates,"Clock")
            usable={d:q for d,q in history.get(str(day),{}).items() if d<=str(origin) and q[0]<=cut}
            fresh=usable.pop(str(origin),None)
            x=int(r["x"])
            new=x+int(r["step"])
            need((fresh is not None)==(r["pair"]=="1") and
                 ((x,new)==fresh[1:] if fresh else x==new),"Current pair")
            if h==69:
                need(not usable,"Prior outside forecast horizon")
                estimates[h,day]=None
                continue
            last=usable[max(usable)][2] if usable else None
            if not fresh:
                bucket="no_current"
            elif last is None:
                bucket="no_prior"
            elif new==last:
                bucket="repeated"
            else:
                bucket="revised"
            earlier=last if fresh and last is not None else new
            pairs=[(new,earlier),((new+x)/2,(earlier+x)/2)]
            for name,fit,sealed in rules:
                original=fit[tag][name]
                aug=fit[tag][name+"_plus"]
                need("step" in aug["names"] and "step" not in original["names"],"Exclusion")
                b=predict(r,original,new-x)
                n=predict(r,aug,new-x)
                t=predict(r,aug,earlier-x)
                ref=sealed[r["target_utc"],str(h),cut]
                errors.extend([abs(b-float(ref[name])),abs(n-float(ref[name+"_plus"]))])
                pairs.extend([(n,b),(n,t),(t,b)])
            estimates[h,day]=bucket,abs(new-earlier),pairs
    need(set(estimates)=={(h,d) for h in (21,45,69) for d in DATES} and
         len(errors)==8032 and max(errors)<1e-9,"Predictions")
    truth={date.fromisoformat(r["date"]):int(r["flux"]) for r in records(ex/"radio/data/daily.csv")
           if r["primary"]=="1"}
    data={}
    for h in (21,45):
        stack=[estimates[h,day] for day in DATES]
        diffs=[[abs(first-truth[day])-abs(second-truth[day]) for first,second in pairs]
               for day,(_,_,pairs) in zip(DATES,stack,strict=True)]
        data[h]=(np.array([r[0] for r in stack]),np.array([r[1] for r in stack]),np.array(diffs))
    return data,max(errors)


def match(row,fields):
    need(set(fields).issubset(row),"Missing columns")
    for name,expected in fields.items():
        found=row[name]
        if expected is None:
            good=found==""
        elif isinstance(expected,(int,np.integer)):
            good=found==str(expected)
        else:
            good=abs(float(found)-expected)<(6e-8 if name=="loss_sum" else 3e-9)
        need(good,(name,found,expected))


def check_cells(out,root,data):
    cells=index(out/"breakdown.csv","lead period group contrast",384)
    totals={(r["lead"],r["model"],r["period"]):float(r["B_given_A"])
            for r in records(root/"second/scores.csv") if r["suite"]=="D6" and r["scope"]=="all"}
    years=np.array([str(day.year) for day in DATES])
    checks=0
    for h,(bucket,absolute,delta) in data.items():
        for period in ("all","2024","2025","2026"):
            series=(years==period) | (period=="all")
            for k,name in enumerate(INDICATORS):
                if name in ("P_total","Q_total"):
                    model="H" if name=="P_total" else "G"
                    need(abs(totals[str(h),model,period]-delta[series,k].mean())<1e-9,"Four-set reference")
                    checks+=1
                for group in ("all","both","revised","repeated","no_current","no_prior"):
                    valid=series.copy()
                    if group=="both":
                        valid&=np.isin(bucket,["revised","repeated"])
                    elif group!="all":
                        valid&=bucket==group
                    count=valid.sum()
                    size=absolute[valid].sum()
                    mass=math.fsum(delta[valid,k])
                    match(cells[str(h),period,group,name],dict(
                        calendar=series.sum(),n=count,sum_abs_revision=size,
                        mean_abs_revision=size/count if count and group in ("revised","repeated","both") else None,
                        loss_sum=mass,per_schedule=mass/series.sum(),within=mass/count if count else None))
    need(checks==16,"Pooled and by year")
    return checks


def check_intervals(out,data):
    bands=index(out/"bands.csv","alignment width lead contrast",64)
    summary=np.hstack([data[h][2] for h in (21,45)])
    mean=summary.mean(axis=0)
    drops=np.vstack([summary[[day.year!=yr for day in DATES]].mean(axis=0) for yr in (2024,2025,2026)])
    for stamp in ("origin","target"):
        for days in (28,56):
            draw=np.random.default_rng(141464)
            samples={}
            for yr,length in ((2024,366),(2025,365),(2026,273-int(stamp=="origin"))):
                n=math.ceil(length/days)
                cuts=draw.multinomial(n,[1./n]*n,size=10000)
                for j in range(n):
                    samples[yr,j]=cuts[:,j]
            all_replicates=[]
            for h,offset in [(21,1),(45,2)]:
                schedule=[d-timedelta(days=offset if stamp=="origin" else 0) for d in DATES]
                bins=[(d.year,(d.timetuple().tm_yday-1)//days) if d.year>=2024 else (2024,0) for d in schedule]
                batch=[]
                for i in range(0,10000,500):
                    wt=np.stack([samples[q][i:i+500] for q in bins],axis=1).astype(float)
                    wt/=wt.sum(axis=1,keepdims=True)
                    batch.append(wt@data[h][2])
                all_replicates.append(np.vstack(batch))
            draws=np.hstack(all_replicates)
            sd=np.sqrt(((draws-draws.mean(axis=0))**2).sum(axis=0)/9999)
            tscore=np.max([np.abs(draws[:,i]-mean[i])/s for i,s in enumerate(sd) if s>=1e-12],axis=0)
            q=np.percentile(tscore,95)
            for j,estimate in enumerate(mean):
                ci=np.percentile(draws[:,j],[2.5,97.5])
                radius=q*sd[j]
                match(bands[stamp,str(days),str(21+24*(j//8)),INDICATORS[j%8]],dict(
                    blocks=len(samples),n=len(DATES),estimate=estimate,lo=ci[0],hi=ci[1],
                    sd=sd[j],critical=q,joint_lo=estimate-radius if sd[j]>=1e-12 else None,
                    joint_hi=estimate+radius if sd[j]>=1e-12 else None,delete_min=drops[:,j].min(),
                    delete_max=drops[:,j].max()))


def audit(root,out):
    meta=obj(out/"status.json")
    need(meta["sources"]==LOCKS and meta["protocol"]==digest(HERE/"revisions.md")==PLAN and
         meta["script"]==digest(HERE/"revisions.py")==PROGRAM and
         meta["outputs"]=={k:digest(out/k) for k in ("bands.csv","breakdown.csv")} and
         (meta["seed"],meta["draws"],meta["family"],meta["targets"],meta["leads"],meta["detail"],meta["bands"])
         ==(141464,10000,16,1004,[21,45],384,64),"Parameters or sidecar")
    data,error=build(root)
    checks=check_cells(out,root,data)
    check_intervals(out,data)
    return dict(source=PROGRAM,checker=digest(Path(__file__)),status=digest(out/"status.json"),
                keys=2008,verified_absent=1004,sealed_comparisons=8032,maximum=error,
                details=384,bands=64,totals=checks)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("replay",type=Path)
    parser.add_argument("analysis",type=Path)
    parser.add_argument("--receipt",type=Path)
    args=parser.parse_args()
    result=audit(args.replay,args.analysis)
    if args.receipt:
        with args.receipt.open("x",encoding="ascii",newline="\n") as fp:
            fp.write(json.dumps(result,indent=2,sort_keys=True)+"\n")
    print(json.dumps(result,sort_keys=True))
