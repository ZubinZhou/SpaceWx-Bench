"""Byte-level comparison of specified scientific outputs across platforms.

System and provenance receipts are deliberately kept in complete.json. They
include platform and interpreter details. No numbers are rounded on this path.
"""
from hashlib import sha256
import json
from pathlib import Path


def need(ok, text):
    if not ok:
        raise ValueError(text)


def read(f):
    return json.loads(f.read_bytes())


def digest(f):
    return sha256(f.read_bytes()).hexdigest()


def ledger(root, refit=False):
    current = root/"study"
    previous = root/"paired/run"
    b = previous/"replay/base"
    data = {}
    def add(group,k,f):
        item = group+"/"+k
        need(item not in data,"Duplicate "+item)
        data[item]=digest(f)
    scores = read(b/"scores/tables.json")
    need(len(scores)==25,"Paired score count")
    for k, info in scores.items():
        path = b/"scores"/k
        need(path.suffix==".csv" and digest(path)==info["sha256"],"Score changed")
        add("paired",k,path)
    for tag,folder,n in (("delivery",b/"delivery",4),("second",previous/"replay/second",2),
                         ("revisions",previous/"revisions",2)):
        files = sorted(folder.glob("*.csv"))
        need(len(files)==n,tag)
        for f in files:
            add("paired",tag+"/"+f.name,f)
    for folder,n in ((b/"paper",8),(previous/"replay/second",1),(previous/"revisions",1),(root/"tables",4)):
        files=sorted(folder.glob("*.tex"))
        need(len(files)==n,"Table count")
        for f in files:
            add("tables",f.name,f)
    for k,expected in read(current/"complete.json")["files"].items():
        need(digest(current/k)==expected,"Changed study output")
        add("study",k,current/k)
    for p in (root/"cases").rglob("*.json"):
        add("cases",p.relative_to(root/"cases").as_posix(),p)
    for tag,path in (("prior", root/("models/prior" if refit else "paired/trial")),
                     ("history",root/"models/history"),("independent",root/"models/independent")):
        files = sorted((path/"entrant").rglob("*.csv"))
        need(len(files)==20,"Model outputs")
        for file in files:
            add("models",tag+"/"+file.relative_to(path/"entrant").as_posix(),file)
    counts={group:sum(k.startswith(group+"/") for k in data)
            for group in ("paired","tables","study","cases","models")}
    need(counts==dict(paired=33,tables=14,study=30,cases=10,models=60),"Incomplete inventory")
    return dict(counts=counts,files=data)
