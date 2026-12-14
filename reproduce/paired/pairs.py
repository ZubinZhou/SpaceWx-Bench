"""Compare four nested prediction services on exactly the same cases.

Read only the previously released kit. All prediction files are sealed before
the labels are opened. See pairs.md for the exploratory comparison families.
"""
import os
for key in ("OPENBLAS_NUM_THREADS","MKL_NUM_THREADS","NUMEXPR_NUM_THREADS","OMP_NUM_THREADS"):
    os.environ[key] = "1"

from argparse import ArgumentParser
import csv
from datetime import date, datetime, timedelta
from hashlib import sha256
import io
import json
from pathlib import Path
from zipfile import ZipFile

import numpy as np

HERE = Path(__file__).resolve().parent
DESIGN = "40d9c5812790cf18b605d019a2b7243f85c982704177eaf5fcc8f64ceccb9281"
KIT = "83882ca057b40e3c19484db134a812a93038bc7b31b80a4bcb694ee813655405"
INNER = "e596cb1de71e3d4c1177fbc6e8976f9030fbcdae5619ab406727dcc2662283e7"
LOSSES = "9cfa37217bfc465587d7bf791dd11b7934c809d18d2366f7f6f0ad2e6144862a"
RELEASE = "2026-12-13T15:09:54Z"
DRAWS = 10000
ROSTER = ("O","A","B","AB")
CODES = ("A0","B0","A_given_B","B_given_A","interaction","both","choice")
EVENTS = ("Dst","Kp","entry","occupancy")
LEADS = (21,45,69)
LEVELS = (("H","P"),("G","Q"))


def check(ok,what):
    if not ok:
        raise ValueError(what)


def digest(buf):
    return sha256(buf).hexdigest()


def write(file,records):
    with file.open("x",encoding="ascii",newline="") as fp:
        names = list(records[0])
        w = csv.DictWriter(fp,fieldnames=names,lineterminator="\n")
        w.writeheader()
        for row in records:
            check(list(row)==names,"Different columns")
            w.writerow({k:format(x,".9f") if isinstance(x,(np.floating,float)) else x
                        for k,x in row.items()})


def differences(risk):
    """Last axis O, A, B, AB. Return seven lower-is-better loss contrasts."""
    o,a,b,ab = np.moveaxis(risk,-1,0)
    interaction = (ab-b)-(a-o)
    check(np.max(abs(interaction-((ab-a)-(b-o))))<1.e-10,"Order identity")
    return np.stack([a-o,b-o,ab-b,ab-a,interaction,ab-o,a-b],axis=-1)


def average(counts,sums,weights,roots,scale):
    # Shapes are units x comparisons, units x comparisons x four, draws x units.
    # Only observations with verification in every arm belong here.
    check(counts.ndim==weights.ndim==2 and weights.shape[1]==len(counts)
          and sums.shape==counts.shape+(4,) and len(roots)==len(scale)==counts.shape[1],"Shapes")
    check(np.isfinite(counts).all() and np.all(counts>=0) and (counts==np.floor(counts)).all()
          and np.isfinite(weights).all() and np.all(weights>=0),"Frequencies")
    check(np.isfinite(sums).all() and np.all(sums>=0) and np.all(sums[counts==0]==0),"Losses")
    n = weights@counts
    check(n.min()>0,"No common verification in a draw")
    scores = (weights@sums.reshape(len(sums),-1)).reshape(*n.shape,4) / n[:,:,None]
    scores[:,roots,:] = np.sqrt(scores[:,roots,:])
    return n,scores*scale[None,:,None]


def intervals(counts,sums,sizes,seed,roots,scale):
    rng = np.random.default_rng(seed)
    w = np.column_stack([rng.multinomial(k,[1/k]*k,size=DRAWS) for k in sizes]).astype("f8")
    check(w.shape==(DRAWS,len(counts)) and np.all(w.sum(1)==sum(sizes)),"Resampling units")
    _,risk = average(counts,sums,np.ones((1,len(counts))),roots,scale)
    obs = differences(risk)[0]
    _,draws = average(counts,sums,w,roots,scale)
    boot = differences(draws)
    se = boot.std(axis=0,ddof=1)
    keep = se>=1.e-12
    check(keep.any(),"No variable columns")
    z = np.abs(boot[:,keep]-obs[keep])/se[keep]
    critical = np.quantile(z.max(axis=1),.95)
    lo,hi = np.quantile(boot,[.025,.975],axis=0)
    for j,k in np.ndindex(obs.shape):
        point,s = obs[j,k],se[j,k]
        yield j,k,dict(size=int(obs.size),eligible=int(keep.sum()),estimate=point,sd=s,critical=critical,
                       point_lo=lo[j,k],point_hi=hi[j,k],
                       joint_lo=point-critical*s if keep[j,k] else "",
                       joint_hi=point+critical*s if keep[j,k] else "")


