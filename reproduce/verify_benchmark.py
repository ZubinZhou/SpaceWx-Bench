"""Rebuild the primary calendars, user example, policy contrasts and temporal checks.

Use a fresh output directory. Downloaded data can be reused via --cache and --kit.
This stays on the CPU. It does not rerun the separately versioned image and event work.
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
HIST = "experiments/dst-history/"
WIND = "experiments/wind-history/"
D3 = "experiments/time-transfer/"
POLICY = "experiments/coverage-robustness/"
EXAMPLE = "examples/calendar-external/"


def read(path):
    return json.loads(path.read_bytes())


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def verify(args):
    py = Path(sys.executable)
    env = dict(os.environ, LOKY_MAX_CPU_COUNT="1",OMP_NUM_THREADS="1",MKL_NUM_THREADS="1",
               OPENBLAS_NUM_THREADS="1",PYTHONUTF8="1",PYTHONHASHSEED="0",PYTHONNOUSERSITE="1")
    if sys.version_info[:2]!=(3,11):
        raise ValueError("Run this command under the specified Python 3.11 environment")
    version = subprocess.check_output([args.python_d1,"-B","-c",
              "import platform; print(platform.python_version())"],env=env,text=True).strip()
    if not version.startswith(("3.9.","3.11.")):
        raise ValueError("--python-d1 must name a Python 3.9 or Python 3.11 executable")
    run = args.run.absolute()
    cache = args.cache.absolute() if args.cache else run/"inputs"
    references = args.references.absolute() if args.references else cache/"references"
    if args.offline and not args.kit:
        raise ValueError("Supply the pinned --kit in offline mode")
    if args.offline and not args.cache:
        raise ValueError("Supply the populated --cache in offline mode")
    if args.bundle and (not args.extended or args.cache or args.kit or args.offline
                        or args.expected or args.references):
        raise ValueError("--bundle requires --extended, online mode and no external input paths")
    run.mkdir(exist_ok=False,parents=True)
    start = perf_counter()
    stamp = datetime.now(timezone.utc).isoformat(timespec="seconds")
    times = []
    def call(script,*parts):
        label = " ".join([script]+([parts[0]] if parts and type(parts[0])==str and not parts[0].startswith("-") else []))
        print("Running",label,flush=True)
        before = perf_counter()
        subprocess.run([py,"-B",ROOT/script,*parts],check=True,env=env)
        times.append({"command":label,"seconds":round(perf_counter()-before,3)})
    cal = run/"calendar"
    cal_check = run/"calendar-check.json"
    study = run/"study"
    dst = run/"dst-ridge"
    ridge = dst/"ridge.csv"
    submissions = run/"median"
    d3 = run/"transfer"
    hist = run/"dst-history"
    wind = cache/"wind"
    craft = cache/"spacecraft"
    src = cache/"omni-source"
    new = cache/"transfer"
    early = cache/"early"
    wind_early = cache/"wind-early"
    kit_path = args.kit
    if args.bundle:
        from public_materials import prepare
        prepare(cache, args.revision)
        kit_path = cache/"release.zip"
    kit = ["--kit",kit_path] if kit_path else []
    off = ["--offline"] if args.offline else []
    if args.offline:
        options = ["--wind",wind,"--spacecraft",craft,"--omni",src/"omni"]
    else:
        options = ["--cache",cache]
        if (src/"omni").is_dir():
            options += ["--omni",src/"omni"]
    call("reproduce/run_calendar.py","replay","--python-d1",args.python_d1,
         "--run",cal,*options,*kit)
    recent = cal/"dst-grid/source/omni"
    if not args.offline and not (src/"omni").exists():
        # Keep a portable replay cache. Never change the original raw files.
        import shutil
        shutil.copytree(recent,src/"omni")
    call("reproduce/check_calendar.py","--run",cal,"--out",cal_check)
    for sub in ("run","verify"):
        call(POLICY+"d2/"+sub+".py","--run",cal,"--out",dst)
    call(POLICY+"study.py","--run",cal,"--ridge",ridge,"--out",study)
    call(POLICY+"verify.py","--run",cal,"--study",study,"--out",run/"arithmetic.json")
    call(POLICY+"check.py","--run",cal,"--study",study,"--ridge",ridge,"--out",run/"cross-check.json")
    call(EXAMPLE+"submit.py","--run",cal,"--out",submissions)
    call(EXAMPLE+"isolate.py","--run",cal,"--submissions",submissions,"--out",run/"isolation.json")
    call(EXAMPLE+"score.py","--run",cal,"--submissions",submissions,"--out",run/"median-scores")
    call("reproduce/check_references.py","--run",run,"--references",references,*off,
         "--out",run/"reference-check.json")
    call("reproduce/check_portability.py","--run",run,"--references",references,
         "--out",run/"portability-tests.json")
    call(D3+"data.py","fetch","--cache",new,"--original",craft,*off)
    call(D3+"data.py","calendars","--cache",new,"--out",d3)
    d3_args = ["--cache",new,"--out",d3]
    call(D3+"forecast.py",*d3_args)
    call(D3+"score.py",*d3_args,"--original-ledger",cal/"input-grid/d3/ledger.csv")
    call(D3+"check_scores.py",*d3_args)
    call(D3+"recovery.py",*d3_args)
    call(D3+"leaderboard.py",*d3_args)
    call(D3+"check_winners.py",*d3_args)
    call("reproduce/check_winners_cli.py","--run",run,"--out",run/"winner-cli.json")
    windstudy = run/"wind-history"
    call(WIND+"inputs.py","calendars",windstudy)
    if not args.offline:
        call(WIND+"inputs.py","fetch",wind_early)
    wind_dir = wind/"wind" if (wind/"wind").is_dir() else wind
    wind_args = ["--old",wind_early,"--recent",wind_dir,"--out",windstudy,"--calendar",cal]
    for script in ("forecast","scores","check"):
        call(WIND+script+".py",*wind_args)
    call("reproduce/check_policies.py","--run",run,"--out",run/"policy-tests.json")
    call(HIST+"archives.py","calendars",hist)
    if not args.offline:
        call(HIST+"archives.py","fetch",early)
    hist_args = ["--early",early,"--recent",recent,"--out",hist]
    call(HIST+"train.py",*hist_args)
    call(HIST+"scores.py",*hist_args,"--grid",cal/"dst-grid/inputs/grid.csv")
    call(HIST+"check_metrics.py",*hist_args)
    call(HIST+"check_fits.py",*hist_args)
    call(HIST+"timing.py",*hist_args,"--grid",cal/"dst-grid/inputs/grid.csv")
    call("reproduce/input_inventory.py","--cache",cache,"--out",run/"input-inventory.json")
    call("reproduce/score_original.py","--calendar",cal,"--spacecraft",craft,"--out",run/"original")
    proofs = ["calendar-check.json","cross-check.json","arithmetic.json","reference-check.json",
              "median/checks.json","isolation.json","transfer/scoring.json","transfer/audit.json",
              "transfer/recovery.json","dst-history/scoring.json","dst-history/input-audit.json",
              "dst-history/score-audit.json","dst-history/rotations.csv","dst-history/denominator.csv",
              "wind-history/scoring.json","wind-history/audit.json","wind-history/clock.csv",
              "portability-tests.json","policy-tests.json","original/original-check.json",
              "transfer/winner-check.json","winner-cli.json","input-inventory.json"]
    if args.extended:
        # Acquire only the two already published candidate rosters before the
        # new comparison. The new-period scores are checked after scoring.
        expected = args.expected.absolute() if args.expected else cache/"expected"
        if not args.offline:
            from compare_results import download
            download(expected, "7a51597120593c9b47b958a17b84ad726a972ce1",
                     keys=["dst-history/historical-models.csv", "dst-history/recent-models.csv"])
        extra = ["--run", run, "--out", run/"decision", "--reference", expected/"dst-history",
                 "--history", early, "--cache", cache/"decision", *off]
        for job in ("prepare", "choose", "score", "verify"):
            call(HIST+"decision/"+job+".py", *extra)
        call("reproduce/input_inventory.py", "--cache", cache, "--out", run/"extended-inventory.json",
             "--extended")
        learning, fitted = run/"folds", run/"fitted"
        call("reproduce/prepare_folds.py", "--calendar", cal, "--cache", cache, "--out", learning)
        call("examples/fit/train.py", "--folds", learning, "--out", fitted)
        call("examples/fit/check.py", "--folds", learning, "--calendar", cal, "--ridge", ridge,
             "--predictions", fitted, "--out", fitted/"checks.json")
        for task in ("wind-field-grid", "dst-grid", "psp-to-solo-grid", "solo-to-psp-grid"):
            call("reproduce/run_calendar.py", "score", "--task", task, "--run", cal,
                 "--csv", fitted/(task+".csv"), "--out", fitted/"scores"/(task+".json"),
                 *(["--partial"] if "-to-" in task else []))
        call("reproduce/compare_results.py", "--run", run, "--reference", expected,
             "--out", run/"comparison.json", "--extended",
             *(["--revision", args.revision, "--download"] if not args.offline else []))
        proofs.extend(["extended-inventory.json","fitted/checks.json", "decision/verification.json", "comparison.json",
                       "decision/forecast-seal.json", "decision/choice-seal.json"])
    record = dict(status="passed",started_utc=stamp,seconds=round(perf_counter()-start,2),
                  os=platform.system(),architecture=platform.machine(),python=platform.python_version(),
                  python_d1=version,offline=args.offline,cache_given=bool(args.cache),kit_given=bool(args.kit),
                  extended=args.extended,bundled=args.bundle,script_sha256=sha(Path(__file__)),steps=times,proofs={n:sha(run/n) for n in proofs})
    with (run/"verification.json").open("x",encoding="utf8",newline="\n") as f:
        json.dump(record,f,indent=2)
        f.write("\n")
    print("Passed",len(times),"steps in",record["seconds"],"seconds.")


if __name__=="__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--python-d1",type=Path,default=Path(sys.executable),
                   help="Use a separate Wind interpreter for a historical replay. The default uses Python 3.11 for all tasks.")
    p.add_argument("--run",required=True,type=Path)
    p.add_argument("--cache",type=Path,help="Data and public reference cache. Defaults to RUN/inputs")
    p.add_argument("--kit",type=Path,help="Pinned core ZIP")
    p.add_argument("--references",type=Path,help="Directory of published reference tables")
    p.add_argument("--offline",action="store_true",help="Use the populated cache and kit only")
    p.add_argument("--extended",action="store_true",
                   help="Include quarterly decisions, the fitted example and comparison with all 52 tables")
    p.add_argument("--expected",type=Path,help="Directory for the 52 reference files (default CACHE/expected)")
    p.add_argument("--revision",default="full-materials",help="Full-materials commit for downloading results")
    p.add_argument("--bundle", action="store_true", help="Get core and checks from one fixed public ZIP")
    verify(p.parse_args())
