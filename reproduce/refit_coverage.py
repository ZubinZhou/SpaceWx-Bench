"""Recreate the two D2 update views and fit all four trees in each without viewing test labels.

The scoring pass is a separate command. See coverage-check.md and the source notes.
"""
import os
for key in ("OMP_NUM_THREADS","OPENBLAS_NUM_THREADS","MKL_NUM_THREADS","NUMEXPR_NUM_THREADS"):
    os.environ[key] = "1"

from argparse import ArgumentParser
from datetime import datetime, timedelta
from hashlib import sha256
import io
import json
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parent
CLOCKS = "872350cca5abb0d005d0ac7a9326dda10512ba5a89a6fdd620d97e6a1bc1ccb2"
YEARS = "249172671cb598b6c96defc61a403c46bcfe85e421dd37ff040aafd522a5bf63"
NOTE = "2057e6ad35e0ddad311018b5f92ad6fd336e30bb8160938f403f65fe4b6331bc"
EPOCH = datetime(1963,1,1)
OPTIONS = dict(max_iter=80, learning_rate=.05, min_samples_leaf=20, max_bins=64, max_leaf_nodes=15,
               early_stopping=False, random_state=0, l2_regularization=1.)
TARGETS = ("Dst","Kp","entry","occupancy")
ARMS = ("h48_24D","h48_24W")


def need(ok,why):
    if not ok:
        raise ValueError(why)


def sha(path):
    return sha256(path.read_bytes()).hexdigest()


def write(path,obj):
    with path.open("x",encoding="ascii",newline="\n") as f:
        f.write(json.dumps(obj,indent=2,sort_keys=True,allow_nan=False)+"\n")


def doc(f):
    return json.loads(f.read_bytes())


def fingerprint(arr):
    a = np.array(arr,copy=True,order="C")
    if a.dtype.kind=="f":
        a[np.isnan(a)] = np.nan
    return sha256(a.tobytes()).hexdigest()


def hour(y,m=1,d=1):
    return 24*(datetime(y,m,d)-EPOCH).days


def iso(idx):
    return (EPOCH+timedelta(hours=int(idx))).strftime("%Y-%m-%dT%H:%M:%SZ")


