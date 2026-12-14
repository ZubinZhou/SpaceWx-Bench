"""Separate changes to the issued number from a change of fitted rule.

Run after the offline Paired replay. The fixed-slot sensitivity is evaluated on
the original predictions and coefficients. No model is selected or adjusted.
"""
import os
for variable in ("OPENBLAS_NUM_THREADS","MKL_NUM_THREADS","NUMEXPR_NUM_THREADS","OMP_NUM_THREADS"):
    os.environ[variable]="1"

from argparse import ArgumentParser
from datetime import date, datetime, timedelta
from hashlib import sha256
import csv
import json
from pathlib import Path
import numpy as np

HERE = Path(__file__).resolve().parent
DESIGN = "bb70957c5fe30e4d53b5eb39ad65f4fe3e616740c3a29e1b2ab3eb8cd5cb167b"
SOURCES = {
    "menu/menu.csv": "39a8277da0c1606c477f87533deb7142f3c48d4488d35b5b46fb2df5fdf44ecc",
    "menu/sources.csv": "61b4b5381ee5c97cd684437ef6591db48fb2e56683599172ee15670eeb8b9352",
    "increment/data/radio/estimates.json": "459bd7179fb5ca7a8be3e2fffba747936e5adde78f8822de7ba6bd3f42cba5fb",
    "increment/data/radio/offsets.json": "bf12b0383041eefbbf19fffa2cf5d6918534c45ef3fac39e2f55e0e1f458467b",
    "increment/data/radio/predictions.csv": "cfda244622f96ad3a51b18cb255fd8695c48c65fd7edf84d1a9d2c48a92258f2",
    "increment/data/radio/translated.csv": "5d6cbc15432739de035b35b1ad9e862c5eb071993d9e3cbe0b32acb7182723a1",
    "radio/data/daily.csv":"acd31ae683b325a811f10122215a919ac7c49ebbd2be418f86b222089c9ee05b"
}
DATES = [date(2024,1,1)+timedelta(days=i) for i in range(1004)]
STATE = ("no_current","no_prior","repeated","revised")
MODELS = ("P","Q")
METRICS = ("direct","half","P_total","P_number","P_rest","Q_total","Q_number","Q_rest")
KEY = ("target_utc","lead","decision_utc")


def check(x,why):
    if not x:
        raise ValueError(why)


def sha(f):
    return sha256(f.read_bytes()).hexdigest()


def table(file):
    with file.open(encoding="ascii",newline="") as fp:
        return list(csv.DictReader(fp,strict=True))


def write(file,rows):
    with file.open("x",encoding="ascii",newline="") as fp:
        out = csv.DictWriter(fp,fieldnames=list(rows[0]),lineterminator="\n")
        out.writeheader()
        for r in rows:
            out.writerow({k:f"{0. if abs(v)<5e-10 else v:.9f}" if isinstance(v,(float,np.floating)) else v for k,v in r.items()})


def indexed(file):
    raw = table(file)
    data = {tuple(r[k] for k in KEY):r for r in raw}
    check(len(data)==len(raw),"Unique dates")
    return data


