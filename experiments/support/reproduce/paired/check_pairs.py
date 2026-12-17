"""Independent numerical check. Does not import pairs.py or read the D2 loss panel.

Read 52 annual reports at published precision. Recover D6 absolute deviations
as integers in 1e-10 sfu. Resample weighted single predictions or annual
reported means, composing each contrast only after pooling the losses.
"""
import os
for variable in ("OPENBLAS_NUM_THREADS","MKL_NUM_THREADS","NUMEXPR_NUM_THREADS","OMP_NUM_THREADS"):
    os.environ[variable]="1"

import argparse
from collections import defaultdict
import csv
from datetime import date,timedelta,datetime
from decimal import Decimal
from hashlib import sha256
import io
import json
from pathlib import Path
from zipfile import ZipFile

import numpy as np


PANEL = "9c058e240c3660529617f3f1311a82b0798d8a9067d46ccfa0bc461dd3661483"
KIT = "83882ca057b40e3c19484db134a812a93038bc7b31b80a4bcb694ee813655405"
RULES = {
    "A0": (-1,1,0,0),
    "A_given_B": (0,0,-1,1),
    "B0": (-1,0,1,0),
    "B_given_A": (0,-1,0,1),
    "both": (-1,0,0,1),
    "choice": (0,1,-1,0),
    "interaction": (1,-1,-1,1)
}
YEARS = list(range(1975,2027))
DATES = [date(2024,1,1)+timedelta(days=i) for i in range(1004)]
FAMILIES = [("annual",1,141324),("target",28,141324),("target",56,141324),
            ("issue",28,141464),("issue",56,141464)]


def require(valid,why):
    if not valid:
        raise ValueError(why)


def sha(p):
    return sha256(p.read_bytes()).hexdigest()


def rows(buf):
    return list(csv.DictReader(io.StringIO(buf.decode("ascii")),strict=True))


def read_storm(annual):
    require(sha(annual)==PANEL,"Annual strata")
    # Dimensions are keyed independently by year, information state and target.
    collect = defaultdict(lambda:defaultdict(list))
    for r in rows(annual.read_bytes()):
        y,s,model = r["period"],r["sample"],r["learner"]
        if len(y)!=4 or r["old"]!="48" or r["new"]!="24" or not s.startswith("old"):
            continue
        if model not in ("tree","linear","attention"):
            continue
        y,n = int(y),int(r["n"])
        require((r["metric"]=="RMSE")== (r["task"] in ("Dst","Kp")),"Scale")
        if n==0:
            require(all(r[k]=="" for k in ("base","D","W","B")),"Empty bin")
            continue
        data = [float(r[k])**2 if r["metric"]=="RMSE" else 1000*float(r[k]) for k in ("base","D","W","B")]
        for scope in ("all","complete" if s=="old1_new1" else "gap"):
            collect["D2","24",model,scope,r["task"]][y].append([n]+[n*x for x in data])
    require(len(collect)==36,"D2 families")
    result = {}
    for key,by_year in collect.items():
        result[key]=np.vstack([np.array(by_year[y]).sum(axis=0) if y in by_year else np.zeros(5) for y in YEARS])
    return result


def read_radio(kit):
    require(sha(kit)==KIT,"D6 input")
    with ZipFile(kit) as archive:
        raw = archive.read("SpaceWx-Bench-Increments.zip")
    with ZipFile(io.BytesIO(raw)) as pack:
        def table(name):
            return rows(pack.read("experiments/"+name+".csv"))
        blocks = [table("increment/data/radio/"+f) for f in ("predictions","translated")]
        verification = table("radio/data/daily")
    truth = {}
    for r in verification:
        if r["primary"]=="1" and r["date"]>="2024-01-01":
            d = date.fromisoformat(r["date"])
            require(d not in truth and r["eligible_utc"]==max(r["issue_upper_utc"],r["modified_utc"])
                    and d.isoformat()+"T20:00:00Z"<r["eligible_utc"]<="2026-12-13T15:09:54Z","Release")
            truth[d] = int(r["flux"])*10**10
    require(sorted(truth)==DATES,"Verifications")
    result = {}
    for i,(first,old) in enumerate((("H","P"),("G","Q"))):
        seen = {}
        for r in blocks[i]:
            t = datetime.fromisoformat(r["target_utc"].replace("Z","+00:00"))
            cutoff = datetime.fromisoformat(r["decision_utc"].replace("Z","+00:00"))
            h = r["lead"]
            d = t.date()
            require((d,h) not in seen and t.hour==20 and cutoff.hour==23 and
                    (t-cutoff).total_seconds()==int(h)*3600,"Key")
            keys = (first,old,first+"_plus",old+"_plus")
            losses = [abs(int(Decimal(r[z])*10**10)-truth[d]) for z in keys]
            if h=="69":
                require(losses[::2]==losses[1::2],"69 h identity")
            seen[d,h]=losses
        require(len(seen)==3012,"Radio roster")
        for h in ("21","45","69"):
            data = np.array([seen[d,h] for d in DATES],dtype=np.int64)
            result["D6",h,first,"all","flux"]=np.column_stack([np.ones(len(DATES)),data/1e10])
    return result


def table_index(path,suffix):
    keys = ("suite","lead","model","scope","outcome")+suffix
    group = {}
    for r in rows(path.read_bytes()):
        k = tuple(r[c] for c in keys)
        require(k not in group,("duplicate",k))
        group[k] = r
    return group


def periods(is_storm):
    if is_storm:
        return {"1975-1996":slice(0,22),"1997-2025":slice(22,51),
                "2026-prefix":slice(51,52),"1975-2025":slice(0,51)}
    return {"all":slice(None),"2024":slice(0,366),"2025":slice(366,731),"2026":slice(731,1004)}


