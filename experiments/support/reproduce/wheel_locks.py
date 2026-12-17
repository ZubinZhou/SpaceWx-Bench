"""Check the observed Windows wheel filenames against PyPI and generate hash-locked requirements."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import re
import time
from urllib.error import URLError
from urllib.parse import urlsplit
from urllib.request import urlopen

def attest(item):
    name,version,_ = item.split("-",2)
    api=f"https://pypi.org/pypi/{name}/{version}/json"
    with urlopen(api,timeout=45) as answer:
        entries=json.load(answer)["urls"]
    wheel,=[entry for entry in entries if entry["filename"]==item]
    if urlsplit(wheel["url"]).hostname!="files.pythonhosted.org":
        raise ValueError("Unexpected host")
    sha=hashlib.sha256()
    size=0
    with urlopen(wheel["url"],timeout=120) as answer:
        for chunk in iter(lambda:answer.read(2**20),b""):
            size+=len(chunk)
            sha.update(chunk)
    if sha.hexdigest()!=wheel["digests"]["sha256"] or size!=wheel["size"]:
        raise ValueError(item)
    return dict(filename=item,package=name.replace("_","-"),version=version,
                size=size,sha256=sha.hexdigest(),url=wheel["url"])

def attest_with_retries(item):
    for attempt in range(1,5):
        try:
            return dict(attest(item),attempts=attempt)
        except (OSError,TimeoutError,URLError):
            if attempt==4:
                raise
            time.sleep(2**attempt)

def wheel_locks(work, out):
    out.mkdir(exist_ok=True,parents=True)
    packages={}
    for tag in ("c1","c2","plot"):
        text=(work/(tag+"-install.log")).read_text(encoding="utf8",errors="replace")
        items=set(re.findall(r"(?m)^\s*Downloading ([\w.\-]+\.whl)\s+\(",text))
        req={"c1":"requirements-c1.txt","c2":"requirements-c2.txt","plot":"requirements-figure.txt"}[tag]
        registered={x.split(';')[0].strip().lower().replace('_','-') for x in (work/'kit/r2'/req).read_text().splitlines()}
        observed={item.split('-')[0].lower().replace('_','-')+"=="+item.split('-')[1] for item in items}
        if observed!=registered:
            raise ValueError((tag,observed^registered))
        packages[tag]=sorted(items)
    with ThreadPoolExecutor(max_workers=4) as pool:
        records={x["filename"]:x for x in pool.map(attest_with_retries,sorted(set().union(*packages.values())))}
    for tag,items in packages.items():
        lines=[f"{records[s]['package']}=={records[s]['version']} --hash=sha256:{records[s]['sha256']}" for s in items]
        (out/("requirements-"+tag+"-win64.lock")).write_bytes(("\n".join(lines)+"\n").encode())
    report=dict(environments=packages,unique_artifacts=records,downloaded_bytes=sum(x["size"] for x in records.values()))
    (out/"wheel_receipts.json").write_bytes((json.dumps(report,indent=2,sort_keys=True)+"\n").encode())
    print(len(records),report["downloaded_bytes"])

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--work",type=Path,required=True)
    p.add_argument("--out",type=Path,required=True)
    a=p.parse_args()
    wheel_locks(a.work,a.out)