def storm(pack):
    buf = pack.read("experiments/refresh/data/panel/losses.npz")
    check(digest(buf)==LOSSES,"D2 archive")
    with np.load(io.BytesIO(buf),allow_pickle=False) as f:
        n = f["subset_n"][:,:8]
        v = f["subset_sq"][:,:8,:3]
    check(n.shape==(52,8) and v.shape==(52,8,3,13,4),"D2 sufficient statistics")
    counts,sums,keys,roots,scales = [],[],[],[],[]
    # Bit 2 denotes 72 h, which is hidden in these four services.
    full = np.arange(8)%4==3
    for scope,mask,total in (("all",np.ones(8,bool),147800),("complete",full,85905),("gap",~full,61895)):
        size = n[:,mask].sum(1)
        check(size[:51].sum()==total,"Stratum")
        for j,model in enumerate(("tree","linear","attention")):
            for k,outcome in enumerate(EVENTS):
                keys.append(dict(suite="D2",lead=24,model=model,scope=scope,outcome=outcome))
                roots.append(k<2)
                scales.append(1 if k<2 else 1000)
                counts.append(size)
                sums.append(v[:,:,j,:,k][:,mask,:].sum(1)[:,[1,6,7,8]])
    return keys,np.stack(counts,axis=1),np.stack(sums,axis=1),np.array(roots),np.array(scales)


def radio(pack):
    def read(name):
        data = pack.read("experiments/"+name).decode("ascii")
        return list(csv.DictReader(io.StringIO(data),strict=True))

    first = date(2024,1,1)
    dates = [first+timedelta(days=k) for k in range(1004)]
    check(dates[-1]==date(2026,9,30),"Target calendar")
    panel = {}
    prefix = "experiments/increment/data/radio/"
    for i,(name,seal,kind) in enumerate((("predictions","seal","files"),("translated","offset_seal","results"))):
        filename = name+".csv"
        proof = json.loads(pack.read(prefix+seal+".json"))
        check(digest(pack.read(prefix+filename))==proof[kind][filename],"Prediction identity")
        seen = set()
        for row in read("increment/data/radio/"+filename):
            day = datetime.strptime(row["target_utc"],"%Y-%m-%dT%H:%M:%SZ")
            check((day.hour,day.minute,day.second)==(20,0,0),"Nominal target")
            h = int(row["lead"])
            key = (day.date(),h)
            expected = day-timedelta(hours=h)
            check(key not in seen and h in LEADS and expected.hour==23 and
                  expected.strftime("%Y-%m-%dT%H:%M:%SZ")==row["decision_utc"],"D6 key")
            seen.add(key)
            a,b = LEVELS[i]
            p = np.array([float(row[c]) for c in (a,b,a+"_plus",b+"_plus")])
            check(np.isfinite(p).all(),"Forecast")
            if h==69:
                check(p[0]==p[1] and p[2]==p[3],"No older same-target issue at 69 h")
            panel[key,i]=p
        check(seen=={(d,h) for d in dates for h in LEADS},"D6 roster")
    labels = {}
    for row in read("radio/data/daily.csv"):
        if row["primary"]!="1" or not "2024-01-01"<=row["date"]<="2026-09-30":
            continue
        stamp = max(row["issue_upper_utc"],row["modified_utc"])
        d = date.fromisoformat(row["date"])
        check(d not in labels and row["date"]+"T20:00:00Z"<stamp==row["eligible_utc"]<=RELEASE,
              "DSD verification")
        labels[d]=int(row["flux"])
    check(sorted(labels)==dates and min(labels.values())>0,"D6 coverage")
    keys,losses = [],[]
    for h in LEADS:
        for i,(name,_) in enumerate(LEVELS):
            keys.append(dict(suite="D6",lead=h,model=name,scope="all",outcome="flux"))
            losses.append(np.array([np.abs(panel[(d,h),i]-labels[d]) for d in dates]))
    return keys,dates,np.stack(losses,axis=1)


