"""Check the SpaceWx-Bench paper from a single extracted Evidence ZIP."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import shutil
import subprocess
import sys
from zipfile import ZipFile

HERE=Path(__file__).resolve().parent
BOOK="companions/increment/paper/"
PRIOR="companions/increment/paired/SpaceWx-Bench-Paired.zip"
REVIEW="companions/increment/revisions/SpaceWx-Bench-Review.zip"
STREAM="companions/increment/stream/SpaceWx-Bench-Stream.zip"


def check(value,name):
    if not value:
        raise ValueError(name)


def sha(file):
    return sha256(file.read_bytes()).hexdigest()


def read(file):
    return json.loads(file.read_bytes())


def member(root,name):
    path=(root/name).resolve()
    check(path.is_relative_to(root) and not Path(name).is_absolute() and "\\" not in name
          and path==root/name and ".." not in name.split("/"),"Manifest path")
    return path


def unpack(name,out,n):
    with ZipFile(HERE/name) as z:
        keys=z.namelist()
        check(len(set(keys))==len(keys)==n and all(Path(k).name==k and k not in (".","..")
              and not any(v in k for v in ("\\",":","/")) for k in keys),"Nested archive")
        z.extractall(out)


def run(out,mode):
    check(sys.version_info[:2]==(3,11) and sys.implementation.name=="cpython","Use CPython 3.11")
    manifest=read(HERE/"MANIFEST.json")
    files=manifest["files"]
    check(PRIOR in files and "check.py" in files,"Inventory")
    for name,digest in files.items():
        if name!=PRIOR:
            check(sha(member(HERE,name))==digest,"Changed "+name)
    out.mkdir(parents=True)
    # The older archive is distributed once, as a byte-identical member of Review.
    db=out/"data"
    for name in files:
        if name.startswith("companions/") and name!=PRIOR:
            target=member(db,name)
            target.parent.mkdir(exist_ok=True,parents=True)
            shutil.copyfile(HERE/name,target)
    with ZipFile(HERE/REVIEW) as z:
        prior=z.read(Path(PRIOR).name)
        check(sha256(prior).hexdigest()==files[PRIOR],"Paired archive")
        (db/PRIOR).write_bytes(prior)
    paper=db/BOOK
    checks=paper/"verification"
    result=out/"trace"
    subprocess.run([sys.executable,"-IBS",HERE/"reproduce/verify_conditional.py",
                    db/"companions",result],check=True,cwd=out)
    subprocess.run([sys.executable,"-IBS",HERE/"reproduce/test_conditional.py",
                    db/"companions",result/"rejections.json"],check=True,cwd=out)
    for name in ("passed.json","rows.json","rejections.json"):
        check(sha(checks/name)==sha(result/name),"Article trace "+name)
    meta=read(result/"passed.json")
    layout=read(checks/"layout.json")
    check(layout["tex"]["pdf"]==sha(paper/"SpaceWx-Bench-KDD-2027-preview.pdf")
          and meta["paper"]==layout["zip"]==sha(paper/"SpaceWx-Bench-KDD-2027-Overleaf.zip"),
          "Draft identity")
    unpack(REVIEW,out/"review",15)
    unpack(STREAM,out/"stream",9)
    receipt=dict(checker=sha(Path(__file__)),manifest=sha(HERE/"MANIFEST.json"),
                 inputs=len(files),paper=meta["paper"],tables=len(meta["generated"]),
                 rows=meta["rows"],tested=meta["explicit_values"],trace=sha(result/"passed.json"),
                 negative=sha(result/"rejections.json"),mode=mode)
    if mode!="audit":
        refit=mode=="refit"
        path=out/"run"
        subprocess.run([sys.executable,"-B",out/"review/review.py",path,*(["--refit"] if refit else [])],
                       check=True,cwd=out)
        scores=read(path/"complete.json")
        check(scores["refit"]==refit and scores["csv"]==33 and scores["paper"]==10,"Replay")
        subprocess.run([sys.executable,"-IBS",out/"stream/test_stream.py"],check=True,cwd=out)
        subprocess.run([sys.executable,"-B",out/"stream/stream.py",path/"replay",out/"trial",
                        *(["--ridge-check"] if refit else [])],check=True,cwd=out)
        trial=read(out/"trial/complete.json")
        check(trial["forecasts"]==(24096 if refit else 6024) and trial["reference"]==refit,"Entry")
        entry=read(db/"companions/increment/stream/linux.json")["runs"]["trained" if refit else "trial"]
        check(sha(out/"trial/complete.json")==entry["complete"],"Reference stream")
        receipt.update(replay=sha(path/"complete.json"),entry=sha(out/"trial/complete.json"),
                       forecasts=trial["forecasts"],csv=scores["csv"])
    with (out/"complete.json").open("x",encoding="ascii",newline="\n") as fp:
        fp.write(json.dumps(receipt,sort_keys=True,indent=2)+"\n")
    print("Verified",mode,out/"complete.json")


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("out",type=Path,help="Destination that does not exist yet")
    p.add_argument("--mode",choices=("audit","replay","refit"),default="audit")
    a=p.parse_args()
    run(a.out.resolve(),a.mode)
