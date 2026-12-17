"""Stream the paired D6 task to a trusted predictor and reuse the official scorer.

The model receives one eligible training set, then only the current test row.
Run in a trusted environment. A subprocess is not a security sandbox.
"""
from argparse import ArgumentParser
import csv
from datetime import datetime, timedelta
from hashlib import sha256
import json
import math
import os
from pathlib import Path
import subprocess
import sys
from threading import Timer
from uuid import uuid4

HERE=Path(__file__).resolve().parent
SCORER="8ad5fe91244618ceea4e468be0deb39e220015397e84cc824ecbefe9b7a4b658"
VIEWS="4e92e3188e713c215672f86183c3d2308812bb987ba820d1cff2e148c1d7471a"
SOURCES="61b4b5381ee5c97cd684437ef6591db48fb2e56683599172ee15670eeb8b9352"
KEY=("target_utc","lead","decision_utc")
FOLDS=tuple(f"{y}-{h}" for y in (2024,2025,2026) for h in (21,45,69))
PAST=("lag1","lag2","lag3","lag4","lag5","lag6","lag7","rot27","rot54")


def require(ok,msg):
    if not ok:
        raise ValueError(msg)


def sha(file):
    return sha256(file.read_bytes()).hexdigest()


def doc(file):
    return json.loads(file.read_bytes())


def save(file,obj):
    with file.open("x",encoding="ascii",newline="\n") as f:
        f.write(json.dumps(obj,sort_keys=True,indent=2,allow_nan=False)+"\n")


def rows(file):
    with file.open(encoding="ascii",newline="") as fp:
        reader=csv.DictReader(fp,strict=True)
        require(len(reader.fieldnames)==len(set(reader.fieldnames)),"Duplicate column")
        yield from reader


def key(row):
    return tuple(row[k] for k in KEY)


def allowed(row,meta,train,lead):
    columns=PAST+(("old1","old2") if meta["older"] else ())
    names=set(KEY)|{"x","pair","latest_release"}|set(columns)|{k+"_absent" for k in columns}
    if train:
        names.update(("observed","label_release"))
    if meta["arm"]=="plus":
        names.add("step")
    require(set(row)==names and all(type(v) is str for v in row.values()),"Unexpected input")
    stamp,h,issued=key(row)
    require(row["pair"] in ("0","1") and row["latest_release"]<=issued<stamp and int(h)==lead and
            datetime.fromisoformat(stamp)-datetime.fromisoformat(issued)==timedelta(hours=lead),"Input clock")
    if train:
        require(row["pair"]=="1" and stamp<row["label_release"]<meta["cutoff"],"Training cutoff")
    else:
        require(issued>meta["cutoff"],"Test origin")


def clock_audit(replay):
    # Even the latest-input timestamp must be obtainable without excluded fields.
    source=replay/"base/scores/menu/sources.csv"
    menu=source.with_name("menu.csv")
    require(sha(source)==SOURCES and sha(menu)=="39a8277da0c1606c477f87533deb7142f3c48d4488d35b5b46fb2df5fdf44ecc",
            "Menu edition")
    seen=set()
    for r,ref in zip(rows(menu),rows(source),strict=True):
        k=key(r)
        require(k==key(ref) and k not in seen,"Provenance")
        seen.add(k)
        for earlier in ((),("old1","old2")):
            times=[ref[field+"_at"] for field in ("current",)+PAST+earlier]
            require(max(times)==r["latest_release"]<=k[2],"Time depends on an omitted field")
    require(len(seen)==4107,"Source calendar")
    return len(seen)*2


def unique(pairs):
    record=dict(pairs)
    require(len(record)==len(pairs),"Duplicate response field")
    return record


