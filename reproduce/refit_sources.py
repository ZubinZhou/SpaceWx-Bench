"""Check only the locked OMNI years used by the two D2 tree arms. Network is opt-in."""
from argparse import ArgumentParser
from datetime import datetime,timezone
from hashlib import sha256
import json
from pathlib import Path
import sys
from urllib.error import HTTPError, URLError

HERE = Path(__file__).resolve().parent
SCOPE = "2057e6ad35e0ddad311018b5f92ad6fd336e30bb8160938f403f65fe4b6331bc"
CACHE = "f36132751ec3654977ec0f0e13f3b8812102cdac10464b20fc21cee8916a3418"
YEARS = "249172671cb598b6c96defc61a403c46bcfe85e421dd37ff040aafd522a5bf63"


def sha(p):
    return sha256(p.read_bytes()).hexdigest()


def require(ok,message):
    if not ok:
        raise ValueError(message)


def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def check_files(args):
    root = args.refresh.resolve()
    require(sha(HERE/"coverage-check.md")==SCOPE and sha(root/"cache.py")==CACHE
            and sha(root/"years.json")==YEARS,"Reference version")
    sys.path.insert(0,str(root))
    import cache
    require(Path(cache.__file__).resolve()==root/"cache.py", "Cache module")
    require(not args.receipt.exists(),"Choose a new receipt")
    if args.fetch:
        args.folder.mkdir(exist_ok=True,parents=True)
    record = dict(started=now(),scope=SCOPE,script=sha(Path(__file__)),manifest=YEARS,provider=CACHE,
                  fetch=args.fetch,through=args.last,files={})
    missing = []
    for key,url,expected,n,prefix in cache.sources():
        if not key.startswith("omni2_"):
            continue
        year = int(key[6:10])
        if year>args.last:
            continue
        require(1963<=year<=2026 and url==cache.OMNI+f"omni2_{year}.dat","Unsupported year")
        f = args.folder/key
        local = f.exists()
        r = dict(source="cache" if local else ("provider" if args.fetch else "unavailable"))
        try:
            if local:
                require(f.is_file() and not f.is_symlink(),"No link substitution")
                data = f.read_bytes()
            elif args.fetch:
                data = cache.obtain(url,n,prefix)
            else:
                raise FileNotFoundError(key)
            require(len(data)==n and sha256(data).hexdigest()==expected,"Identity")
            rows = data.splitlines(keepends=True)
            require(len(rows)*328==n,"Hour count")
            for j,row in enumerate(rows):
                require(len(row)==328 and tuple(map(int,row.split()[:3]))==(year,j//24+1,j%24),"Hour key")
            if not local:
                with f.open("xb") as out:
                    out.write(data)
            require(sha(f)==expected,"Cache changed")
            r.update(status="matched",hours=len(rows),bytes=n,sha256=expected)
        except (OSError,ValueError) as ex:
            r["status"]="unverified"
            r["reason"]=type(ex).__name__
            if isinstance(ex,HTTPError):
                r["code"]=ex.code
            elif isinstance(ex,URLError):
                r["reason"]=type(ex.reason).__name__
            elif isinstance(ex,ValueError):
                r["reason"]=str(ex)[:80]
            missing.append(key)
        record["files"][key]=r
        print(year,r["source"],r["status"],r.get("reason",""),flush=True)
    require(len(record["files"])==args.last-1962,"Manifest size")
    ok = [r for r in record["files"].values() if r["status"]=="matched"]
    record.update(ended=now(),matched=len(ok),missing=missing,hours=sum(r["hours"] for r in ok),
                  bytes=sum(r["bytes"] for r in ok))
    with args.receipt.open("x",encoding="ascii",newline="\n") as f:
        f.write(json.dumps(record,sort_keys=True,indent=2)+"\n")
    print("Matched",len(ok),"unverified",len(missing),sha(args.receipt),flush=True)
    if missing:
        raise SystemExit(2)


if __name__=="__main__":
    p = ArgumentParser(description=__doc__)
    p.add_argument("folder",type=Path)
    p.add_argument("receipt",type=Path)
    p.add_argument("--refresh",type=Path,default=HERE.parent/"experiments/refresh")
    p.add_argument("--last",type=int,choices=(2025,2026),default=2025)
    p.add_argument("--fetch",action="store_true",help="Ask for missing pinned NASA files, one request per year.")
    check_files(p.parse_args())
