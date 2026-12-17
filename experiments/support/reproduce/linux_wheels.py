"""Write candidate Linux wheel locks from PyPI. Maintainer utility, not a replay step.

Run under the 3.11 Linux x86-64 environment. The replay installs only wheels
satisfying the checked-in hashes. It never regenerates its own lock files.
"""
from concurrent.futures import ThreadPoolExecutor
import argparse
import json
from pathlib import Path
from platform import machine,system
import time
from urllib.error import URLError
from urllib.parse import urlparse
from urllib.request import urlopen
from packaging.tags import cpython_tags,compatible_tags
from packaging.utils import parse_wheel_filename, canonicalize_name


def choose(name,version,ranks):
    for attempt in range(4):
        try:
            with urlopen(f"https://pypi.org/pypi/{name}/{version}/json",timeout=45) as src:
                files = json.load(src)["urls"]
            break
        except (URLError,TimeoutError):
            if attempt==3:
                raise
            time.sleep(2**attempt)
    options = []
    for entry in files:
        if entry["yanked"] or not entry["filename"].endswith(".whl"):
            continue
        pkg,ver,_,tags = parse_wheel_filename(entry["filename"])
        if pkg!=canonicalize_name(name) or str(ver)!=version or urlparse(entry["url"]).hostname!="files.pythonhosted.org":
            continue
        pos = [ranks[t] for t in tags if t in ranks and
               (t.platform=="any" or t.platform.startswith("manylinux"))]
        if pos:
            options.append((min(pos),entry["filename"],entry["digests"]["sha256"],entry["size"]))
    if not options:
        raise ValueError("No compatible wheel for "+name)
    _,file,digest,n = min(options)
    return dict(package=name,version=version,filename=file,sha256=digest,size=n)


def main(dest):
    if system()!="Linux" or machine()!="x86_64":
        raise RuntimeError("Use Linux x86-64 to select platform-specific wheels")
    dest.mkdir(exist_ok=False,parents=True)
    release = Path(__file__).resolve().parents[1]/"benchmark/r2"
    report = {}
    for task,ver in (("c1",(3,9)),("c2",(3,11))):
        tags = [*cpython_tags(ver),*compatible_tags(ver)]
        ranks = dict(zip(tags,range(len(tags))))
        req = (release/("requirements-"+task+".txt")).read_text().splitlines()
        with ThreadPoolExecutor(max_workers=3) as pool:
            items = sorted(pool.map(lambda line:choose(*line.split("=="),ranks),req),
                           key=lambda v:v["package"])
        lines = [f'{r["package"]}=={r["version"]} --hash=sha256:{r["sha256"]}' for r in items]
        (dest/("requirements-"+task+"-linux64.lock")).write_bytes(("\n".join(lines)+"\n").encode())
        report[task] = items
        print(task,len(items),sum(v["size"] for v in items))
    (dest/"linux-wheels.json").write_bytes((json.dumps(report,indent=2)+"\n").encode())


if __name__=="__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out",type=Path,required=True)
    main(p.parse_args().out)
