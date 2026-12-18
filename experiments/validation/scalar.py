"""Target-history controls. Supply the parent directory of three prepared calendars."""
import csv
from dataclasses import replace
from pathlib import Path
import sys
import numpy as np

EXP = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(EXP/"neural"))
from compare import aggregate, panels, load_dataset


def ridge(part,alpha):
    # Same normalization as the previously released matched comparison, including masks.
    w=part.weight
    def mean(x):
        return w@x
    mu=mean(np.nan_to_num(part.x))/np.maximum(mean(part.mask),1e-10)
    def expand(q):
        return np.c_[np.where(q.mask,q.x,mu),q.mask]
    m=mean(expand(part))
    sd=np.sqrt(mean((expand(part)-m)**2))
    sd[sd<1e-8]=1
    def scale(q):
        return (expand(q)-m)/sd
    x=scale(part)
    intercept=w@part.y
    beta=np.linalg.solve(x.T@(x*w[:,None])+alpha*np.eye(x.shape[1]),x.T@(w*(part.y-intercept)))
    return lambda q:intercept+scale(q)@beta


def write(path, rows):
    with path.open("x",newline="") as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


def histories(q):
    return q.x.reshape(len(q.x),24,-1)[:,:,0][:,::-1]


def estimate(s, centered, fallback):
    def convert(q):
        x=histories(q)
        keep=np.isfinite(x[:,0])
        offset=x[keep,0] if centered else np.zeros(sum(keep))
        w=q.weight[keep] if q.weight is not None else None
        return replace(q,x=x[keep]-offset[:,None],
                       y=None if q.y is None else q.y[keep]-offset,
                       weight=None if w is None else w/w.sum(),
                       columns=q.columns[::len(q.columns)//24][::-1],issue=q.issue[keep],
                       target=q.target[keep],group=q.group[keep]),keep,offset
    tr,_,_=convert(s.train)
    v,_,_=convert(s.val)
    b,ok,mu=convert(s.test)
    choices=[]
    for a in [.001,.1,1.]:
        f=ridge(tr,a)
        choices.append((v.weight @ ((f(v)-v.y)**2),a,f))
    loss,a,f=min(choices)
    pred=fallback.copy()
    pred[ok]=f(b)+mu
    return pred,a,loss


def main(home,out):
    out.mkdir(parents=True)
    rows,choices=[],[]
    for k in ["D1","D2","D3"]:
        ds=load_dataset(k,home/k)
        parts=list(ds.splits())
        allp=[]
        for s in parts:
            x=histories(s.test)[:,0]
            rule=np.where(np.isfinite(x),x,s.train.weight@s.train.y)
            p=dict(rule=rule)
            for name in ["classic","nlinear"]:
                p[name],a,loss=estimate(s,name=="nlinear",rule)
                choices.append(dict(task=k,fold=s.fold,model=name,alpha=a,val_mse=loss,
                                    test=len(x),fallback=sum(~np.isfinite(x))))
            if k=="D2":
                assert s.test.columns[-5:-2]==("dst_nt_lag2","speed_kms_lag2","density_cm3_lag2")
                dst,speed,n=s.test.x[:,-5:-2].T
                ok=np.isfinite(dst+speed+n)&(speed>0)&(n>0)
                # Constant proton ram pressure, zero subsequent injection, 26 h propagation.
                correction=7.26*np.sqrt(1.6726219e-6*n[ok]*speed[ok]**2)-11
                tau=2.4*np.exp(9.74/4.69)
                pred=rule.copy()
                pred[ok]=(dst[ok]-correction)*np.exp(-26/tau)+correction
                p["quiet_decay"]=pred
                choices.append(dict(task=k,fold=s.fold,model="quiet_decay",alpha="",val_mse="",
                                    test=len(x),fallback=sum(~ok)))
            allp.append(p)
        pred={m:np.concatenate([x[m] for x in allp])[None] for m in allp[0]}
        for key,records in panels(k,ds,parts).items():
            for x in aggregate(k,records,pred):
                if x["span_days"] in (0,28):
                    print(k,key,x["model"],x["loss"],flush=True)
                rows.append(dict(task=k,panel=key,**x))
    write(out/"scalar.csv",rows)
    write(out/"choices.csv",choices)


if __name__=="__main__":
    main(Path(sys.argv[1]),Path(sys.argv[2]))
