"""Replay the paper's calendar studies on a CPU, then verify 75 published tables.

Run inside the locked Python 3.11 environment. This includes the Dst quarterly
decision and delivery tests, MAE, D3 verification priorities, training support and joint first-place tolerances.
Historical image training and event analyses use the legacy artifacts.
"""
import argparse
from datetime import datetime,timezone
import hashlib
import json
import os
from pathlib import Path
import platform
import subprocess
import sys
from time import perf_counter

ROOT = Path(__file__).resolve().parents[1]
SELECTION = "3e49fca7d8aa9b05d9bfd027b6e5547a5853826b252cfc2d57db6ae89d93d275"


def main(a):
    started = datetime.now(timezone.utc).isoformat(timespec="seconds")
    begin = perf_counter()
    run = a.run.absolute()
    cache = a.cache.absolute() if a.cache else run/"inputs"
    expected = a.expected.absolute() if a.expected else cache/"expected"
    if run.exists():
        raise FileExistsError("Use a new directory for --run. Previous outputs are never overwritten.")
    env = dict(os.environ, LOKY_MAX_CPU_COUNT="1", OMP_NUM_THREADS="1", MKL_NUM_THREADS="1",
               OPENBLAS_NUM_THREADS="1", PYTHONUTF8="1", PYTHONHASHSEED="0", PYTHONNOUSERSITE="1")
    stages = []
    def call(script,*parts):
        before = perf_counter()
        print("Stage",script,flush=True)
        subprocess.run([sys.executable,"-B",ROOT/script,*parts],env=env,check=True)
        stages.append(dict(script=script,seconds=round(perf_counter()-before,3)))
    common = ["--run",run,"--revision",a.revision,
              *(["--offline"] if a.offline else []),
              *(["--expected",expected] if a.expected else []),
              *(["--cache",cache] if a.cache else [])]
    bundle = not (a.individual or a.offline or a.cache or a.expected or a.kit or a.references
                  or a.revision == "full-materials")
    call("reproduce/verify_benchmark.py","--extended",*common,
         *(["--bundle"] if bundle else []),
         *(["--kit",a.kit] if a.kit else []),
         *(["--references",a.references] if a.references else []))
    call("experiments/absolute-loss/run.py",*common)
    call("experiments/time-transfer/review/run.py","--run",run,"--cache",cache)
    call("reproduce/check_review.py","--run",run,"--out",run/"review/cli.json")
    call("experiments/dst-history/decision/delivery/run.py","--run",run,"--cache",cache,
         "--expected",expected)
    call("experiments/training-coverage/run.py","--run",run,"--cache",cache)
    call("experiments/time-transfer/near_first.py","--run",run,"--cache",cache)
    kit_name = json.loads((ROOT/"ARTIFACTS.json").read_bytes())["core"]["file"]
    call("reproduce/check_archive_growth.py","--cache",cache,
         "--kit",run/"calendar/artifacts"/kit_name,"--out",run/"growth-check.json")
    call("reproduce/compare_results.py","--near-first","--run",run,"--reference",expected,
         "--out",run/"paper-comparison.json",
         *([] if a.offline else ["--download","--revision",a.revision]))
    call("reproduce/check_comparison.py","--near-first","--reference",expected,
         "--out",run/"comparison-tests.json")
    def read(name):
        return json.loads((run/name).read_bytes())
    def sha(name):
        return hashlib.sha256((run/name).read_bytes()).hexdigest()
    if read("review/verification.json")["integer_sha256"]!=SELECTION:
        raise ValueError("One-hour choices differ from the public digest")
    comparison = read("paper-comparison.json")
    proofs = ["verification.json","absolute/checks.json","absolute-comparison.json",
              "review/choice-seal.json","review/scoring.json","review/verification.json",
              "review/minimum-check.json","review/cli.json","delivery/choice-seal.json","delivery/scores.json",
              "delivery/checks.json","training/forecast-seal.json","training/score-seal.json",
              "training/checks.json","training/scheduled-check.json","near-first/cost-seal.json",
              "near-first/checks.json","growth-check.json","paper-comparison.json","comparison-tests.json"]
    if comparison["tables"]!=75 or any(read(k).get("status","passed")!="passed" for k in proofs):
        raise ValueError("Verification not complete")
    record = dict(status="passed",started_utc=started,seconds=round(perf_counter()-begin,2),
                  os=platform.system(),architecture=platform.machine(),python=platform.python_version(),
                  offline=a.offline,bundled=bundle,reference_revision=None if a.offline else a.revision,
                  stages=stages,proofs={k:sha(k) for k in proofs},
                  **{k:comparison[k] for k in ("tables","csv_rows","values","identical_bytes",
                                               "maximum_difference","changed_bindings","changed_values")})
    with (run/"paper-verification.json").open("x",encoding="utf8",newline="\n") as f:
        json.dump(record,f,indent=2,allow_nan=False)
        f.write("\n")
    print("Passed",record["tables"],"tables in",record["seconds"],"seconds.")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--run",required=True,type=Path,help="New output directory")
    p.add_argument("--cache",type=Path,help="Previously populated RUN/inputs")
    p.add_argument("--kit",type=Path,help="Pinned v1.1.0 ZIP")
    p.add_argument("--references",type=Path,help="Historical Windows checks, default CACHE/references")
    p.add_argument("--expected",type=Path,help="75 public references, default CACHE/expected")
    from public_materials import REVISION
    p.add_argument("--revision",default=REVISION,help="Materials commit (default: pinned SHA) or full-materials")
    p.add_argument("--individual", action="store_true",help="Fetch each GitHub input separately")
    p.add_argument("--offline",action="store_true",help="Supply --cache and --kit. No network requests.")
    main(p.parse_args())