def block(dates,keys,sums,width,unit):
    m = len(keys)
    rows = []
    for k in keys:
        lag = (k["lead"]+3)//24 if unit=="issue" else 0
        # Decisions are at 23 UTC and refer to targets one, two or three dates later.
        rows.append([max(dates[0],d-timedelta(days=lag)) for d in dates])
    last = max(map(max,rows))
    sizes = [((min(date(y,12,31),last)-date(y,1,1)).days//width+1) for y in (2024,2025,2026)]
    freq = np.zeros((sum(sizes),m))
    values = np.zeros((sum(sizes),m,4))
    for j,days in enumerate(rows):
        ix = [sum(sizes[:d.year-2024])+(d-date(d.year,1,1)).days//width for d in days]
        np.add.at(freq[:,j],ix,1)
        np.add.at(values[:,j,:],ix,sums[:,j,:])
    check((freq.sum(0)==1004).all(),"D6 blocks")
    return freq,values,sizes


def describe(keys,counts,sums,roots,scales,periods,years,risks):
    selectors = np.stack([weights for _,weights in periods]).astype("f8")
    n,r = average(counts,sums,selectors,roots,scales)
    target_years = np.unique(years[selectors[0]>0])
    omit = np.stack([selectors[0]*(years!=y) for y in target_years])
    _,deleted = average(counts,sums,omit,roots,scales)
    changes = differences(deleted)
    low,high = changes.min(axis=0),changes.max(axis=0)
    for i,(period,_) in enumerate(periods):
        for j,k in enumerate(keys):
            risks.append(dict(**k,period=period,n=int(n[i,j]),**dict(zip(ROSTER,r[i,j])),
                         **dict(zip(CODES,differences(r[i,j])))))
    return low,high


def run(kit,out):
    check(digest((HERE/"pairs.md").read_bytes())==DESIGN and digest(kit.read_bytes())==KIT,
          "Design or outer archive")
    with ZipFile(kit) as f:
        raw = f.read("SpaceWx-Bench-Increments.zip")
        check(digest(raw)==INNER,"Inner archive")
    with ZipFile(io.BytesIO(raw)) as pack:
        d2 = storm(pack)
        d6 = radio(pack)
    cells,bands = [],[]
    years = np.arange(1975,2027)
    periods = [("1975-2025",years<2026),("1975-1996",years<1997),
               ("1997-2025",(years>=1997)&(years<2026)),("2026-prefix",years==2026)]
    lo,hi = describe(*d2,periods,years,cells)
    keys,n,s,roots,scales = d2
    for j,k,row in intervals(n[:51],s[:51],[51],141324,roots,scales):
        bands.append(dict(**keys[j],unit="year",width=1,contrast=CODES[k],**row,
                          delete_min=lo[j,k],delete_max=hi[j,k]))
    keys,dates,s = d6
    years = np.array([d.year for d in dates])
    periods = [("all",years>=2024)]+[(str(i),years==i) for i in (2024,2025,2026)]
    lo,hi = describe(keys,np.ones(s.shape[:2]),s,np.zeros(6,bool),np.ones(6),periods,years,cells)
    chosen = [key for key in keys if key["lead"]!=69]
    check(len(chosen)==4 and chosen==keys[:4],"Structural duplicates")
    for unit,seed in (("target",141324),("issue",141464)):
        for width in (28,56):
            nn,ss,sizes = block(dates,chosen,s[:,:4,:],width,unit)
            for j,k,row in intervals(nn,ss,sizes,seed,np.zeros(4,bool),np.ones(4)):
                bands.append(dict(**chosen[j],unit=unit,width=width,contrast=CODES[k],**row,
                                  delete_min=lo[j,k],delete_max=hi[j,k]))
    check(len(cells)==168 and len(bands)==252+4*28,"Output coverage")
    out.mkdir(parents=True,exist_ok=False)
    write(out/"scores.csv",cells)
    write(out/"intervals.csv",bands)
    receipt = dict(design=DESIGN,kit=KIT,script=digest(Path(__file__).read_bytes()),
                   draws=DRAWS,risks=len(cells),contrasts=len(bands),
                   files={f:digest((out/f).read_bytes()) for f in ("scores.csv","intervals.csv")})
    (out/"done.json").write_bytes((json.dumps(receipt,sort_keys=True,indent=2)+"\n").encode("ascii"))
    print(json.dumps(receipt,sort_keys=True))


if __name__=="__main__":
    p = ArgumentParser(description=__doc__)
    p.add_argument("archive",type=Path)
    p.add_argument("out",type=Path)
    a = p.parse_args()
    run(a.archive,a.out)