def read_inputs(root):
    path = {}
    for k,v in SOURCES.items():
        if k=="radio/data/daily.csv":
            continue
        p=(root/"base/scores" if k.startswith("menu/") else root/"base/source/experiments")/k
        check(sha(p)==v,"File "+k)
        path[Path(k).name]=p
    menu,source=map(indexed,(path["menu.csv"],path["sources.csv"]))
    params = {k:json.loads(path[key+".json"].read_bytes()) for k,key in zip(MODELS,("estimates","offsets"))}
    pred = {k:indexed(path[key+".csv"]) for k,key in zip(MODELS,("predictions","translated"))}
    service,groups,revision = {},{},{}
    for lead in (21,45,69):
        data,states,delta=[],[],[]
        for day in DATES:
            t = datetime.combine(day,datetime.min.time())+timedelta(hours=20)
            stop = t-timedelta(hours=lead)
            key = (t.strftime("%Y-%m-%dT%H:%M:%SZ"),str(lead),stop.strftime("%Y-%m-%dT%H:%M:%SZ"))
            row,docs = menu[key],source[key]
            check(row["latest_release"]<=key[2] and stop.hour==23,"Eligibility")
            old = None
            for i in (1,2):
                field=f"old{i}"
                if int(row[field+"_absent"])==0:
                    check(docs[field].startswith((stop.date()-timedelta(days=i)).strftime("%Y%m%d")) and
                          docs[field+"_at"]<=key[2],"Earlier copy")
                    if old is None:
                        old = int(row[field])
            if lead==69:
                check(old is None,"No 69 h history")
                continue
            x,step=int(row["x"]),int(row["step"])
            valid = row["pair"]=="1"
            if valid:
                check(docs["current"].startswith(stop.strftime("%Y%m%d")) and docs["current_at"]<=key[2],
                      "Current copy")
            state = 0 if not valid else 1 if old is None else 2 if step==old else 3
            d = step-old if state==3 else 0
            states.append(state)
            delta.append(d)
            # Columns are pairs of predictions. On insufficient support, the two direct
            # arms coincide. Only the loss difference is used.
            f=x+step
            fields=[f,f-d,x+step/2,x+(step-d)/2]
            for m in MODELS:
                model = params[m][f"{day.year}-{lead}"][m+"_plus"]
                j = model["names"].index("step")
                slope = model["coef"][j]/model["scale"][j]
                base = float(pred[m][key][m])
                new = float(pred[m][key][m+"_plus"])
                previous = new-slope*d
                if not valid:
                    check(new==base==x and not step,"Fallback")
                fields.extend([new,base,new,previous,previous,base])
            data.append(fields)
        if lead!=69:
            service[lead]=np.array(data).reshape(1004,len(METRICS),2)
            groups[lead]=np.array(states)
            revision[lead]=np.abs(np.array(delta))
    return service,groups,revision


def verify_targets(root):
    file=root/"base/source/experiments/radio/data/daily.csv"
    check(sha(file)==SOURCES["radio/data/daily.csv"],"Verification edition")
    truth={}
    for r in table(file):
        if r["primary"]=="1" and r["date"]>="2024-01-01":
            dt=date.fromisoformat(r["date"])
            check(dt not in truth and r["date"]+"T20:00:00Z"<r["eligible_utc"]<="2026-12-13T15:09:54Z"
                  and r["eligible_utc"]==max(r["issue_upper_utc"],r["modified_utc"]),"DSD dates")
            truth[dt]=int(r["flux"])
    check(sorted(truth)==DATES,"DSD support")
    return np.array([truth[d] for d in DATES])[:,None,None]


def effects(service,truth):
    losses={}
    for lead,x in service.items():
        err=np.abs(x-truth)
        loss=err[:,:,0]-err[:,:,1]
        for j in (2,5):
            check(abs(loss[:,j]-loss[:,j+1]-loss[:,j+2]).max()<1.e-9,"Decomposition")
        losses[lead]=loss
    return losses


def by_group(losses,groups,revision):
    rows = []
    years=np.array([str(d.year) for d in DATES])
    for h,loss in losses.items():
        for period in ("all","2024","2025","2026"):
            calendar=(years==period) if period!="all" else np.ones(1004,bool)
            state=groups[h]
            for name,keep in [("all",calendar),("both",calendar&(state>=2))]+[
                    (key,calendar&(state==j)) for j,key in enumerate(STATE)]:
                n=int(keep.sum())
                for j,contrast in enumerate(METRICS):
                    s=loss[keep,j].sum()
                    rows.append(dict(lead=h,period=period,group=name,contrast=contrast,n=n,
                                     calendar=int(calendar.sum()),sum_abs_revision=int(revision[h][keep].sum()),
                                     mean_abs_revision=revision[h][keep].mean() if name in ("both","revised","repeated") and n else "",
                                     loss_sum=s,per_schedule=s/calendar.sum(),within=s/n if n else ""))
    return rows


