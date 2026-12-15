"""Independent outside-user path. Expand only the single reviewed ZIP."""
import argparse,hashlib,json,os,platform,subprocess,sys,time,zipfile
from pathlib import Path

sha=lambda f:hashlib.sha256(f.read_bytes()).hexdigest()
def read(f):return json.loads(f.read_bytes())
def check(x,y):
    if not x:raise ValueError(y)
def do(file,out,digest,mode,repeat):
    check(sys.version_info[:2]==(3,11) and sys.prefix!=sys.base_prefix,"Clean CPython 3.11 environment")
    check(sha(file)==digest,"Outer ZIP")
    init=time.time()
    out.mkdir(parents=True)
    d=out/'kit'
    with zipfile.ZipFile(file) as z:
        m=json.loads(z.read("MANIFEST.json"))
        check(set(m["files"])|{"MANIFEST.json"}==set(z.namelist()) and len(set(z.namelist()))==len(z.namelist()),"Roster")
        for k in z.namelist():
            check((d/k).resolve().is_relative_to(d.resolve()) and "\\" not in k and ":" not in k,"Member")
            data=z.read(k)
            check(k=="MANIFEST.json" or hashlib.sha256(data).hexdigest()==m["files"][k],"Hash")
            path=d/k
            path.parent.mkdir(exist_ok=True,parents=True)
            path.write_bytes(data)
    records={}
    for task in ["audit",mode]+(["refit"] if repeat else []):
        if task in records:continue
        tic=time.time()
        opt="-IBS" if task=="audit" else "-IB"
        result=subprocess.run([sys.executable,opt,"check.py",task,"--mode",task],cwd=d,
                          check=True,stdout=subprocess.PIPE)
        (out/(task+".txt")).write_bytes(result.stdout)
        entry=d/task/"complete.json"
        print(task,sha(entry),round(time.time()-tic,2),flush=True)
        summary=read(entry)
        check(summary["status"]=="verified" and summary["mode"]==task,task)
        cases=d/task/"cases"
        casesums={p.relative_to(cases).as_posix():sha(p) for p in cases.rglob("*") if p.is_file()}
        if task!='audit':
            check(sha(entry.parent/'portable.json')==sha(d/'portable-lock.json')==summary['portable'],'Portable comparison')
        records[task]=dict(sha256=sha(entry),receipt=summary,cases=casesums,
                     examples=sha(entry.parent/"examples.json"),theory=sha(entry.parent/"theory.json"),
                     mutation=sha(entry.parent/"mutations.json"),changes=sha(entry.parent/"claims.json"))
    data=dict(platform=platform.system(),python=platform.python_version(),zip=digest,files=len(m["files"]),
              runs=records,installed={})
    from importlib.metadata import version,PackageNotFoundError
    for name in ("numpy","scipy","scikit-learn","threadpoolctl","joblib"):
        try:data["installed"][name]=version(name)
        except PackageNotFoundError:pass
    assert len({d["changes"] for d in records.values()})==1
    (out/"accepted.json").write_bytes((json.dumps(data,indent=2,sort_keys=True)+"\n").encode())
    print("Verified",data["platform"],sha(out/"accepted.json"),round(time.time()-init,1),flush=True)
if __name__=="__main__":
    a=argparse.ArgumentParser()
    a.add_argument("zip",type=Path)
    a.add_argument("out",type=Path)
    a.add_argument("digest")
    a.add_argument("--refit",action="store_true")
    args=a.parse_args()
    do(args.zip.resolve(),args.out.resolve(),args.digest,"replay",args.refit)
