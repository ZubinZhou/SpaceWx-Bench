"""Restore the extended Wind and cross-spacecraft calendars. Run with Python 3.11."""
import argparse
import csv
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import io
import json
import os
from pathlib import Path
import re
import subprocess
import sys
from urllib.request import Request, urlopen
from urllib.parse import urlsplit
from zipfile import ZipFile

HERE=Path(__file__).resolve().parent
KIT="4d4a0ff1c7d8a08c4a4bbb20f7fdbdffdd2ae160ea62df0e364162d94470b9ba"


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def call(python, script, *args):
    env=dict(os.environ, OPENBLAS_NUM_THREADS="1", MKL_NUM_THREADS="1", OMP_NUM_THREADS="1",
             LOKY_MAX_CPU_COUNT="1", PYTHONUTF8="1")
    subprocess.run([python, "-B", script, *args], env=env, check=True)


def wind_files(kit, cache):
    cache.mkdir(parents=True,exist_ok=True)
    with ZipFile(kit) as k, ZipFile(io.BytesIO(k.read("r2/public_manifest.zip"))) as z:
        files=[s for s in json.loads(z.read("wind_raw_file_manifest.json"))
               if re.fullmatch(r"\d{6}_wind_mag_1hour\.asc|wind_merged_hr\d{4}\.txt",s["path"])]
    if len(files)!=219:
        raise ValueError("Wind inventory changed")
    hosts=("cdaweb.gsfc.nasa.gov","spdf.gsfc.nasa.gov")
    def fetch(item):
        dest=cache/item["path"]
        if dest.exists():
            return digest(dest)==item["sha256"]
        host=urlsplit(item["url"]).hostname
        if host not in hosts or not item["url"].startswith("https://"):
            raise ValueError("Unregistered host")
        for server in (host,hosts[1-hosts.index(host)],host):
            try:
                request=Request(item["url"].replace(host,server,1),headers={"Accept-Encoding":"identity"})
                with urlopen(request,timeout=22) as f:
                    blob=f.read(item["bytes"]+1)
                if sha256(blob).hexdigest()==item["sha256"]:
                    with dest.open("xb") as f:
                        f.write(blob)
                    return True
            except (OSError,ValueError):
                continue
        return False
    with ThreadPoolExecutor(max_workers=6) as pool:
        missing=[s["path"] for s,ok in zip(files,pool.map(fetch,files)) if not ok]
    if missing:
        raise ValueError(f"Missing or changed Wind files ({len(missing)}) {missing[:5]}. Supply the exact cache.")


def check_wind(run):
    def table(name):
        with (run/name).open(encoding="utf-8",newline="") as f:
            return list(csv.DictReader(f))
    x,ledger,audit=table("features.csv"),table("ledger.csv"),table("independent/values.csv")
    if not len(x)==len(ledger)==len(audit)==692:
        raise ValueError("Missing rows")
    def equal(a,b):
        return (a==b=="") or (a!="" and b!="" and abs(float(a)-float(b))<1e-10)
    for row,l,a in zip(x,ledger,audit):
        if not (row["issue_utc"]==l["issue_utc"]==a["issue_utc"] and l["target_utc"]==a["target_utc"]
                and equal(l["truth_nt"],a["truth_nt"]) and equal(l["latest_nt"],a["latest_field_nt"])):
            raise ValueError("Independent Wind key or target drift")
        for col in row:
            if col!="issue_utc" and not equal(row[col],a[col.replace("_t_minus_","_lag_")+"h"]):
                raise ValueError(f"Independent Wind input drift at {row['issue_utc']} {col}")


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ("run","kit","python-d1"):
        p.add_argument("--"+k,type=Path,required=True)
    p.add_argument("--wind",type=Path,help="Existing directory of 219 exact files")
    p.add_argument("--spacecraft",type=Path,help="Existing data folder with COHOWeb, JPL and receipts")
    p.add_argument("--cache",type=Path,default=Path(".replay/observations"))
    args=p.parse_args()
    kit,run=args.kit.resolve(),args.run.resolve()
    if digest(kit)!=KIT:
        raise ValueError("Use the original v1.1.0 core ZIP")
    if run.exists():
        raise FileExistsError("Use a new output directory")
    core=HERE.parent/"c5/core"
    spacecraft=args.spacecraft or args.cache/"spacecraft"
    wind=args.wind or args.cache/"wind"
    py=sys.executable
    if not args.spacecraft:
        call(py,core/"retrieve.py","--data",spacecraft)
    if not args.wind:
        wind_files(kit,wind)
    if (wind/"wind").is_dir():
        wind=wind/"wind"
    d1,d3=run/"d1",run/"d3"
    call(args.python_d1,HERE/"d1/rebuild.py","--kit",kit,"--wind",wind,"--out",d1)
    call(py,HERE/"d1/audit_roster.py","--manifest",d1/"source/r2/public_manifest.zip",
         "--raw",wind,"--out",d1/"independent")
    check_wind(d1)
    call(args.python_d1,HERE/"d1/measure.py","--ledger",d1/"ledger.csv","--out",d1/"scores.json")
    call(py,HERE/"d3/rebuild.py","--core",core,"--data",spacecraft,"--out",d3)
    call(py,HERE/"d3/measure.py","--ledger",d3/"ledger.csv","--out",d3/"scores.json")
    call(py,HERE/"d3/verify.py","--core",core,"--data",spacecraft,"--run",d3,"--out",d3/"audit.json")
    names=["d1/ledger.csv","d3/ledger.csv","d1/scores.json","d3/scores.json"]
    receipt=dict(status="passed",kit_sha256=KIT,wind_files=219,wind_cells_checked=692*96,
                 spacecraft_files=16,outputs={n:digest(run/n) for n in names})
    (run/"replay.json").write_bytes((json.dumps(receipt,indent=2)+"\n").encode())
    print(json.dumps(receipt))


if __name__=="__main__":
    main()
