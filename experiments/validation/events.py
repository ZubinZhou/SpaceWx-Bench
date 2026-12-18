"""R1 event and protocol checks and R2 paired loss contrasts."""
import sys,csv
from pathlib import Path
from radio import stats,write,EXP,np
sys.path.insert(0,str(EXP/"certify"))
from tasks import flare, joint_cut, panel, BANK, outcomes
from metrics import alert_fields,position
from spacewx.core import read


def rows(path):
    with (EXP/path).open(encoding="utf8",newline="") as f:
        return list(csv.DictReader(f))


def r2(out):
    data=flare.source()
    for name in flare.NAMES[1:]:
        flare.attach(data,EXP/"unified/stability/aligned"/(name+".csv"))
    for _,p in flare.queries(data):
        p[1:]=p[4:]
    assert flare.NAMES==["latest","ridge","boost","mlp"]
    checks=[]
    ci=rows("resource/tests/ci.csv")
    days={**data["panels"]["2025"],**data["panels"]["2026"]}
    for label in ["edited","science"]:
        ymap={r["target_utc"]:int(r[label]) for r in read("D5","verify") if r[label]!=""}
        d=sorted(ymap)
        y=np.array([ymap[t] for t in d])
        pred=np.stack([flare.options(days[t],set(),4) for t in d])
        assert pred.shape==(len(y),3,4)
        err=((pred-y[:,None,None])**2).mean(1)
        diff=err[:,3]-err[:,0]
        t=np.array([k[:10] for k in d])
        for key,mask in [("mean",y>=0),("event",y==1),("quiet",y==0)]:
            c,=[r for r in ci if r["label"]==label and r["metric"]==key]
            assert int(c["n"])==mask.sum() and abs(float(c["estimate"])-diff[mask].mean())<1e-10
            checks.extend(stats(label+"_"+key,t[mask],diff[mask]))
    write(out/"flare.csv",checks)


def r1(out):
    v=outcomes(panel(BANK,"fixed-valid24"))
    q=joint_cut(v,5)
    samples=[]
    for year in ["2025","2026"]:
        d=outcomes(panel(BANK,"fixed-year"+year[-2:]))
        def replay(lost):
            idx=position(d,lost)
            return alert_fields(d,d.p[np.arange(len(idx)),idx],q,combined=True),idx
        base,_=replay([])
        assert base.n=={"2025":64,"2026":40}[year]
        for j,g in enumerate(base.events):
            peak=int(d.kp[g].max())
            if peak<21:
                continue
            i=g[0]
            key=next((int(d.ids[k,0]) for k in [i,d.t+i] if d.ids[k,0]>=0),None)
            changed,idx=replay([] if key is None else [key])
            times=dict(onset=str(d.target[i]),last_bin=str(d.target[g[-1]]),
                       peak_thirds=peak,bins=len(g),removed_slot="" if key is None else d.slots[key],
                       calls_switched=int((idx>0).sum()),calls_to_base=int(((idx>0)&(idx==d.length)).sum()))
            details=[]
            for name in ["linear","mlp","fallback"]:
                m=d.models.index(name)
                def notice(ev):
                    h=int(ev.first[0,j,m])
                    return "" if h==-10000 else h
                details.append(dict(**times,service=name,notice_h=notice(base),after_h=notice(changed),
                                    hit=int(base.hit[0,j,m]),after_hit=int(changed.hit[0,j,m]),
                                    changed_alerts=int((base.z[:,:,m]!=changed.z[:,:,m]).sum()),
                                    false_hours_delta=int(changed.hours[0,m]-base.hours[0,m])))
                if name=="fallback":
                    assert details[-1]["changed_alerts"]==0
            track=[]
            for k in g:
                for h,u in [(24,k),(48,k+d.t)]:
                    f=int(d.ids[u,0])
                    b=int(d.ids[u,idx[u]]) if idx[u]<4 else -1
                    track.append(dict(target=d.target[k],lead=h,decision=d.issue[u],
                        slot=d.slots[f] if f>=0 else "Base",
                        after_slot=d.slots[b] if b>=0 else "Base",
                        notice_at_issue=int(h-3*(k-i)),
                        alerting_services=" ".join(m for m in ["linear","mlp","fallback"]
                                if base.z[h//24-1,k,d.models.index(m)]),
                        after_services=" ".join(m for m in ["linear","mlp","fallback"]
                                if changed.z[h//24-1,k,d.models.index(m)])))
            samples.append((peak,str(d.target[i]),details,track))
    assert len(samples)==10
    samples.sort(key=lambda x:(-x[0],x[1]))
    write(out/"events.csv",[r for _,_,group,_ in samples for r in group])
    write(out/"timeline.csv",[dict(onset=t,**row) for peak,t,_,timeline in samples if peak==samples[0][0] for row in timeline])


def protocols(out):
    from collections import defaultdict
    grid=defaultdict(dict)
    for r in rows("unified/stability/out/grid.csv"):
        if r["cost"]!="0":
            continue
        key=r["group"],r["credit"],r["runs"]
        grid[key][r["year"],r["a"],r["b"]]=(int(r["margin"]),int(r["solo"]))
    assert len(grid)==12 and all(len(v)==110 for v in grid.values())
    ref=grid["3","any","2"]
    strict={k:m for k,(m,_) in ref.items() if m}
    added={k:m for k,(m,b) in ref.items() if m and not b}
    assert (len(strict),len(added))==(28,15)
    records=[]
    for (group,credit,runs),d in grid.items():
        def retain(a):
            return sum(d[k][0]*m>0 for k,m in a.items())
        records.append(dict(group_hours=group,credit=credit,runs=runs,
            separate=sum(b!=0 for m,b in d.values()),strict=sum(m!=0 for m,b in d.values()),
            retained_of_28=retain(strict),retained_of_15=retain(added),
            opposite_of_28=sum(d[k][0]*m<0 for k,m in strict.items())))
    write(out/"protocols.csv",records)
    write(out/"retention.csv",[dict(year=k[0],a=k[1],b=k[2],added=int(k in added),margin=m,
         retained_of_12=sum(d[k][0]*m>0 for d in grid.values())) for k,m in strict.items()])
    data=[]
    for r in rows("unified/matrix/out/summary.csv"):
        if (r["task"],r["metric"],r["pct"],r["runs"],r["pool"])==("KP","H","5","2","11") and r["protocol"] in ["original","joint1","joint5","joint10"]:
            data.append({k:r[k] for k in ["period","protocol","pairs","solo","strict"]})
    assert len(data)==8
    write(out/"calibration.csv",data)


if __name__=="__main__":
    out=Path(sys.argv[1])
    out.mkdir(parents=True)
    protocols(out)
    r2(out)
    r1(out)
