"""Resolve the original public versions of the Surya assets."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import shutil
import time
from urllib.request import Request, urlopen

BASE = Path(__file__).resolve().parent
BUCKET = "https://nasa-surya-bench.s3.amazonaws.com/"
REVISION = "5cc4b5386d5f78fda3896b1389589d4e173bf212"
SOURCE = "78b827e4c9e01343210d4c896d6e915c0e03003e"
WEIGHT_NAME = "surya.366m.v1.pt"
WEIGHT_SHA = "7cac7599a371a3a1c61ba133aa192db987fa9efb0ab88a0ccc3119220c498bf1"
HF = "https://huggingface.co/nasa-ibm-ai4science/Surya-1.0/resolve/"+REVISION+"/"
MODEL = {
    "code/official-source.zip": ("https://codeload.github.com/NASA-IMPACT/Surya/zip/"+SOURCE, "625e4c167b6f4d9c6fd2235a5db111e81937251e910457884e0acdce9159dbf5"),
    "code/config.yaml": (HF+"config.yaml", "628c2189aa3e45081852a5265c575c9fbcadac1dbe37796cd7c5e72a882058b9"),
    "code/scalers.yaml": (HF+"scalers.yaml", "a944e8f1bcdc2e5ed9b30cb53e0525ec40625515d09cc8745647111015b2b487"),
    "assets/"+WEIGHT_NAME: (HF+WEIGHT_NAME, WEIGHT_SHA),
}

def sha(path):
    digest=hashlib.sha256()
    with Path(path).open("rb") as stream:
        for block in iter(lambda:stream.read(4<<20),b""):
            digest.update(block)
    return digest.hexdigest()

def fetch(url, output, expected, tag=None):
    output.parent.mkdir(parents=True,exist_ok=True)
    if output.is_file():
        if sha(output)!=expected:
            raise ValueError("Existing version mismatch: "+output.name)
        return
    tmp=output.with_name(output.name+".part")
    headers={} if tag is None else {"If-Match":'"'+tag+'"'}
    with urlopen(Request(url,headers=headers),timeout=180) as source, tmp.open("wb") as dest:
        if tag and source.headers.get("ETag","").strip('"')!=tag:
            raise ValueError("Public object version mismatch")
        shutil.copyfileobj(source,dest,4<<20)
    if sha(tmp)!=expected:
        raise ValueError("Public object SHA-256 mismatch: "+output.name)
    tmp.replace(output)

def objects():
    manifest=json.loads((BASE/"input_manifest.json").read_bytes())
    return {r["key"]:r for a in manifest.values() for r in a["data"]}

def probe(out,workers):
    def one(r):
        stamp=datetime.now(timezone.utc).isoformat()
        for attempt in range(3):
            try:
                url=BUCKET+r["key"]
                headers={"If-Match":'"'+r["etag"]+'"',"Range":"bytes=0-0","Accept-Encoding":"identity"}
                with urlopen(Request(url,headers=headers),timeout=16) as result:
                    tag=result.headers.get("ETag","").strip('"')
                    extent=result.headers.get("Content-Range")
                    valid=result.status==206 and extent=="bytes 0-0/"+str(r["bytes"]) and tag==r["etag"] and len(result.read(2))==1
                    return dict(key=r["key"],verified=valid,http_status=result.status,etag=tag,range=extent,utc=stamp)
            except Exception as exc:
                error=type(exc).__name__+": "+str(exc)
                time.sleep(attempt)
        return dict(key=r["key"],verified=False,error=error,utc=stamp)
    with ThreadPoolExecutor(workers) as pool:
        rows=list(pool.map(one,objects().values()))
    out.parent.mkdir(parents=True,exist_ok=True)
    with out.open("x",encoding="utf8") as stream:
        json.dump(dict(rows=rows,verified=sum(r["verified"] for r in rows)),stream,indent=2)
    if not all(r["verified"] for r in rows):
        raise ValueError("Inspect object availability report")

def prepare(job,workers):
    for name,(url,expected) in MODEL.items():
        fetch(url,job/name,expected)
    def one(r):
        dest=job/"assets"/Path(r["key"]).name
        fetch(BUCKET+r["key"],dest,r["sha256"],r["etag"])
        if dest.stat().st_size!=r["bytes"]:
            raise ValueError(r["key"])
        meta=dest.with_suffix(".nc.json")
        if meta.exists():
            old=json.loads(meta.read_bytes())
            if old["etag"]!=r["etag"] or old["sha256"]!=r["sha256"]:
                raise ValueError("Conflicting object receipt")
        else:
            meta.write_text(json.dumps({**r,"url":BUCKET+r["key"]})+"\n",encoding="utf8")
    with ThreadPoolExecutor(workers) as pool:
        list(pool.map(one,objects().values()))

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    g=p.add_mutually_exclusive_group(required=True)
    g.add_argument("--job",type=Path)
    g.add_argument("--probe",type=Path)
    p.add_argument("--workers",default=4,type=int)
    a=p.parse_args()
    if a.probe:
        probe(a.probe,a.workers)
    else:
        prepare(a.job,a.workers)
