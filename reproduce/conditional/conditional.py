"""Offline paper replay for the conditional D2 and D6 analyses, including delivery."""
import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import platform
import subprocess
import sys
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
LOCK = "e596cb1de71e3d4c1177fbc6e8976f9030fbcdae5619ab406727dcc2662283e7"
KIT = "SpaceWx-Bench-Increments.zip"


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def check(test,why):
    if not test:
        raise ValueError(why)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("out",type=Path)
    p.add_argument("--refit",action="store_true",help="Refit the D6 models from the released tables.")
    p.add_argument("--zip",type=Path,default=HERE/KIT)
    a = p.parse_args()
    src = a.zip.resolve()
    check(digest(src)==LOCK,"Use the pinned increment archive.")
    expected = json.loads((HERE/"expected.json").read_bytes())
    out = a.out.resolve()
    out.mkdir(exist_ok=False,parents=True)
    env = os.environ.copy()
    for x in ("OMP_NUM_THREADS","MKL_NUM_THREADS","OPENBLAS_NUM_THREADS","NUMEXPR_NUM_THREADS"):
        env[x]="1"
    for x in ("TEMP","TMP","TMPDIR"):
        env[x]=str(out)
    def run(script,*args):
        print("Checking",script.name,flush=True)
        with (out/(script.stem+".log")).open("xb") as log:
            rc = subprocess.run([sys.executable,"-B",script,*args],env=env,stdout=log,
                                stderr=subprocess.STDOUT,cwd=out).returncode
        check(rc==0,"See "+str(out/(script.stem+".log")))
    with ZipFile(src) as z:
        check(len(z.namelist())==50 and z.testzip() is None,"Damaged archive")
        unpack = out/"source"
        for item in z.namelist():
            check((unpack/item).resolve().is_relative_to(unpack),"Invalid member")
        z.extractall(unpack)
    for line in (unpack/"SHA256SUMS").read_text("ascii").splitlines():
        h,path=line.split("  ")
        check(digest(unpack/path)==h,path)
    study = unpack/"experiments/increment"
    rr,tt = out/"scores",out/"delivery"
    run(study/"replay.py",rr,*(["--refit"] if a.refit else []))
    result = json.loads((rr/"verified.json").read_bytes())
    check(result["rows"]==12529 and result["tested_bad_inputs"]==19,"Incomplete panel")
    run(HERE/"report_limits.py",src,unpack,tt)
    run(HERE/"check_limits.py",src,rr/"stress/intervals.csv",tt,tt/"audit.json")
    run(HERE/"test_limits.py")
    run(HERE/"elements.py",rr,tt,out/"paper","--tables-only")
    proofs = json.loads((tt/"audit.json").read_bytes())
    check(proofs["numeric_checks"]==4960 and proofs["examples"]==124,"Timing checks")
    for k,v in expected.items():
        check(digest(out/k)==v,"Reference difference in "+k)
    record = dict(archive=LOCK,python=platform.python_version(),platform=platform.system(),
                  fits=a.refit,replay=digest(rr/"verified.json"),timing=digest(tt/"audit.json"),
                  tested=result["tested_bad_inputs"],sources=result["inputs"],fields=result["checked_fields"],
                  csv=result["tables"],rows=result["rows"],strict=result["strict_differences"],
                  delivery=proofs["contrasts"],verified=expected)
    text = json.dumps(record,indent=2,sort_keys=True)+"\n"
    with (out/"complete.json").open("x",encoding="ascii",newline="\n") as f:
        f.write(text)
    print("Verified",result["tables"],"score files and",proofs["contrasts"],"time comparisons.")
    print("Byte differences from the increment reference:",result["strict_differences"])


if __name__=="__main__":
    main()