def weights(unit,width,seed):
    gen = np.random.Generator(np.random.PCG64(seed))
    if unit=="annual":
        return {"24":gen.multinomial(51,np.full(51,1/51),10000).astype(float)}
    result = {"21":[],"45":[]}
    group = {h:[] for h in result}
    # Construct the list of bins using end dates from the actual service.
    end = date(2026,9,30)-(timedelta(days=1) if unit=="issue" else timedelta())
    for y in (2024,2025,2026):
        start = date(y,1,1)
        total = (min(date(y,12,31),end)-start).days+1
        count = len(range(0,total,width))
        draw = gen.multinomial(count,np.repeat(1/count,count),10000).astype(float)
        for h in result:
            lag = 0 if unit=="target" else {"21":1,"45":2}[h]
            for d in DATES:
                stamp = max(date(2024,1,1),d-timedelta(days=lag))
                if stamp.year==y:
                    group[h].append(draw[:,(stamp.timetuple().tm_yday-1)//width])
    for h in group:
        require(len(group[h])==1004,"Pair support")
        result[h]=np.column_stack(group[h])
    return result


def values(key,totals):
    den = totals[...,0]
    require(np.min(den)>0,"No observations")
    avg = totals[...,1:]/den[...,None]
    return np.sqrt(avg) if key[-1] in ("Dst","Kp") else avg


def quantile(a,p):
    # Linear interpolation between the two neighboring order statistics.
    seq = np.sort(a)
    i,u = divmod(p*(len(a)-1),1)
    return seq[int(i)]*(1-u)+u*seq[int(i)+1]


def audit(kit,annual,folder,dest):
    sums = {**read_storm(annual),**read_radio(kit)}
    data = table_index(folder/"scores.csv",("period",))
    bands = table_index(folder/"intervals.csv",("unit","width","contrast"))
    require((len(data),len(bands))==(168,364),"Complete outputs")
    totals = defaultdict(int)
    maxima = defaultdict(float)
    def close(group,x,y):
        err = abs(float(x)-float(y))
        # Published D2 means have 11 significant digits before re-pooling.
        require(err<=(5.e-7 if group.startswith("D2") else 2.e-8),(group,x,y))
        totals[group]+=1
        maxima[group]=max(maxima[group],err)

    obs,delete = {},{}
    for key,mat in sums.items():
        is_storm = key[0]=="D2"
        group = key[0]+"_amount"
        for period,sl in periods(is_storm).items():
            row = data.pop(key+(period,))
            all_cases = mat[sl].sum(0)
            require(int(row["n"])==int(all_cases[0]),"Count")
            risk = values(key,all_cases)
            for k,s in zip(("O","A","B","AB"),risk):
                close(group,s,row[k])
            for name,comb in RULES.items():
                v = np.dot(risk,comb)
                close(group,v,row[name])
                if period in ("1975-2025","all"):
                    obs[key,name]=v
        if is_storm:
            pieces = mat[:-1]
        else:
            pieces = np.stack([mat[periods(False)[str(y)]].sum(0) for y in (2024,2025,2026)])
        deleted = values(key,pieces.sum(axis=0)-pieces)
        for name,comb in RULES.items():
            leave = deleted@comb
            delete[key,name]=leave.min(),leave.max()
    for unit,width,seed in FAMILIES:
        w = weights(unit,width,seed)
        maximum = np.zeros(10000)
        included = 0
        traces = []
        for key,mat in sums.items():
            if key[1] not in w:
                continue
            m = mat[:-1] if unit=="annual" else mat
            # Weight individual scheduled days directly for D6.
            z = values(key,w[key[1]]@m)
            for name,coef in RULES.items():
                v = z@coef
                center = obs[key,name]
                std = np.linalg.norm(v-v.mean())/np.sqrt(len(v)-1)
                if std>=1.e-12:
                    maximum = np.maximum(maximum,abs(v-center)/std)
                    included+=1
                traces.append((key,name,center,std,quantile(v,.025),quantile(v,.975)))
        del w
        c = quantile(maximum,.95)
        expected = 252 if unit=="annual" else 28
        require(len(traces)==expected,"Family")
        for key,name,center,std,lo,hi in traces:
            source = "year" if unit=="annual" else unit
            row = bands.pop(key+(source,str(width),name))
            group = key[0]+"_interval"
            require(int(row["size"])==expected and int(row["eligible"])==included,"Selected subset")
            for k,s in (("estimate",center),("sd",std),("critical",c),("point_lo",lo),
                        ("point_hi",hi),("delete_min",delete[key,name][0]),("delete_max",delete[key,name][1])):
                close(group,s,row[k])
            if std>=1.e-12:
                close(group,center-c*std,row["joint_lo"])
                close(group,center+c*std,row["joint_hi"])
            else:
                require(row["joint_lo"]==row["joint_hi"]=="","Degenerate")
    require(not data and not bands,"Unverified rows")
    record = dict(code=sha(Path(__file__)),kit=KIT,annual=PANEL,checks=dict(totals),max_abs=dict(maxima),
                  comparisons=sum(totals.values()),input_hashes={p:sha(folder/p)
                                    for p in ("scores.csv","intervals.csv")})
    with dest.open("x",encoding="ascii",newline="\n") as f:
        f.write(json.dumps(record,sort_keys=True,indent=2)+"\n")
    print(record["checks"],record["max_abs"])


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for x in ("kit","annual","folder","out"):
        parser.add_argument(x,type=Path)
    a = parser.parse_args()
    audit(a.kit,a.annual,a.folder,a.out)
