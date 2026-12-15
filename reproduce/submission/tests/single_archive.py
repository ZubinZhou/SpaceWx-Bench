"""An outside user's check from a single archive. Paths are relative to a fresh expansion."""
import argparse
import hashlib
from importlib.metadata import version, PackageNotFoundError
import json
import os
from pathlib import Path
import platform
import subprocess
import sys
import time
from zipfile import ZipFile


def need(ok,msg):
    if not ok: raise ValueError(str(msg))


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write(path,obj):
    with path.open("xb") as f:
        f.write((json.dumps(obj,sort_keys=True,indent=2)+"\n").encode())


def read(path):
    return json.loads(path.read_bytes())


def expand(file,dest,digest):
    need(not dest.exists() and sha(file)==digest,"Input or destination")
    with ZipFile(file) as z:
        manifest=json.loads(z.read("MANIFEST.json"))
        want=set(manifest["files"])|{"MANIFEST.json"}
        need(len(z.namelist())==len(want)==len(set(z.namelist()))==22 and want==set(z.namelist()),"Release roster")
        for key in z.namelist():
            dst=dest/key
            need(dst.resolve().is_relative_to(dest.resolve()) and not set("\\:")&set(key) and ".." not in key,"Path")
            dst.parent.mkdir(exist_ok=True,parents=True)
            value=z.read(key)
            if key!="MANIFEST.json":
                need(hashlib.sha256(value).hexdigest()==manifest["files"][key],key)
            dst.write_bytes(value)
    return manifest


def invoke(root,name,*cmd):
    env={k:v for k,v in os.environ.items() if k.upper() not in ("PYTHONPATH","PYTHONHOME")}
    for k in ("OMP_NUM_THREADS","OPENBLAS_NUM_THREADS","MKL_NUM_THREADS","NUMEXPR_NUM_THREADS"):
        env[k]="1"
    r=subprocess.run([sys.executable,*cmd],cwd=root,env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
    (root.parent/(name+".log")).write_bytes(r.stdout)
    if r.returncode:
        print(r.stdout.decode("utf8",errors="replace")[-1500:],flush=True)
        raise RuntimeError((name,r.returncode))
    return r.stdout


def tutorial(root):
    invoke(root,"worker","-IB","rerun/core/paired/stream/stream.py","rerun/core/paired/run/replay","mine",
           "--history-only","--model","rerun/article/midpoint.py")
    invoke(root,"bridge","-IBS","rerun/article/bridge.py","mine","rerun/core/joint/inputs.zip","example","--fixed")
    out={}
    for k,v in [("reverse",164),("protect",457)]:
        m=invoke(root,k,"-IBS","rerun/core/joint/enter.py","example/case.json",k,
                 "--verify","rerun/article/proofs/history-"+k+".json")
        parsed=json.loads(m)
        need(parsed["minimum"]==v,"New model costs")
        out[k]=parsed
    original=root/"rerun/core/models/independent"
    for k in ("seal.json","complete.json"):
        both=[read(d/k) for d in (original,root/"mine")]
        key="entries" if k=="seal.json" else "scores"
        need(both[0][key]==both[1][key],"Model replay "+key)
    case=root/"example/case.json"
    need(case.read_bytes()==(root/"rerun/core/cases/history/case.json").read_bytes(),"Participant problem")
    out["problem"]=sha(case)
    return out


def replay(file,out,digest,refit,quick):
    need(sys.version_info[:2]==(3,11) and sys.prefix!=sys.base_prefix,"Use a fresh CPython 3.11 virtual environment")
    root=out/"kit"
    manifest=expand(file,root,digest)
    started=time.time()
    runs={}
    modes=[("audit","out")]
    if not quick:
        modes.append(("replay","rerun"))
        if refit:modes.append(("refit","fit"))
    for mode,name in modes:
        t=time.time()
        cmd=["-IBS" if mode=="audit" else "-IB","check.py",name]
        if mode!="audit":cmd+=["--mode",mode]
        invoke(root,mode,*cmd)
        f=root/name
        res=read(f/"complete.json")
        need(res["mode"]==mode and res["status"]=="verified" and res["manifest"]==sha(root/"MANIFEST.json"),"Valid receipt")
        need(res["paper"]["evidence"]==sha(f/"evidence.json")==read(root/"layout.json")["evidence"],"Passage audit")
        need(res["paper"]["source"]==sha(root/manifest["source"]) and res["paper"]["pdf"]==sha(root/manifest["pdf"]),"Paper identity")
        need((f/"lineage.json").is_file() and read(f/"lineage.json")==res["lineage"],"Trace")
        if mode!="audit":
            need(res["lineage"]["matched_to_menu"]==3012 and res["studies"]["bands_recomputed"]==1056,"Replay")
            need(sha(f/"core/portable.json")==res["studies"]["core"],"Earlier numerical files")
            need(len(read(f/"core/cases/negative.json"))==16, "Independent participant faults")
        runs[mode]=dict(sha256=sha(f/"complete.json"),receipt=res,system=read(f/"environment.json"),
                        evidence=sha(f/"evidence.json"),lineage=sha(f/"lineage.json"))
        print(mode,runs[mode]["sha256"],round(time.time()-t,2),"seconds",flush=True)
    need(len({v["evidence"] for v in runs.values()})==1,"Portable results")
    exercise=None
    if not quick:
        exercise=tutorial(root)
        write(out/"tutorial.json",exercise)
        print("Worker and proofs",exercise["reverse"]["minimum"],exercise["protect"]["minimum"],flush=True)
    result=dict(zip=digest,runs=runs,files=len(manifest["files"])+1,installed={},platform=platform.system(),
                python=platform.python_version(),tutorial=exercise)
    for name in ("numpy","scipy","scikit-learn","threadpoolctl","joblib"):
        try:result["installed"][name]=version(name)
        except PackageNotFoundError:pass
    need(sha(file)==digest,"Changed source")
    write(out/"accepted.json",result)
    print("SUCCESS",platform.system(),round(time.time()-started,1),sha(out/"accepted.json"),flush=True)


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("file",type=Path)
    parser.add_argument("out",type=Path)
    parser.add_argument("sha256")
    parser.add_argument("--refit",action="store_true")
    parser.add_argument("--audit-only",action="store_true")
    a=parser.parse_args()
    replay(a.file.resolve(),a.out.resolve(),a.sha256,a.refit,a.audit_only)
