"""Replay only the test-time version choice. Run from the repository or Compare kit."""
from pathlib import Path
import csv
import sys
import itertools
import numpy as np

EXP = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(EXP / "choice/src"))
from common import HERE, need
from inputs import records, log_odds, view, historical_labels
from train import logistic, booster
from metrics import panel, outcomes, alert_fields

MODELS = ["linear", "hinge", "tree", "fallback"]


def read(path):
    with (EXP / path).open(encoding="utf8", newline="") as f:
        return list(csv.DictReader(f))


def write(out, name, rows):
    with (out / (name + ".csv")).open("x", encoding="utf8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


def shared(out):
    grid = read("unified/stability/out/grid.csv")
    draws = read("unified/time/out/blocks.csv")
    pairs = []
    for r in grid:
        if (r["group"], r["credit"], r["runs"], r["cost"]) != ("3","any","2","0"):
            continue
        l, h, x, y = [int(r[k]) for k in ("low","high","solo_low","solo_high")]
        need(x <= l <= int(r["intact"]) <= h <= y, "bad endpoint ordering")
        sign = int(l > 0) - int(h < 0)
        old = int(x > 0) - int(y < 0)
        row = {k:r[k] for k in ("year","a","b","intact","solo_low","solo_high","low","high")}
        row.update(independent=old, shared=sign, width_saved=y-x-h+l)
        if sign:
            a,b = (r["a"],r["b"]) if sign > 0 else (r["b"],r["a"])
            d, = [z for z in draws if (z["task"],z["metric"],z["period"],z["length"]) ==
                  ("T1","H",r["year"],"27") and {z["a"],z["b"]} == {a,b}]
            need(int(d["draws"]) == 999, "wrong draw count")
            row["retained_of_999"] = int(d["strict_a" if a == d["a"] else "strict_b"])
        else:
            row["retained_of_999"] = ""
        pairs.append(row)
    need(len({(r["year"],r["a"],r["b"]) for r in pairs}) == len(pairs) == 110, "roster")
    write(out, "shared", pairs)


def resample(year,d,predictions,common):
    """Exploratory circular moving blocks. Keep both leads on the same UTC target day."""
    days = d.t // 8
    need(days*8==d.t and all(t.endswith("T00:00:00Z") for t in d.target[:d.t:8]),"day grid")
    rng = np.random.default_rng(19012 + int(year))
    starts = rng.integers(days,size=(999,(days+26)//27))
    sampled = ((starts[:,:,None] + np.arange(27)) % days).reshape(999,-1)[:,:days]
    for label, mask in [("all",np.ones(len(common),bool)),("common",common)]:
        def daily(x):
            return x.reshape(2,days,8,-1).sum((0,2))
        n = daily(mask)[sampled].sum(1)
        totals = []
        for mode in ("issued","last"):
            loss = (predictions[mode]-d.y[:,None])**2 * mask[:,None]
            total = daily(loss)
            totals.append((total.sum(0)/mask.sum(), total[sampled].sum(1)/n))
        (x,dx),(y,dy) = totals
        for i,j in itertools.combinations(range(4),2):
            valid, invalid = x[i]-x[j], y[i]-y[j]
            a,b = dx[:,i]-dx[:,j], dy[:,i]-dy[:,j]
            lo,hi = np.quantile(b-a,[.025,.975])
            yield dict(year=year,sample=label,a=MODELS[i],b=MODELS[j],
                       issued_gap=valid,last_gap=invalid,shift=invalid-valid,lo=lo,hi=hi,
                       strict_flip=int(valid*invalid<0),same_two_signs=int(((valid*a>0)&(invalid*b>0)).sum()),
                       any_flip=int((a*b<0).sum()),draws=len(a))


def run(out):
    out.mkdir(parents=True)
    shared(out)
    alarms = {r["model"]:r for r in read("unified/matrix/out/alarm.csv")
              if r["protocol"]=="joint5" and r["task"]=="KP"}
    ref = {(r["period"],r["model"]):r for r in read("unified/matrix/out/intact.csv")
           if r["protocol"]=="joint5" and r["task"]=="KP"}
    q = np.array([[float(alarms[m][k]) for m in MODELS] for k in ["q24","q48"]])
    train = view("fixed","train")
    y = (historical_labels(train) >= 15).astype(float)
    versions = records("header")
    coverage, results, ranks, blocks = [], [], [], []
    for year in ["2025", "2026"]:
        key = "year" + year[-2:]
        name = "fixed-" + key
        d = panel(HERE / "bank", name)
        valid = view("fixed",key)
        mod = panel(HERE / "bank", name + "-modified")
        need(np.array_equal(mod.target,d.target) and np.array_equal(mod.issue,d.issue), "unaligned")
        need(np.array_equal(valid.issue,d.issue) and np.array_equal(valid.ids,d.ids), "wrong view")
        ix = [d.models.index(m) for m in MODELS]
        d.m = len(ix)
        predictions, masks = {}, {}
        for mode in ["issued","archive","last"]:
            values = np.full(len(d.issue),np.nan)
            future = np.zeros(len(values),bool)
            changed = future.copy()
            for i,(t,u) in enumerate(zip(d.target,d.issue)):
                eligible = [v for v in versions[t] if mode=="last" or
                            max(v[:3 if mode=="archive" else 2]) <= u]
                file = None
                if eligible:
                    slot,printed,modified,k,file = eligible[0]
                    future[i] = max(slot,printed) > u
                    values[i] = k / 3
                def source(bank):
                    j = bank.ids[i,0]
                    return bank.files[j] if j >= 0 else None
                changed[i] = file != source(d)
                if mode != "last":
                    need(file == source(d if mode=="issued" else mod), "bad version join")
            covered = masks[mode] = np.isfinite(values)
            pred = np.tile(d.p[:, -1, -1, None], (1,4))
            for j,h in enumerate([24,48]):
                which = d.lead == h
                test = which & covered
                sl = slice(j*len(y),(j+1)*len(y))
                ok = train.ids[sl,0] >= 0
                x = train.x[sl,0][ok]
                features = np.c_[log_odds(valid.native[test]), values[test]]
                for k,m in enumerate(MODELS[:3]):
                    pred[test,k] = (booster(x,y[ok],features) if m=="tree"
                                    else logistic(x,y[ok],features,m)[0])
                coverage.append(dict(year=year,mode=mode,lead=h,calls=int(which.sum()),
                    covered=int(test.sum()),changed=int(changed[which].sum()),
                    after_issue=int(future[which].sum()),new_coverage=int((test & ~masks["issued"]).sum())))
            if mode!="last":
                np.testing.assert_allclose(pred,(d if mode=="issued" else mod).p[:,0,ix],
                                           atol=1e-10,rtol=0)
                need(not future.any(), "future version")
            predictions[mode] = pred
        outcomes(d)
        common = np.logical_and.reduce(list(masks.values()))
        blocks.extend(resample(year,d,predictions,common))
        for mode,p in predictions.items():
            e = alert_fields(d,p,q,combined=True)
            brier = (p-d.y[:,None])**2
            stats = dict(hits=e.hit[0].sum(0), false_hours=e.hours[0],
                         brier=brier.mean(0), common_brier=brier[common].mean(0))
            if mode=="issued":
                original = stats
                before = e
            for k,m in enumerate(MODELS):
                if mode=="issued":
                    r = ref[year,m]
                    need((stats["hits"][k], stats["false_hours"][k]) ==
                         (int(r["hits"]),int(r["false"])), "check published totals")
                results.append(dict(year=year,mode=mode,model=m,calls=len(p),common=int(common.sum()),
                    events=e.n,**{u:a[k] for u,a in stats.items()},
                    calls_changed=int((abs(p[:,k]-predictions["issued"][:,k])>1e-10).sum()),
                    gained=int((e.hit & ~before.hit)[0,:,k].sum()),
                    lost=int((~e.hit & before.hit)[0,:,k].sum())))
            if mode=="issued":
                continue
            for metric,values in stats.items():
                for a,b in itertools.combinations(range(4),2):
                    def direction(v):
                        delta = float(v[a]-v[b])*(1 if metric=="hits" else -1)
                        return 0 if abs(delta)<1e-12 else int(np.sign(delta))
                    old,new = direction(original[metric]),direction(values)
                    ranks.append(dict(year=year,mode=mode,metric=metric,a=MODELS[a],b=MODELS[b],
                                      issued_sign=old,new_sign=new,flip=int(old*new==-1),
                                      tie_change=int((old==0)!=(new==0))))
    write(out, 'blocks', blocks)
    for name,rows in zip(["coverage","scores","directions"],[coverage,results,ranks]):
        write(out,name,rows)
    print("Verified issued and archive probabilities and joint event scores. Last is invalid for forecasting.")


if __name__ == "__main__":
    run(Path(sys.argv[1]))
