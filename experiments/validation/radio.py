"""D6 paired controls, with no use of hidden observations as input."""
from pathlib import Path
import csv, os, sys, math
for key in ("OPENBLAS_NUM_THREADS","MKL_NUM_THREADS","OMP_NUM_THREADS"):
    os.environ[key]="1"
import numpy as np
EXP=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(EXP.parent))
from spacewx import load_dataset
from spacewx.core import read
from spacewx.paired.models import issue


def write(path, rows):
    with path.open("x",newline="") as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


def stats(name,dates,x):
    # Missing dates have zero influence, not zero loss. The mean uses observed days only.
    t=np.asarray(dates,dtype="datetime64[D]").astype(int)
    t-=min(t)
    assert len(set(t))==len(t)==len(x) and np.isfinite(x).all()
    n=len(t)
    avg=x.mean()
    z=np.zeros(max(t)+1)
    z[t]=x-avg
    for lag in [7,27,54]:
        var=z@z+2*sum((1-h/(lag+1))*(z[h:]@z[:-h]) for h in range(1,lag+1))
        se=np.sqrt(max(var,0))/n
        leave=[x[t//lag!=k].mean() for k in set(t//lag)]
        yield dict(contrast=name,days=n,lag=lag,estimate=avg,se=se,lo=avg-1.96*se,hi=avg+1.96*se,
                   p=math.erfc(abs(avg)/(math.sqrt(2)*se)) if se else "",
                   blocks=len(leave),omit_low=min(leave),omit_high=max(leave))


def models(name,X,y):
    if name.endswith("_delta"):
        # Post-hoc level-shift check. Predict a change relative to the known current flux.
        for key,pred,test in models(name[:-6],X,y-X[0][:,0]):
            yield key,pred+X[1][:,0],test+X[2][:,0]
        return
    a,v,b=X
    mu=np.nanmean(a,axis=0)
    def expand(x):
        return np.c_[np.where(np.isfinite(x),x,mu),np.isfinite(x)]
    mean=expand(a).mean(0)
    scale=expand(a).std(0)
    scale[scale<1e-8]=1
    x,w,t=[(expand(u)-mean)/scale for u in X]
    if name=="ridge":
        for alpha in [.001,.1,1.]:
            beta=np.linalg.solve(x.T@x/len(x)+alpha*np.eye(x.shape[1]),x.T@(y-y.mean())/len(x))
            yield alpha,y.mean()+w@beta,y.mean()+t@beta
    elif name=="hist":
        from sklearn.ensemble import HistGradientBoostingRegressor
        for leaves in [7,15,31]:
            f=HistGradientBoostingRegressor(max_leaf_nodes=leaves,learning_rate=.06,
                    max_iter=100,early_stopping=False,random_state=17).fit(x,y)
            yield leaves,f.predict(w),f.predict(t)
    else:
        from sklearn.neural_network import MLPRegressor
        seeds=(17,43,101)
        nets=[MLPRegressor(hidden_layer_sizes=(32,16),batch_size=128,learning_rate_init=.002,
                random_state=np.random.RandomState(seed),early_stopping=False) for seed in seeds]
        for epoch in range(1,81):
            for f in nets:
                f.partial_fit(x,(y-y.mean())/y.std())
            if epoch in [20,40,80]:
                def ensemble(u):
                    return y.mean()+y.std()*np.mean([f.predict(u) for f in nets],axis=0)
                yield epoch,ensemble(w),ensemble(t)


def main(out,extra):
    out.mkdir(parents=True)
    ds=load_dataset("D6").split()
    parts=ds.train,ds.val,ds.test
    history={}
    for p in parts:
        for k,val in zip(p.issue,p.x[:,0]):
            day=np.datetime64(k[:10],"D").astype(int)
            assert np.isclose(history.setdefault(day,val),val,equal_nan=True)
    roster=sorted(set(k for k,*_ in issue("D6")[2]))
    assert len(roster)==981
    date=np.array([x[:10] for x in roster])
    predictions={}
    choices=[]
    for h in [21,45,69]:
        indices=[]
        for p in parts:
            j=np.flatnonzero((p.x[:,-1]==h)&np.isfinite(p.x[:,0])&np.isfinite(p.x[:,1]))
            if p is ds.test:
                where={p.issue[i]:i for i in j}
                j=np.array([where[u] for u in roster])
            indices.append(j)
        def feature(p,j,setting,added):
            x=p.x[j][:,[0,2]+[1]*added]
            now=p.issue[j].astype("U10").astype("datetime64[D]").astype(int)
            target=p.target[j].astype("U10").astype("datetime64[D]").astype(int)
            if setting=="short":
                return x
            lookup=(now[:,None]-np.arange(1,28) if setting=="long" else
                    target[:,None]-int(setting[1:]))
            assert (lookup<now[:,None]).all()
            return np.c_[x,[[history.get(k,np.nan) for k in row] for row in lookup]]
        for setting in ["short","long","t21","t27","t33"]:
            for add in (0,1):
                X=[feature(p,j,setting,add) for p,j in zip(parts,indices)]
                for name in (["ridge","hist","mlp","hist_delta","mlp_delta"] if extra and setting in ["short","long"] else ["ridge"]):
                    candidates=[]
                    for opt,val,test in models(name,X,ds.train.y[indices[0]]):
                        loss=np.mean(abs(val-ds.val.y[indices[1]]))
                        candidates.append((loss,opt,test))
                    loss,opt,test=min(candidates,key=lambda a:a[:2])
                    choices.append(dict(model=name,lead=h,history=setting,bulletin=add,
                        train=len(X[0]),validation=len(X[1]),setting=opt,val_mae=loss))
                    predictions[name,setting,add,h]=(test,ds.test.target[indices[2]])
        print("Sealed lead",h,flush=True)
    truth={x["target_utc"]:float(x["flux"]) for x in read("D6","verify") if x["flux"]}
    errors={k:abs(pred-[truth[t] for t in targets]) for k,(pred,targets) in predictions.items()}
    report,checks=[],[]
    for name in sorted({k[0] for k in predictions}):
        gains={}
        for setting in (["short","long","t21","t27","t33"] if name=="ridge" else ["short","long"]):
            a,b=[np.stack([errors[name,setting,added,h] for h in (21,45,69)]) for added in (0,1)]
            gains[setting]=(a-b).mean(0)
            for i,h in enumerate([21,45,69,"all"]):
                left,right=(a[i],b[i]) if i<3 else (a,b)
                report.append(dict(model=name,history=setting,lead=h,days=len(date),
                                   without=left.mean(),with_forecast=right.mean(),gain=(left-right).mean()))
            checks.extend(stats(name+"_"+setting,date,gains[setting]))
        if name=="ridge":
            paired=np.mean([errors[name,"t27",0,h]-errors[name,"t21",0,h] for h in [21,45,69]],0)
            checks.extend(stats("without_forecast_t27_minus_t21",date,paired))
            for lag in ["t21","t27","t33"]:
                delta=np.mean([errors[name,"short",0,h]-errors[name,lag,0,h] for h in [21,45,69]],0)
                checks.extend(stats("without_forecast_short_minus_"+lag,date,delta))
        checks.extend(stats(name+"_attenuation",date,gains["short"]-gains["long"]))
    with (EXP/"resource/tests/summary.csv").open(encoding="utf8") as f:
        refs=list(csv.DictReader(f))
    for setting,lag in [("short","0"),("long","27")]:
        expected,=[r for r in refs
                   if r["lag"]==lag and r["model"]=="1" and r["lead"]=="pool"]
        actual,=[r for r in report if (r["model"],r["history"],r["lead"])==("ridge",setting,"all")]
        assert abs(float(expected["gain"])-actual["gain"])<1e-8
    write(out/"radio.csv",report)
    write(out/"radio_fit.csv",choices)
    write(out/"radio_checks.csv",checks)


if __name__=="__main__":
    main(Path(sys.argv[1]),"--nonlinear" in sys.argv)