def windows(lead,alignment,width):
    indices,counts=[],[]
    for year in (2024,2025,2026):
        start=date(year,1,1)
        last=min(date(year,12,31),DATES[-1]-timedelta(days=int(alignment=="origin")))
        counts.append((last-start).days//width+1)
    offset=np.cumsum([0]+counts)
    for day in DATES:
        stamp=day if alignment=="target" else max(DATES[0],day-timedelta(hours=lead+3))
        year=stamp.year
        indices.append(offset[year-2024]+(stamp-date(year,1,1)).days//width)
    return np.array(indices),counts


def intervals(losses):
    rows=[]
    years = np.array([d.year for d in DATES])
    for alignment in ("target","origin"):
        for width in (28,56):
            rng = np.random.default_rng(141464)
            counts=windows(21,alignment,width)[1]
            draws=np.column_stack([rng.multinomial(k,[1/k]*k,10000) for k in counts]).astype(float)
            batch,est,deletes,info=[],[],[],[]
            for h,loss in losses.items():
                ids,_=windows(h,alignment,width)
                keycounts=np.bincount(ids,minlength=sum(counts))
                block=np.zeros((sum(counts),len(METRICS)))
                np.add.at(block,ids,loss)
                den=draws@keycounts
                check(den.min()>0,"Empty resample")
                batch.append((draws@block)/den[:,None])
                est.append(loss.mean(axis=0))
                deletes.append(np.vstack([loss[years!=y].mean(axis=0) for y in (2024,2025,2026)]))
                info.extend((h,m) for m in METRICS)
            sample,obs,dl=np.hstack(batch),np.concatenate(est),np.hstack(deletes)
            low,high=np.quantile(sample,[0.025,0.975],axis=0)
            sd=sample.std(axis=0,ddof=1)
            valid=sd>=1e-12
            critical=np.quantile(np.abs((sample[:,valid]-obs[valid])/sd[valid]).max(axis=1),.95)
            for j,(h,contrast) in enumerate(info):
                rad=critical*sd[j]
                rows.append(dict(alignment=alignment,width=width,blocks=sum(counts),lead=h,
                                 contrast=contrast,n=len(DATES),estimate=obs[j],lo=low[j],hi=high[j],
                                 sd=sd[j],critical=critical,
                                 joint_lo=obs[j]-rad if valid[j] else "",joint_hi=obs[j]+rad if valid[j] else "",
                                 delete_min=dl[:,j].min(),delete_max=dl[:,j].max()))
    return rows


def main():
    parser=ArgumentParser(description=__doc__)
    parser.add_argument("root",type=Path,help="Completed Paired run")
    parser.add_argument("out",type=Path,help="New directory for the fixed-slot comparison")
    args=parser.parse_args()
    check(sha(HERE/"revisions.md")==DESIGN,"Exploratory analysis plan")
    service,groups,revision=read_inputs(args.root)
    loss=effects(service,verify_targets(args.root))
    detail,bands=by_group(loss,groups,revision),intervals(loss)
    args.out.mkdir(parents=True)
    write(args.out/"breakdown.csv",detail)
    write(args.out/"bands.csv",bands)
    status=dict(protocol=DESIGN,sources=SOURCES,script=sha(Path(__file__)),numpy=np.__version__,
                family=16,draws=10000,seed=141464,targets=len(DATES),leads=[21,45],
                detail=len(detail),bands=len(bands),outputs={
                    k:sha(args.out/k) for k in ["bands.csv","breakdown.csv"]})
    (args.out/"status.json").write_bytes((json.dumps(status,sort_keys=True,indent=2)+"\n").encode())
    print(json.dumps(status["outputs"],sort_keys=True))


if __name__=="__main__":
    main()