def reply(line,row):
    require(line.endswith("\n") and len(line)<2048,"Expected one short JSON answer")
    x=json.loads(line,object_pairs_hook=unique)
    require(type(x) is dict and set(x)=={"key","as_of_utc","prediction"} and
            x["key"]==list(key(row)),"Wrong forecast key")
    stamp=x["as_of_utc"]
    require(type(stamp) is str and stamp==datetime.fromisoformat(stamp).strftime("%Y-%m-%dT%H:%M:%SZ")
            and row["latest_release"]<=stamp<=row["decision_utc"],"Wrong cutoff")
    value=x["prediction"]
    require(type(value) in (int,float) and math.isfinite(value) and math.isfinite(value*value),"Nonfinite answer")
    require(row["pair"]=="1" or value==int(row["x"]),"Wrong fallback")
    return (*key(row),stamp,format(value,".12f"))


def talk(reader,writer,task,train,stream,lead,output):
    # Neither a test roster nor its hash travels in this message.
    writer.write(json.dumps(dict(task=task,train=train),allow_nan=False)+"\n")
    writer.flush()
    answer=json.loads(reader.readline(2048),object_pairs_hook=unique)
    require(type(answer) is dict and list(answer)==["ready"] and answer["ready"] is True,"Not ready")
    previous=task["cutoff"]
    count=0
    for row in stream:
        allowed(row,task,False,lead)
        require(previous<row["decision_utc"],"Out of order")
        previous=row["decision_utc"]
        writer.write(json.dumps(row,allow_nan=False)+"\n")
        writer.flush()
        # Blocking read before even requesting the next record from the iterator.
        output.writerow(reply(reader.readline(2048),row))
        count+=1
    writer.close()
    require(not reader.read(1),"Extra answer")
    return count


def run_worker(program,args,base,timeout,task,train,test,lead,result):
    scratch=base/("worker-"+uuid4().hex)
    scratch.mkdir(mode=0o755 if sys.platform=="win32" else 0o700)
    with result.open("x",encoding="ascii",newline="") as fp:
        out=csv.writer(fp,lineterminator="\n")
        out.writerow((*KEY,"as_of_utc","prediction"))
        proc=subprocess.Popen([sys.executable,"-IB","-u",str(program),*args],
            cwd=scratch,stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True,encoding="ascii",bufsize=1)
        timer=Timer(timeout,proc.kill)
        timer.daemon=True
        try:
            timer.start()
            count=talk(proc.stdout,proc.stdin,task,train,rows(test),lead,out)
            require(proc.wait()==0,"Unsuccessful worker")
        finally:
            timer.cancel()
            if proc.poll() is None:
                proc.kill()
            proc.wait()
            proc.stdout.close()
            if not proc.stdin.closed:
                proc.stdin.close()
    if scratch.resolve()==scratch and not any(scratch.iterdir()):
        scratch.rmdir()
    return count

def issue(executable,args,root,exported,history,timeout):
    manifest=doc(exported/"arms.json")
    require(manifest["views"]==VIEWS and manifest["older"]==history,"Export lock")
    root.mkdir()
    totals={}
    signatures={}
    for tag in FOLDS:
        year,h=map(int,tag.split("-"))
        here=root/tag
        here.mkdir()
        for arm in ("base","plus"):
            source=exported/tag/arm
            meta=doc(source/"task.json")
            task=dict(arm=arm,older=history,cutoff=f"{year-1}-12-05T00:00:00Z")
            require(sha(source/"task.json")==manifest["folds"][tag+"/"+arm] and
                    meta==dict(task,train=sha(source/"train.csv"),test=sha(source/"test.csv")),"Fold")
            train=list(rows(source/"train.csv"))
            for r in train:
                allowed(r,task,True,h)
            require(len(train)=={2024:273,2025:634,2026:995}[year],"Training sample")
            result=here/(arm+".csv")
            n=run_worker(executable,args,here,timeout,task,train,source/"test.csv",h,result)
            require(n=={2024:366,2025:365,2026:273}[year],"Output count")
            name=tag+"/"+result.name
            totals[name]=n
            signatures[name]=sha(result)
    require(len(totals)==18 and sum(totals.values())==6024,"Required schedule")
    return dict(files=signatures,counts=totals,older=history)


