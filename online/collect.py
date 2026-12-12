"""Collect compact public-source receipts from the completed, freshly unpacked replay."""
import argparse
import gzip
import json
import platform
import shutil
import sys
from collections import Counter
from hashlib import sha256
from pathlib import Path
from zipfile import ZipFile

def raw_hash(path):
    return sha256(path.read_bytes()).hexdigest()

def read_json(path):
    return json.loads(path.read_bytes())

def write_json(path, value):
    path.write_bytes((json.dumps(value,indent=2,sort_keys=True)+"\n").encode())

def require(test, detail):
    if not test: raise ValueError(detail)

def enumerate_inputs(work):
    kit=work/"kit"
    sys.path.insert(0,str(kit/"r2"))
    from fetch_public import inventory
    sources=dict(inventory(kit/"r2/public_manifest.zip"))
    r2=read_json(work/"r2_downloads/public_receipts.json")
    rows=r2["rows"]
    excludes={"omni/omni2_2026.dat","kp_f107/Kp_ap_Ap_SN_F107_since_1932.txt"}
    require(set(sources)-set(rows)==excludes and len(rows)==235,"R2 public inventory")
    receipt=[]
    for filename,row in sorted(rows.items()):
        source=sources[filename]
        file=work/"r2_downloads/exact"/filename
        frozen=source["sha256"]
        responses=row["responses"]
        require(raw_hash(file)==frozen==row["expected_sha256"],filename)
        match=next(r for r in responses if r.get("sha256")==frozen)
        require(row["status"]=="exact" and match["bytes"]==file.stat().st_size,filename)
        receipt.append(dict(task="R2",file=filename,expected_sha256=frozen,fetched_sha256=frozen,
                            url=source["url"],verification="exact",size=file.stat().st_size,
                            responses=responses))
    refs=read_json(kit/"c5/core/results/receipts.json")["files"]
    c5=read_json(work/"c5_downloads/fetch.json")
    vectors=read_json(kit/"c5/core/vector_hashes.json")
    require(len(refs)==len(c5)==16 and refs.keys()==c5.keys(),"C5 public inventory")
    for role,source in sorted(refs.items()):
        file=work/"c5_downloads"/Path(source["file"]).name
        row=c5[role]
        current=raw_hash(file)
        require(current==row["sha256"] and row["bytes"]==file.stat().st_size,role)
        payload_sha=None
        if role in vectors:
            payload=read_json(file)["result"].split("$$SOE")[1].split("$$EOE")[0].encode()
            payload_sha=sha256(payload).hexdigest()
            require(payload_sha==vectors[role],role)
        else:
            require(current==source["sha256"] and row["status"]=="exact",role)
        receipt.append(dict(task="C5",file=file.name,expected_sha256=source["sha256"],
                            fetched_sha256=current,vector_payload_sha256=payload_sha,url=source["url"],
                            verification=row["status"],size=file.stat().st_size))
    return receipt

def collect(work, out, kit_zip):
    work=work.resolve()
    require(raw_hash(kit_zip)=="4d4a0ff1c7d8a08c4a4bbb20f7fdbdffdd2ae160ea62df0e364162d94470b9ba","original kit")
    with ZipFile(kit_zip) as z:
        for n in z.namelist():
            require(z.read(n)==(work/"kit"/n).read_bytes(),n)
    receipt=read_json(work/"receipt.json")
    require(receipt["stage"]=="complete" and receipt["errors"]=={},"incomplete run")
    sources=enumerate_inputs(work)
    require(len(sources)==251,"total sources")
    checks=read_json(work/"replay/checks.json")
    require(checks["passed"] and checks["max_error"]==0 and checks["paper_rows"]==16 and
            checks["numeric_checks"]==80 and checks["all_rows"]==26,"score check")
    csv_hash=raw_hash(work/"replay/main.csv")
    require(csv_hash==receipt["main_csv_sha256"]==checks["table_sha256"]==
            "408b9b28c71b2fe8b6a23b76690f3f0fd655e285796ba63859c5f93fd350ba62","paired main table")
    out.mkdir(parents=True,exist_ok=True)
    encoded=json.dumps(sources,sort_keys=True,separators=(",",":")).encode()
    (out/"source_receipts.json.gz").write_bytes(gzip.compress(encoded,mtime=0))
    packages={}
    for tag,python,req in [("c1","3.9","requirements-c1.txt"),("c2","3.11","requirements-c2.txt"),("plot","3.9","requirements-figure.txt")]:
        # pip writes a single-line JSON list and may append an upgrade notification on stderr.
        deps=json.loads((work/(tag+"-deps.json")).read_text(encoding="utf8").splitlines()[0])
        names={d["name"].lower().replace("_","-"):d["version"] for d in deps}
        pinned=[]
        for line in (work/"kit/r2"/req).read_text(encoding="utf8").splitlines():
            entry=line.split(";")[0].strip()
            name,version=entry.split("==")
            require(names.get(name.lower().replace("_","-"))==version,(tag,name,version))
            pinned.append(entry)
        cfg=(work/"env"/tag/"pyvenv.cfg").read_text(encoding="utf8")
        require("include-system-site-packages = false" in cfg and f"version = {python}" in cfg,tag)
        require("No broken requirements" in (work/(tag+"-pip-check.log")).read_text(),tag)
        packages[tag]=dict(requirement_file=req,
                           python=next(x.partition("=")[2].strip() for x in cfg.splitlines() if x.startswith("version =")),
                           pinned=pinned,installed=deps)
    write_json(out/"environments.json",packages)
    for name in ["main.csv","checks.json","r2/verification.json","c5/verification.json"]:
        dest=out/(name.replace("/","_"))
        shutil.copyfile(work/"replay"/name,dest)
    verdict=dict(status="passed",started_utc=receipt["started_utc"],finished_utc=receipt["finished_utc"],
                 platform=platform.platform(),fresh_work_directory=True,project_checkout_required=False,
                 independent_venvs=3,official_packages="PyPI, pip --no-cache-dir --isolated",
                 kit_sha256=raw_hash(kit_zip),total_inputs=len(sources),total_input_bytes=sum(x["size"] for x in sources),
                 status_by_task={t:dict(Counter(x["verification"] for x in sources if x["task"]==t)) for t in ["R2","C5"]},
                 fallback_to_historical_cache=0,main_csv_sha256=csv_hash,paper_rows=16,paper_numbers=80,
                 paper_max_abs_error=0,all_comparisons=26,
                 excluded_from_public_scope=["omni/omni2_2026.dat","kp_f107/Kp_ap_Ap_SN_F107_since_1932.txt"],
                 csv_errors_rejected=sum(len(task["rejected"]) for task in checks["tasks"].values()),
                 source_receipts_sha256=raw_hash(out/"source_receipts.json.gz"))
    write_json(out/"acceptance.json",verdict)
    print(verdict["status_by_task"],csv_hash)

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--work",type=Path,required=True)
    p.add_argument("--out",type=Path,required=True)
    p.add_argument("--kit",type=Path,required=True)
    a=p.parse_args()
    collect(a.work,a.out,a.kit)
