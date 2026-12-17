"""Verify version flags, metadata and scores on the released calendars."""
from controlled import *
import csv, tempfile
HERE = Path(__file__).resolve().parent

def collect(ds, root):
    result = develop(ds, root)[0]
    with (root/"scores/scores.csv").open(newline="") as fh:
        for r in csv.DictReader(fh):
            key = "/".join(r[k] for k in ("period","clock","cycle","lead_h","labels") if k in r)
            yield dict(task=ds.task,panel=key,n=r["verified"],model=result["chosen"],loss=float(r["brier"]))


def check_keys(task,split):
    train = split.train
    if task == "KP":
        lookup = {(r["issue_utc"],r["target_utc"]):r["slot_utc"] for r in read("KP","train")}
        for i,(d,t) in enumerate(zip(train.issue,train.target)):
            if lookup[d,t] in LATE:
                check(not train.mask[i,1],"Late slot")
    else:
        for part in [train,split.val,split.test]:
            check(not part.x[:,-1].any(),"Clock flag")
        for i,d in enumerate(train.target):
            for j in ([2,3] if d.startswith("2023-05-28") else [0,1] if d.startswith("2023-05-29") else []):
                check(not train.mask[i,j],"Late slot")
    check(split.test.y is None and split.test.weight is None,"Test labels")

def run(tmp):
    rows=[]
    for task in COUNTS:
        ref=load_dataset(task).split()
        base=controlled_split(task,screen=False,clock_feature=True)
        ds=Controlled(task)
        check_keys(task,ds.split)
        for part in ["train","val","test"]:
            old=getattr(ref,part)
            new=getattr(ds.split,part)
            check(old.audit()==getattr(base,part).audit(),"Original view")
            for field in ["group","issue","target","y","weight"]:
                check(np.array_equal(getattr(old,field),getattr(new,field)),"Calendar or outcome")
            check(np.all(~new.mask|old.mask),"Extra values")
            check((old.mask & ~new.mask).sum()==(COUNTS[task][1] if part=="train" else 0),"Visibility")
        ds.split.export(tmp/(task+"-split"))
        rows.extend(collect(ds,tmp/task))
    check(len(rows)==68,"Reference panels")
    return rows

if __name__=="__main__":
    with tempfile.TemporaryDirectory() as folder:
        rows=run(Path(folder))
    with (HERE/"scores.csv").open(newline="") as fh:
        ref=list(csv.DictReader(fh))
    check(len(ref)==len(rows),"Score count")
    for a,b in zip(rows,ref):
        check(abs(a.pop("loss")-float(b.pop("loss")))<1e-8 and a==b,"Controlled score")
    print("All 68 panels, bulletin keys, labels and splits verified.")