def main(a):
    source=a.replay.resolve()
    views=source/"base/scores/views"
    scorer=source/"base/source/experiments/increment/participant.py"
    require(sha(scorer)==SCORER and sha(views/"views.json")==VIEWS and
            doc(source/"complete.json")["paper"]==9,"Use the full replay folder")
    require(a.timeout>0 and math.isfinite(a.timeout),"Worker timeout")
    n=clock_audit(source)
    out=a.out.resolve()
    out.mkdir(parents=True)
    def official(*args):
        subprocess.run([sys.executable,"-B",scorer,*args],cwd=out,check=True)
    model=a.model.resolve() if a.model else HERE/"predict.py"
    if a.ridge_check:
        require(not a.history_only,"The reference test covers both histories")
        jobs={"H":False,"P":True,"G":False,"Q":True}
    else:
        jobs={"entrant":not a.history_only}
    for history in sorted(set(jobs.values())):
        official("export",views,out/("prior" if history else "history"),*(["--older"] if history else []))
    data={}
    identifier=sha(model)
    for name,hist in jobs.items():
        submitted=out/name
        submitted.mkdir()
        data[name]=issue(model,[name] if a.ridge_check else [],submitted/"predictions",
                         out/("prior" if hist else "history"),hist,a.timeout)
    require(sha(model)==identifier,"Model changed")
    seal=dict(source=sha(Path(__file__)),model=identifier,views=VIEWS,scorer=SCORER,
              timestamp_checks=n,entries=data)
    save(out/"seal.json",seal)
    # The official scorer opens verification labels only after this point.
    scores={}
    for name in jobs:
        folder=out/name
        dest=folder/"results"
        official("score",views,folder/"predictions",dest)
        require(doc(dest/"receipt.json")["files"]==data[name]["files"] and len(list(rows(dest/"scores.csv")))==36,
                "Scoring receipt")
        scores[name]=dict(scores=sha(dest/"scores.csv"),bands=sha(dest/"bands.csv"))
    if a.ridge_check:
        locks=doc(HERE/"reference.json")
        for name in jobs:
            require(data[name]["files"]==locks[name]["files"] and scores[name]==locks[name]["scores"],
                    "Different forecasts or scores for "+name)
    elif not a.model and not a.history_only:
        older=source/"base/scores/entrant"
        for k,digest in scores["entrant"].items():
            require(digest==sha(older/"results"/(k+".csv")),"Example "+k)
        for name in data["entrant"]["files"]:
            left=rows(out/"entrant/predictions"/name)
            right=rows(older/"predictions"/name)
            for x,y in zip(left,right,strict=True):
                require(key(x)==key(y) and float(x["prediction"])==float(y["prediction"]),"Example prediction")
    require(doc(out/"seal.json")==seal,"Changed seal")
    result=dict(seal=sha(out/"seal.json"),scores=scores,forecasts=len(jobs)*6024,
                processes=len(jobs)*18,reference=a.ridge_check,custom=bool(a.model))
    save(out/"complete.json",result)
    print("Verified",result["forecasts"],"chronological predictions in",result["processes"],"processes.")


if __name__=="__main__":
    parser=ArgumentParser(description=__doc__)
    parser.add_argument("replay",type=Path,help="The replay subdirectory of a full Review run")
    parser.add_argument("out",type=Path,help="New output directory")
    parser.add_argument("--history-only",action="store_true",help="Omit older forecasts in both arms")
    p=parser.add_mutually_exclusive_group()
    p.add_argument("--model",type=Path,help="Trusted Python model speaking the line protocol")
    p.add_argument("--ridge-check",action="store_true",help="Test all four published designs")
    parser.add_argument("--timeout",type=float,default=300.,help="Time limit in seconds for each worker")
    main(parser.parse_args())