def series(a):
    need(sha(a.calendar)==CLOCKS and sha(a.years)==YEARS and
         sha(HERE/"coverage-check.md")==NOTE,"Supply the original time and version files.")
    years = doc(a.years)
    if a.stage=="score":
        selected = range(1974,a.last+1)
    else:
        selected = range(1963,a.last+1)
    pieces = []
    for y in selected:
        path = a.input/("omni2_2026_Jan-Sep.dat" if y==2026 else f"omni2_{y}.dat")
        b = path.read_bytes()
        need(sha256(b).hexdigest()==years[str(y)],f"Source version {y}")
        stop = datetime(2026,10,1) if y==2026 else datetime(y+1,1,1)
        times = np.arange((stop-datetime(y,1,1)).days*24)
        arr = np.loadtxt(io.BytesIO(b),dtype="<f8",usecols=[0,1,2,40,24,23,16,8,38])
        need(len(arr)==len(times) and np.all(arr[:,0]==y)
             and np.array_equal(arr[:,1],times//24+1) and np.array_equal(arr[:,2],times%24),"Hour keys")
        pieces.append(arr[:,3:])
    raw = np.vstack(pieces)
    for j,v in enumerate((99999,9999,999.9,999.9,999.9)):
        raw[raw[:,j]==v,j] = np.nan
    need(np.isfinite(raw[:,0]).all(),"Dst coverage")
    kp = np.rint(.3*raw[:,5])
    need(np.array_equal(np.rint(kp*10/3),raw[:,5]) and np.all((kp>=0)&(kp<=27))
         and not np.ptp(kp.reshape(-1,3),axis=1).any(),"Kp")
    raw[:,5] = kp/3
    return raw,hour(selected.start)


def keys(y):
    release = hour(y-1,12,5)
    train = np.arange(hour(y-11,1,4),release,3,dtype="<i8")
    train = train[train+4<release]
    evaluation = np.arange(hour(y,1,4),hour(2026,10) if y==2026 else hour(y+1),3,dtype="<i8")
    need(train[-1]+4<release<evaluation[0]-72,"Fold")
    return train,release,evaluation


def inputs(data,t):
    # Issue u=t-h. First and last hourly starts are u-25 and u-2, inclusive.
    windows = []
    for h in (72,48,24):
        issued = t-h
        idx = issued[:,None]-np.arange(25,1,-1)
        need(idx.min()>=0 and idx.max()<len(data) and np.all(idx[:,-1]+2==issued),"Late input")
        windows.append(data[idx,:5].transpose(0,2,1))
    return np.concatenate(windows,axis=2)


def design(z,side):
    # Channel by channel, concatenate the old data and any permitted update.
    cols = []
    for field in range(5):
        last = 72 if (field==0)==(side=="h48_24D") else 48
        cols.append(z[:,field,24:last])
    return np.asfortranarray(np.hstack(cols))


def outcomes(data,t):
    need(t.min()>=48 and t.max()+3<=len(data),"Label range")
    # A crossing is eligible exactly when there is no low Dst in the preceding 24 bins.
    active = data[:,0]<=-50
    hit = np.flatnonzero(active)
    first = hit[np.diff(hit,prepend=-100)>24]
    idx = t[:,None] - np.arange(24,0,-1)
    entry = np.isin(idx,first).any(axis=1)
    occupied = active[idx].any(axis=1)
    return np.column_stack([data[t,0],data[t,5],entry,occupied])


def train(a,raw):
    from sklearn import __version__ as version
    from sklearn.ensemble import HistGradientBoostingRegressor, HistGradientBoostingClassifier
    from threadpoolctl import threadpool_limits
    need(version=="1.7.2" and np.__version__=="2.2.6","Use the pinned refit environment.")
    clocks = doc(a.calendar)
    config = dict(sources=YEARS,calendar=CLOCKS,plan=NOTE,method=OPTIONS,numpy=np.__version__,
                  sklearn=version,code=sha(Path(__file__)),last=a.last,targets=list(TARGETS),views=list(ARMS))
    if a.resume:
        need(doc(a.out/"config.json")==config and not (a.out/"sealed.json").exists(),"Different run")
    else:
        a.out.mkdir(parents=True,exist_ok=False)
        write(a.out/"config.json",config)
    files = {}
    for y in range(1975,a.last+1):
        ref = clocks[str(y)]
        tr,cut,te = keys(y)
        need(fingerprint(tr)==ref["fit_keys"] and fingerprint(te)==ref["test_keys"]
             and iso(tr[-1]+4)==ref["train_release"] and iso(cut)==ref["cut"]
             and iso(te[0]-72)==ref["first_issue"],"Key mismatch")
        folder = a.out/str(y)
        record = folder/"completed.json"
        path = folder/"pair.npy"
        if record.exists() and a.resume:
            hold = doc(record)
            need(sha(path)==hold["prediction"] and hold["config"]==sha(a.out/"config.json")
                 and hold["year"]==y,"Do not overwrite an incomplete fold.")
        else:
            folder.mkdir()
            training = inputs(raw[:cut,:5],tr)
            labels = outcomes(raw[:cut],tr)
            test = inputs(raw[:te[-1]-25,:5],te)
            need(fingerprint(training)==ref["fit_inputs"] and fingerprint(labels)==ref["train_labels"]
                 and fingerprint(test)==ref["test_inputs"],"Calendar mismatch")
            pp = np.empty((len(te),2,4),dtype="<f8")
            for k,name in enumerate(ARMS):
                x = design(training,name)
                z = design(test,name)
                need(x.shape[1]==ref["columns"][name] and fingerprint(z)==ref["test_views"][name],"View")
                with threadpool_limits(limits=1):
                    for j in range(4):
                        if j<2:
                            est = HistGradientBoostingRegressor(loss="squared_error",**OPTIONS)
                        else:
                            est = HistGradientBoostingClassifier(loss="log_loss",**OPTIONS)
                        est.fit(x,labels[:,j])
                        pp[:,k,j] = est.predict(z) if j<2 else est.predict_proba(z)[:,1]
            need(np.isfinite(pp).all() and np.all((pp[:,:,2:]>=0)&(pp[:,:,2:]<=1)),"Prediction")
            with path.open("xb") as fp:
                np.save(fp,pp,allow_pickle=False)
            write(record,dict(year=y,config=sha(a.out/"config.json"),prediction=sha(path),
                              fit=len(tr),test=len(te),training_release=iso(tr[-1]+4),cutoff=iso(cut)))
            print("Fit",y,len(te),sha(path)[:16],flush=True)
        files[str(y)]=sha(record)
    write(a.out/"sealed.json",dict(config=sha(a.out/"config.json"),annual=files))
    print("Sealed",len(files),sha(a.out/"sealed.json"),flush=True)


def binned(shape,indices,cols):
    pos = np.ravel_multi_index(indices,shape)
    size = int(np.prod(shape))
    return np.column_stack([np.bincount(pos,weights=v,minlength=size) for v in cols]).reshape(*shape,len(cols))


def summarize(a,raw,start):
    key = a.out/"sealed.json"
    status = doc(key)
    n = a.last-1974
    cfg = doc(a.out/"config.json")
    need(cfg==dict(sources=YEARS,calendar=CLOCKS,plan=NOTE,method=OPTIONS,numpy="2.2.6",
                   sklearn="1.7.2",code=sha(Path(__file__)),last=a.last,targets=list(TARGETS),views=list(ARMS))
         and sha(a.out/"config.json")==status["config"]
         and cfg["last"]==a.last and len(status["annual"])==n,"Unsealed or different")
    counts = np.zeros((n,8),dtype="<i8")
    events = np.zeros((n,8,2),dtype="<i8")
    sums = np.zeros((n,8,2,4),dtype="<f8")
    arrays = {k:[] for k in ("tree","wind","vector")}
    for y in range(1975,a.last+1):
        j = y-1975
        fold = a.out/str(y)
        phase = fold/"completed.json"
        receipt = doc(phase)
        p = fold/"pair.npy"
        need(sha(phase)==status["annual"][str(y)] and receipt["config"]==status["config"]
             and receipt["year"]==y and receipt["prediction"]==sha(p),"Unverified fold")
        pred = np.load(p,allow_pickle=False)
        t = keys(y)[2]-start
        need(pred.shape==(len(t),2,4) and len(t)==receipt["test"] and np.isfinite(pred).all()
             and np.all((pred[:,:,2:]>=0)&(pred[:,:,2:]<=1)),"Prediction range and shape")
        z = inputs(raw,t)
        outcomes_y = outcomes(raw,t)
        losses = (outcomes_y[:,None,:]-pred)**2
        covered = np.isfinite(z).reshape(len(t),5,3,24)
        scalar = covered[:,1:,1:].sum(axis=(1,3))
        hours = covered[:,1:,1:].all(axis=1).sum(axis=-1)
        bits = np.packbits(covered.all(axis=(1,3)),axis=1)[:,0]>>5
        for b in range(8):
            keep = bits==b
            counts[j,b] = keep.sum()
            events[j,b] = outcomes_y[keep,2:].sum(axis=0)
            sums[j,b] = losses[keep].sum(axis=0)
        block = (t+start-hour(y))//(24*28)
        which = (outcomes_y[:,3]*2-outcomes_y[:,2]).astype(int)
        recent = (z[:,0,48:]<=-50).any(axis=1).astype(int)
        ones = np.ones(len(t))
        arrays["tree"].append(binned((14,4,2,3),(block,bits%4,recent,which),
                                     [ones,*losses[:,:,2:].reshape(len(t),4).T]))
        ids = np.digitize(scalar,[1,25,49,73,96])
        values = [ones,*outcomes_y[:,2:].T,*(losses[:,0,2:]-losses[:,1,2:]).T,*hours.T]
        arrays["wind"].append(binned((14,6,6),(block,*ids.T),values))
        full = scalar.min(1)==96
        some = scalar.min(1)>0
        whole = hours.min(1)>0
        rich = hours.min(1)>=18
        masks = (full,~full,some&~full,~some,whole&~full,~whole,rich&~full,~rich,
                 rich,whole,some,np.ones(len(t),bool))
        arrays["vector"].append(np.stack([binned((14,),(block[keep],),[v[keep] for v in values])
                                          for keep in masks],axis=1))
    return counts,events,sums,{k:np.stack(v) for k,v in arrays.items()}


def audit(a,raw,start):
    cnt,evt,err,cells = summarize(a,raw,start)
    years = a.last-1974
    need(sha(a.losses)=="9cfa37217bfc465587d7bf791dd11b7934c809d18d2366f7f6f0ad2e6144862a","Loss panel")
    with np.load(a.losses,allow_pickle=False) as data:
        n0 = data["subset_n"][:years,:8]
        t0 = data["subset_events"][:years,:8]
        e0 = data["subset_sq"][:years,:8,0,6:8,:]
    need(np.array_equal(cnt,n0) and np.array_equal(evt,t0),"Incorrect dates or labels")
    ref = {"tree":"9dfc9f4f57157881a0aa37895b0c1e124350232d5bf6ffc204ab969483b32f1f",
           "wind":"2bea031ab10ab177524f2881ac7a171616c6a4d542854b9bdbf1b4c19a9e7357",
           "vector":"83838ac032e7a2fa5e4031560ce597c7ec028444f22cab7aa564975726f8500f"}
    result = {}
    status = True

    def compare(name,current,held,tol):
        nonlocal status
        need(current.shape==held.shape,name)
        gap = float(np.abs(current-held).max())
        same = fingerprint(current)==fingerprint(held)
        status &= gap<=tol
        result[name] = dict(cells=int(held.size),cells_full_years=int(held[:51].size),tolerance=tol,
                            data_equal=same,max_error=gap,changed=int(np.count_nonzero(current!=held)),
                            actual=fingerprint(current),reference=fingerprint(held))

    for j,k in enumerate(TARGETS):
        compare(k,err[...,j],e0[...,j],1e-6 if j<2 else 1e-8)
    for name,values in cells.items():
        f = a.cells/(name+".npy")
        need(sha(f)==ref[name],"Reference identity")
        held = np.load(f,allow_pickle=False)[:years]
        need(np.array_equal(values[...,0],held[...,0]),"Coverage counts")
        if name!="tree":
            need(np.array_equal(values[...,[1,2,5,6]],held[...,[1,2,5,6]]),"Event or full-hour counts")
        compare(name,values,held,1e-8)
    proof = dict(script=sha(Path(__file__)),scope=NOTE,input_manifest=YEARS,calendar=CLOCKS,
                 seal=sha(a.out/"sealed.json"),numerical=status,comparisons=result,
                 fits=years*2*4,forecasts=int(cnt.sum())*8,targets=int(cnt.sum()),through=a.last,
                 coverage_counts=int(cnt.size),event_counts=int(evt.size),exact_counts=True)
    write(a.receipt,proof)
    print("Refit targets",proof["targets"],"forecasts",proof["forecasts"],sha(a.receipt))
    print("Maxima",{k:v["max_error"] for k,v in result.items()})
    need(status,"Discrepancy retained in the receipt. Preserve the original panel.")


if __name__=="__main__":
    p = ArgumentParser(description=__doc__)
    p.add_argument("stage",choices=("fit","score"))
    p.add_argument("input",type=Path)
    p.add_argument("out",type=Path)
    p.add_argument("--receipt",type=Path)
    p.add_argument("--resume",action="store_true",help="Continue an unsealed fit from completed folds.")
    p.add_argument("--last",type=int,default=2025,choices=(2025,2026))
    base = PROJECT/"experiments/refresh"
    p.add_argument("--years",type=Path,default=base/"years.json")
    p.add_argument("--calendar",type=Path,default=base/"data/panel/clocks.json")
    p.add_argument("--losses",type=Path,default=base/"data/panel/losses.npz")
    p.add_argument("--cells",type=Path,default=PROJECT/"experiments/increment/data")
    a=p.parse_args()
    data,start=series(a)
    if a.stage=="fit":
        need(start == 0 and a.receipt is None,"Fit needs all training years")
        train(a,data)
    else:
        need(a.receipt is not None and not a.receipt.exists() and not a.resume,"Give a new --receipt path")
        audit(a,data,start)
