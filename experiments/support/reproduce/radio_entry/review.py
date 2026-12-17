"""Replay SpaceWx-Bench's two conditional studies from a single download."""
import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import platform
import subprocess
import sys
from zipfile import ZipFile

HERE=Path(__file__).resolve().parent
PRIOR="0a01bc73b1c5bf3c48ebecde304c9b7db15dbc19ce7e92549fa2d51729cdd5e2"
EXPECTED={
    "bands.csv":"94805ba4fc0c27b09d025dbb82eb00d80210e9a67765af6ee2998d1ff7521b8e",
    "breakdown.csv":"2f7bb70fdab5083ab27e62985e387b7b39640f8bb72c35295cae9a5946c4b426",
    "changed.tex":"1906f4a14e6a8ee9e2b6823a4868bc100e328c51927173e086fe40becab90d89",
    "changed-rows.json":"6ab01b05f037d51cf0c1b4b3565368d0ca74c561935048a91f40875c72540145"
}


def want(ok,k):
    if not ok:
        raise ValueError(k)


def sha(path):
    return sha256(path.read_bytes()).hexdigest()


def read(path):
    return json.loads(path.read_bytes())


def start(a):
    origin=HERE/"SpaceWx-Bench-Paired.zip"
    manifest=HERE/"SHA256SUMS"
    lines=manifest.read_text("ascii").splitlines()
    want(len(lines)==14 and sha(origin)==PRIOR,"Wrong archive")
    seen=set()
    for line in lines:
        digest,name=line.split("  ")
        want(name not in seen and Path(name).name==name and (HERE/name).resolve().parent==HERE and
             sha(HERE/name)==digest,"Check "+name)
        seen.add(name)
    out=a.out.resolve()
    out.mkdir(parents=True)
    kit=out/"kit"
    with ZipFile(origin) as z:
        names=z.namelist()
        want(len(set(names))==len(names)==15 and all(Path(k).name==k and k not in ("",".","..")
             for k in names),"Paired archive members")
        z.extractall(kit)
    env=dict(os.environ,OMP_NUM_THREADS="1",MKL_NUM_THREADS="1",OPENBLAS_NUM_THREADS="1",
             NUMEXPR_NUM_THREADS="1",PYTHONDONTWRITEBYTECODE="1")
    def run(path,*args):
        print("Running",path.name,flush=True)
        log=out/(path.stem+".log")
        with log.open("xb") as fp:
            code=subprocess.run([sys.executable,"-B",path,*args],cwd=out,env=env,
                                stdout=fp,stderr=subprocess.STDOUT).returncode
        want(code==0,"Stopped. See "+str(log))

    base=out/"replay"
    folder=out/"revisions"
    run(kit/"run.py",base,*(["--refit"] if a.refit else []))
    first=read(base/"complete.json")
    want(first["tables"]==31 and first["paper"]==9 and first["independent"]==5124 and
         not first["paired_only"] and first["refit"]==a.refit,"Full replay required")
    run(HERE/"revisions.py",base,folder)
    run(HERE/"check_revisions.py",base,folder,"--receipt",folder/"checked.json")
    run(HERE/"changed_table.py",folder,folder)
    run(HERE/"test_revisions.py",base,folder)
    for key,sig in EXPECTED.items():
        want(sha(folder/key)==sig,"Output "+key)
    receipt=dict(platform=platform.system(),python=platform.python_version(),prior=PRIOR,
                 prior_receipt=sha(base/"complete.json"),manifest=sha(manifest),refit=a.refit,
                 checked=sha(folder/"checked.json"),verified=EXPECTED,tests=sha(out/"test_revisions.log"),
                 csv=first["tables"]+2,paper=first["paper"]+1)
    if a.refit:
        run(HERE/"roundtrip.py",base,out/"standalone")
        standalone=out/"standalone/verified.json"
        current=read(standalone)
        want(current["processes"]==72 and current["checked"]==24096 and
             max(x["maximum"] for x in current["outcomes"].values())<1e-8,"Model submission")
        receipt["trained_submission"]=sha(standalone)
    with (out/"complete.json").open("x",encoding="ascii",newline="\n") as fp:
        fp.write(json.dumps(receipt,sort_keys=True,indent=2)+"\n")
    print("Verified",receipt["csv"],"CSV files and",receipt["paper"],"LaTeX tables.",out/"complete.json")


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("out",type=Path)
    p.add_argument("--refit",action="store_true",help="Also fit the D6 regressions and the independent entrant.")
    start(p.parse_args())
