"""Run the standalone predictor through both histories of the public interface.

Use the completed output of the full Paired replay. --verify-only reads an
existing run without invoking a model or writing any files.
"""
import argparse
import csv
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys

HERE=Path(__file__).resolve().parent
MODEL=HERE/"submitted.py"
ORDER=[f"{y}-{h}" for y in (2024,2025,2026) for h in (21,45,69)]
ROLES=(("G",False,False),("Q",True,False),("H",False,True),("P",True,True))
KEY=("target_utc","lead","decision_utc")
OFFICIAL="8ad5fe91244618ceea4e468be0deb39e220015397e84cc824ecbefe9b7a4b658"
VIEWS="4e92e3188e713c215672f86183c3d2308812bb987ba820d1cff2e148c1d7471a"


def need(ok,name):
    if not ok:
        raise ValueError(name)


def sha(p):
    return sha256(p.read_bytes()).hexdigest()


def info(p):
    return json.loads(p.read_bytes())


def write(p,x):
    with p.open("x",encoding="ascii",newline="\n") as fp:
        fp.write(json.dumps(x,indent=2,sort_keys=True,allow_nan=False)+"\n")


def records(p):
    with p.open(encoding="ascii",newline="") as f:
        return list(csv.DictReader(f,strict=True))


def index(p):
    data=records(p)
    out={tuple(r[k] for k in KEY):r for r in data}
    need(len(data)==len(out),"Duplicate prediction")
    return out


def collect(root):
    output={}
    for name,_,_ in ROLES:
        for tag in ORDER:
            for arm in ("base","plus"):
                key=f"{name}/predictions/{tag}/{arm}.csv"
                output[key]=sha(root/key)
    return output


def run(root,official,views):
    root.mkdir(exist_ok=False,parents=True)
    def service(*args):
        subprocess.run([sys.executable,"-B",official,*args],check=True,cwd=root)
    for older in (False,True):
        tasks=root/("prior" if older else "history")
        service("export",views,tasks,*(["--older"] if older else []))
    for name,older,level in ROLES:
        tasks=root/("prior" if older else "history")
        for tag in ORDER:
            for arm in ("base","plus"):
                task=tasks/tag/arm
                dest=root/name/"predictions"/tag/(arm+".csv")
                subprocess.run([sys.executable,"-IBS",MODEL,task,dest,*(["--fit-level"] if level else [])],
                               cwd=task,check=True)
    # Seal all four submission sets before calling the scorer or opening comparison arrays.
    write(root/"seal.json",dict(entrant=sha(MODEL),files=collect(root),folds=VIEWS,scorer=OFFICIAL))
    for name,older,level in ROLES:
        service("score",views,root/name/"predictions",root/name/"scores")


def check(root,source):
    frozen=info(root/"seal.json")
    need(frozen==dict(entrant=sha(MODEL),files=collect(root),folds=VIEWS,scorer=OFFICIAL),"Seal mismatch")
    folder=source/"data/radio"
    archives={}
    for key,token in (("predictions","cfda244622f96ad3a51b18cb255fd8695c48c65fd7edf84d1a9d2c48a92258f2"),
                      ("translated","5d6cbc15432739de035b35b1ad9e862c5eb071993d9e3cbe0b32acb7182723a1")):
        file=folder/(key+".csv")
        need(sha(file)==token,"Archived forecasts")
        archives[key]=index(file)
    report={}
    for name,older,level in ROLES:
        archives_by_key=archives["predictions" if level else "translated"]
        tasks=root/("prior" if older else "history")
        receipts=info(root/name/"scores/receipt.json")
        ids,changes=set(),[]
        shared=0
        for tag in ORDER:
            for mode in ("train","test"):
                left,right=[index(tasks/tag/a/(mode+".csv")) for a in ("base","plus")]
                need(set(left)==set(right),"Roster")
                for key,v in right.items():
                    need("step" in v and {k:x for k,x in v.items() if k!="step"}==left[key],"Field isolation")
                    need(not any(k.startswith("other") for k in v)
                         and ("old1" in v)==older and ("observed" in v)==(mode=="train"),"Feature isolation")
            for arm in ("base","plus"):
                p=root/name/"predictions"/tag/(arm+".csv")
                data=index(p)
                need(set(data)==set(left) and receipts["files"][tag+"/"+p.name]==sha(p),"Scored file")
                for key,v in data.items():
                    need((arm,key) not in ids and v["as_of_utc"]==left[key]["latest_release"]<=key[2],
                         "Key or cutoff")
                    ids.add((arm,key))
                    value=float(v["prediction"])
                    ref=name+("_plus" if arm=="plus" else "")
                    changes.append(abs(value-float(archives_by_key[key][ref])))
                    if left[key]["pair"]=="0":
                        need(value==int(left[key]["x"]),"Missing pair")
                        shared+=1
        file=root/name/"scores/scores.csv"
        panel=records(file)
        need(len(changes)==len(ids)==6024 and shared==126 and len(panel)==36 and max(changes)<1.e-8,
             (name,"D6 agreement",len(changes),max(changes)))
        report[name]=dict(entries=len(ids),held_fallback=shared,maximum=max(changes),summaries=len(panel),
                          scores=sha(file),bands=sha(root/name/"scores/bands.csv"))
    return dict(model=sha(MODEL),driver=sha(Path(__file__)),scorer=OFFICIAL,
                seal=sha(root/"seal.json"),checked=24096,processes=72,outcomes=report)


def main(a):
    base=a.replay.resolve()
    root=a.out.resolve()
    source=base/"base/source/experiments/increment"
    views=base/"base/scores/views"
    official=source/"participant.py"
    need(sha(official)==OFFICIAL and sha(views/"views.json")==VIEWS and info(base/"complete.json")["paper"]==9,
         "Use the full Paired replay")
    if not a.verify_only:
        run(root,official,views)
    result=check(root,source)
    if not a.verify_only:
        write(root/"verified.json",result)
    need(result==info(root/"verified.json"),"Verification receipt")
    print("Checked",result["checked"],"predictions, maximum absolute difference",
          max(r["maximum"] for r in result["outcomes"].values()))


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("replay",type=Path)
    p.add_argument("out",type=Path)
    p.add_argument("--verify-only",action="store_true")
    main(p.parse_args())
