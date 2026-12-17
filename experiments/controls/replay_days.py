"""Frozen D5 day-level replays. Run from the full repository with CPU torch and sklearn."""
import os
for k in ("OMP_NUM_THREADS","OPENBLAS_NUM_THREADS","MKL_NUM_THREADS"):
    os.environ[k]="1"
from controlled import *
import csv, json, gzip, hashlib
from types import SimpleNamespace


def refit(path):
    sys.path.insert(0,str(ROOT/"experiments/neural"))
    from models import candidates, torch
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    bank=ROOT/"experiments/fair/days.json.gz"
    raw=gzip.decompress(bank.read_bytes())
    check(hashlib.sha256(raw).hexdigest()=="7d80fdf3697ad36d919f637ab1bdfee0d9e8299520618cd35acbe71a910b66ff","Source")
    data=json.loads(raw)
    x=[];p=[]
    for days in data["panels"].values():
        for d in days.values():
            for cycle,_,_,rows in d["rows"]:
                for v,q in rows[:-1]:
                    x.append(v+[cycle,0])
                    p.append(q[1:])
    results={}
    for tag,screen in [(True,False),(True,True),(False,True)]:
        tr=controlled_split("D5",clock_feature=tag,screen=screen).train
        columns=[]
        for model,seed in [("ridge",0),("boost",0),("mlp",17)]:
            gen=candidates("D5",model,tr,seed)
            next(gen)
            _,f=next(gen)
            columns.append(f(SimpleNamespace(x=np.array(x,dtype=float))))
        z=np.column_stack(columns)
        if not screen:
            errors=np.max(np.abs(z-np.array(p)),axis=0)
            print("reference max errors",errors)
            check(max(errors)<1.e-5,"Mismatched release")
        results[f"{int(tag)}{int(screen)}"]=z
    with path.open("xb") as fp:
        np.savez(fp,**results)


def grade(path,dest):
    sys.path.insert(0,str(ROOT/"experiments/fair"))
    from flare import Daily, NAMES, thresholds, source
    from dp_adapter import bounds,negative
    from transfer import Calendar,Study,fit,outcomes,panel,BANK,dependence,score
    import tempfile
    qkp=fit(outcomes(panel(BANK,"fixed-valid24")),5,False)
    pairs=[]
    rows=[];base={}
    with np.load(path,allow_pickle=False) as z:
        for variant in ["published","10","11","01"]:
            data=source()
            if variant!="published":
                seq=iter(z[variant])
                for days in data["panels"].values():
                    for d in days.values():
                        for _,_,_,opts in d["rows"]:
                            for v,q in opts[:-1]:
                                q[1:]=next(seq).tolist()
                check(next(seq,None) is None,"prediction count")
            q=thresholds(data["panels"]["val"],len(NAMES),5)
            with tempfile.TemporaryDirectory() as tmp:
                _,chosen=score(data,Path(tmp))
            for year in ("2025","2026"):
                st=Daily(year,data["panels"][year],NAMES,q)
                cal=st.calendar
                kp=Study(outcomes(panel(BANK,"fixed-year"+year[-2:])),qkp)
                union=Calendar(set(zip(cal.slots,cal.files)) | set(zip(kp.calendar.slots,kp.calendar.files)))
                linked=dependence(kp,st,chosen,union.rules)
                pairs.append(dict(profile=variant,year=year,chosen=chosen,overlap=len(linked["overlap"]),
                    restored=[(r["kp"],r["flare"],r["example"]["file"]) for r in linked["overlap"] if r["example"]]))
                actions=np.vstack([np.array([prob for _,prob in opts])>q
                    for day in data["panels"][year].values() for _,_,_,opts in day["rows"]])
                if variant=="published":base[year]=actions
                positive=np.vstack([np.array([prob for _,prob in opts])>q
                    for day in data["panels"][year].values() if day["y"]==1 for _,_,_,opts in day["rows"]])
                if variant=="published":base[year,"pos"]=positive
                for j,k in enumerate(NAMES):
                    f=st.base[k]
                    row=dict(profile=variant,year=year,model=k,threshold=q[j],hits=f["hits"],false=f["false"],cap=cal.cap)
                    row.update(states=len(actions),actions_changed=int((actions[:,j]!=base[year][:,j]).sum()))
                    row.update(positive_changes=int((positive[:,j]!=base[year,"pos"][:,j]).sum()))
                    for field in ("hits","false"):
                        p=st.obj[k][field]
                        if field=="false":p=negative(p)
                        v,idx=bounds(p,[cal.cap],limits=[2],cuts=cal.cuts)[cal.cap,2]
                        val=int(v if field=="hits" else -v)
                        check(st.detail(k,idx)[field]==val,"witness replay")
                        row["min_hits" if field=="hits" else "max_false"]=val
                    sets=[set(f["event_leads"]),set(f["false_dates"])]
                    if variant=="published":base[year,k]=sets
                    row["hit_days_changed"],row["false_days_changed"]=[len(a^b) for a,b in zip(sets,base[year,k])]
                    rows.append(row)
    dest.with_suffix(".json").write_text(json.dumps(pairs,indent=2))
    with dest.open("x",newline="") as fp:
        w=csv.DictWriter(fp,fieldnames=rows[0].keys());w.writeheader();w.writerows(rows)


if __name__=="__main__":
    if sys.argv[1]=="fit":refit(Path(sys.argv[2]))
    else:grade(Path(sys.argv[2]),Path(sys.argv[3]))
