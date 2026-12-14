"""One-command offline replay. Use the unmodified Paired release in a fresh directory."""
from argparse import ArgumentParser
from hashlib import sha256
import json
import os
from pathlib import Path
import platform
import subprocess
import sys
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
LOCK = "83882ca057b40e3c19484db134a812a93038bc7b31b80a4bcb694ee813655405"
ANNUAL = "9c058e240c3660529617f3f1311a82b0798d8a9067d46ccfa0bc461dd3661483"


def sha(file):
    return sha256(file.read_bytes()).hexdigest()


def need(condition,reason):
    if not condition:
        raise ValueError(reason)


def check_inputs(folder):
    seen = set()
    for line in (folder/"SHA256SUMS").read_text("ascii").splitlines():
        h,name = line.split("  ")
        need(name and name not in seen and "/" not in name and "\\" not in name and ":" not in name
             and (folder/name).is_file() and not (folder/name).is_symlink(),"Unexpected member")
        need(sha(folder/name)==h,"Changed file "+name)
        seen.add(name)
    need(seen==set("LICENSE README.md SpaceWx-Bench-Conditional.zip check_pairs.py expected.json pair_tables.py pairs.md pairs.py prepare.py refit.txt requirements.txt run.py strata.csv test_pairs.py".split()),"Manifest")
    return len(seen)


def main(a):
    count = check_inputs(HERE)
    kit = HERE/"SpaceWx-Bench-Conditional.zip"
    annual = HERE/"strata.csv"
    need(sha(kit)==LOCK and sha(annual)==ANNUAL,"Reacquire the original release")
    expected = json.loads((HERE/"expected.json").read_bytes())
    out = a.out.resolve()
    out.mkdir(exist_ok=False,parents=True)
    env = os.environ.copy()
    for name in ("OPENBLAS_NUM_THREADS","MKL_NUM_THREADS","NUMEXPR_NUM_THREADS","OMP_NUM_THREADS"):
        env[name]="1"
    for key in ("TEMP","TMPDIR","TMP"):
        env[key]=str(out)

    def script(path,*args):
        print("Running",path.name,flush=True)
        log = out/(path.stem+".log")
        with log.open("xb") as fp:
            rc = subprocess.run([sys.executable,"-B",str(path),*args],cwd=out,env=env,
                                stdout=fp,stderr=subprocess.STDOUT).returncode
        need(rc==0,"Failure. See "+str(log))

    scores = out/"second"
    script(HERE/"test_pairs.py")
    script(HERE/"pairs.py",kit,scores)
    script(HERE/"check_pairs.py",kit,annual,scores,scores/"independent.json")
    script(HERE/"pair_tables.py",scores,scores)
    for name,h in expected.items():
        need((scores/name).resolve().is_relative_to(scores) and sha(scores/name)==h,"Different "+name)
    audit = json.loads((scores/"independent.json").read_bytes())
    need(audit["comparisons"]==5124,"Independent audit")
    receipt = dict(kit=LOCK,manifest=sha(HERE/"SHA256SUMS"),members=count,python=platform.python_version(),
                   platform=platform.system(),independent=audit["comparisons"],verified=expected,
                   paired_only=a.pairs_only,refit=a.refit)
    if not a.pairs_only:
        tools = out/"tools"
        with ZipFile(kit) as z:
            need(len(z.namelist())==15 and all(Path(k).name==k for k in z.namelist()),"Member")
            z.extractall(tools)
        dest = out/"base"
        script(tools/"conditional.py",dest,*(["--refit"] if a.refit else []))
        prior = json.loads((dest/"complete.json").read_bytes())
        need(prior["csv"]==25 and prior["rows"]==12529 and prior["delivery"]==62
             and not prior["strict"] and prior["fits"]==a.refit,"Prior results")
        receipt.update(original=sha(dest/"complete.json"),tables=prior["csv"]+4+2,
                       paper=len(list((dest/"paper").glob("*.tex")))+1)
        need(receipt["paper"]==9,"Tables")
    with (out/"complete.json").open("x",encoding="ascii",newline="\n") as fp:
        fp.write(json.dumps(receipt,sort_keys=True,indent=2)+"\n")
    print("Verified",receipt["independent"],"additional values. See",out/"complete.json")


if __name__=="__main__":
    p = ArgumentParser(description=__doc__)
    p.add_argument("out",type=Path)
    flags = p.add_mutually_exclusive_group()
    flags.add_argument("--refit",action="store_true",help="Also refit the D6 Ridge models.")
    flags.add_argument("--pairs-only",action="store_true",help="Just the four alternatives and their check.")
    main(p.parse_args())
