"""Score the frozen v1.1.0 table with its unchanged scorer on a verified CPU run.

D1 uses a public, per-issue prediction fixture. All observations come from the
reconstructed calendar, and we also check every independently refitted value.
This complements the original byte-exact Windows refit. Do not substitute a
new outcome, a new model or a rounded forecast when the old kit rejects one.
"""
import argparse
import csv
from hashlib import sha256
import json
import math
import os
from pathlib import Path
import shutil
import subprocess
import sys
import numpy as np

from fetch_release import extract

FIXTURES = Path(__file__).resolve().parent/"fixtures"
KIT = "4d4a0ff1c7d8a08c4a4bbb20f7fdbdffdd2ae160ea62df0e364162d94470b9ba"
TABLE = "408b9b28c71b2fe8b6a23b76690f3f0fd655e285796ba63859c5f93fd350ba62"
D1 = "d4442cb36170d7d08ac0fc7ca14be423083573b7069e19436a72a9d85cb8ed05"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def read(path):
    with path.open(encoding="utf8",newline="") as f:
        return list(csv.DictReader(f,strict=True))


def check_reference(path, kit, task):
    expected = json.loads((kit/"r2/reports"/(task+".json")).read_bytes())
    with np.load(path,allow_pickle=False) as f:
        require(f["task"].item()==task,"Unexpected reference task")
        for v,k,d in [("issue_ns","issue","<i8"),("truth_nt","target","<f8"),
                      ("baseline_nt","prediction","<f8")]:
            raw = np.asarray(f[v],dtype=d)
            require(raw.shape==(expected["n"],) and
                    sha256(raw.tobytes()).hexdigest()==expected[k+"_sha256"],task+" "+k)


def d1(cal, dest):
    rows = [r for r in read(cal/"input-grid/d1/ledger.csv") if r["legacy_member"]=="1"]
    fixture = FIXTURES/"d1-original.csv"
    require(digest(fixture)==D1,"Unrecognized D1 fixture")
    forecasts = read(fixture)
    require(len(rows)==len(forecasts)==491,"D1 historical roster")
    for l,r in zip(rows,forecasts):
        require(all(l[k]==r[k] for k in ("issue_utc","target_utc")),"D1 historical issue/target")
    baseline = np.array([float(x["prediction"]) for x in forecasts],dtype="<f8")
    regenerated = np.array([float(x["strict_nt"]) for x in rows],dtype="<f8")
    diff = np.abs(regenerated-baseline)
    require(np.isfinite(diff).all() and diff.max()<1.e-8,"D1 refit differs")
    with dest.open("xb") as data:
        np.savez_compressed(data,task=np.array("c1"),
                            issue_ns=np.array([r["issue_utc"][:-1] for r in rows],
                                              dtype="datetime64[ns]").astype("<i8"),
                            truth_nt=np.array([float(r["truth_nt"]) for r in rows],dtype="<f8"),
                            baseline_nt=baseline)
    return dict(issues=len(rows),fixture_sha256=D1,calendar_refit_changes=int(np.count_nonzero(diff)),
                max_refit_difference_nt=float(diff.max()),scored="registered prediction fixture")


def table(out):
    path = FIXTURES/"original-table.csv"
    require(digest(path)==TABLE,"Unrecognized comparison table")
    x,y = read(path),read(out/"main.csv")
    require(len(x)==len(y)==26,"Historical comparisons")
    errors = []
    for a,b in zip(x,y):
        require(list(a)==list(b),"Table header")
        for k in a:
            if k in ("rmse","matched_reference","delta","ci95_low","ci95_high"):
                diff = abs(float(a[k])-float(b[k]))
                require(math.isfinite(diff) and diff<1.e-8,"Historical metric "+k)
                errors.append(diff)
            else:
                require(a[k]==b[k],"Historical roster or model changed: "+k)
    return dict(rows=len(x),numeric_checks=len(errors),max_abs_difference=max(errors),
                reference=TABLE,replay=digest(out/"main.csv"))


def run(cal, spacecraft, out):
    archive = cal/"artifacts/AlphaSolar-Bench-v1.1.0.zip"
    require(digest(archive)==KIT,"Wrong release")
    out.mkdir(parents=True,exist_ok=False)
    kit = out/"kit"
    extract(archive,kit)
    ref = out/"r2/references"
    ref.mkdir(parents=True)
    report = dict(kit=KIT,d1=d1(cal,ref/"c1_reference.npz"))
    shutil.copyfile(cal/"dst-grid/legacy.npz",ref/"c2_reference.npz")
    for task in ("c1","c2"):
        check_reference(ref/(task+"_reference.npz"),kit,task)
    # Require all 16 inputs before the old downloader runs. It will only
    # inspect local data and write its own receipts into this new directory.
    cache = out/"spacecraft"
    cache.mkdir()
    files = json.loads((kit/"c5/core/results/receipts.json").read_bytes())["files"]
    require(len(files)==16,"D3 archive count")
    for obj in files.values():
        name = Path(obj["file"]).name
        shutil.copyfile(spacecraft/name,cache/name)
    env = dict(os.environ,OMP_NUM_THREADS="1",OPENBLAS_NUM_THREADS="1",MKL_NUM_THREADS="1",
               PYTHONUTF8="1",PYTHONDONTWRITEBYTECODE="1",PYTHONNOUSERSITE="1",LOKY_MAX_CPU_COUNT="1")
    env.pop("PYTHONPATH",None)
    for cmd in ([kit/"replay_c5.py",cache,out/"c5"],
                [kit/"benchmark.py","table","--run",out],[kit/"check.py","--run",out]):
        subprocess.run([sys.executable,"-B",*cmd],check=True,env=env)
    report.update(table=table(out),kit_checks=json.loads((out/"checks.json").read_bytes()),
                  d3=json.loads((out/"c5/verification.json").read_bytes()),status="passed")
    with (out/"original-check.json").open("x",encoding="utf8",newline="\n") as f:
        json.dump(report,f,indent=2,allow_nan=False)
        f.write("\n")
    print("Original release",report["table"])


if __name__=="__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--calendar",type=Path,required=True)
    p.add_argument("--spacecraft",type=Path,required=True)
    p.add_argument("--out",type=Path,required=True)
    a = p.parse_args()
    run(a.calendar.resolve(),a.spacecraft.resolve(),a.out.resolve())
