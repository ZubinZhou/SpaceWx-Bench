"""Prepare a fresh installation and reproduce AlphaSolar-Bench 1.1.0 from public sources."""
from argparse import ArgumentParser
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from hashlib import sha256
from pathlib import Path
from zipfile import ZipFile
import json
import os
import subprocess
import sys

REGISTERED_SHA256 = "4d4a0ff1c7d8a08c4a4bbb20f7fdbdffdd2ae160ea62df0e364162d94470b9ba"

def run(command, log, env):
    with log.open("wb") as out:
        result = subprocess.run([str(item) for item in command], stdout=out, stderr=subprocess.STDOUT, env=env)
    if result.returncode:
        raise RuntimeError(f"{command[1:3]} exited {result.returncode}. Read {log.name}")

def interpreter(envdir):
    subpath = "Scripts/python.exe" if os.name == "nt" else "bin/python"
    return envdir / subpath

def setup(base, tag, req, workdir, env):
    envdir = workdir / "env" / tag
    run([base,"-m","venv",envdir], workdir / f"{tag}-venv.log",env)
    python = interpreter(envdir)
    install = [python, "-m","pip","--isolated","--disable-pip-version-check","install","--no-cache-dir",
               "--only-binary=:all:", "--index-url","https://pypi.org/simple","-r",req]
    run(install,workdir / f"{tag}-install.log",env)
    run([python,"-m","pip","check"],workdir / f"{tag}-pip-check.log",env)
    run([python,"-m","pip","list","--format=json"],workdir / f"{tag}-deps.json",env)
    return str(python)

def prepare(args):
    workdir = args.work.resolve()
    if workdir.exists():
        raise ValueError("Select a fresh directory for each experiment")
    if sha256(args.kit.read_bytes()).hexdigest() != REGISTERED_SHA256:
        raise ValueError("Unexpected artifact SHA-256")
    workdir.mkdir(parents=True)
    kit = workdir / "kit"
    with ZipFile(args.kit) as z:
        z.extractall(kit)
    env = dict(os.environ, PYTHONUTF8="1", PYTHONNOUSERSITE="1", PYTHONDONTWRITEBYTECODE="1",
               LOKY_MAX_CPU_COUNT="1", OMP_NUM_THREADS="1")
    env.pop("PYTHONPATH",None)
    started = datetime.now(timezone.utc).isoformat()
    def fetch():
        run([sys.executable,"-B",kit/"r2/fetch_public.py","--manifest",kit/"r2/public_manifest.zip",
             "--scope","public-subset","--work",workdir/"r2_downloads"],workdir/"r2-fetch.log",env)
        result = json.loads((workdir/"r2_downloads/public_receipts.json").read_bytes())
        if result["exact_missing"]:
            raise ValueError(f"{len(result['exact_missing'])} R2 sources unavailable")
    def fetch_c5():
        run([sys.executable,"-B",kit/"c5/core/retrieve.py","--data",workdir/"c5_downloads"],
            workdir/"c5-fetch.log",env)
    with ThreadPoolExecutor(max_workers=5) as pool:
        workers = {tag:pool.submit(setup,base,tag,kit/req,workdir,env) for tag,base,req in (
            ("c1",args.python39,"r2/requirements-c1.txt"),("plot",args.python39,"r2/requirements-figure.txt"),
            ("c2",args.python311,"r2/requirements-c2.txt"))}
        workers["r2_fetch"] = pool.submit(fetch)
        workers["c5_fetch"] = pool.submit(fetch_c5)
    completed = {}
    failures = {}
    for tag, job in workers.items():
        try:
            completed[tag] = job.result()
        except Exception as exc:
            failures[tag] = str(exc)
    manifest = dict(started_utc=started,finished_utc=datetime.now(timezone.utc).isoformat(),
                    errors=failures,stage="preparation",completed=list(completed))
    (workdir/"receipt.json").write_text(json.dumps(manifest,indent=2),encoding="utf8")
    if failures:
        raise RuntimeError(failures)
    command = [completed["c1"],"-B",kit/"benchmark.py","reproduce","--python-c2",completed["c2"],
               "--python-figure",completed["plot"],"--source-r2",workdir/"r2_downloads/exact",
               "--source-c5",workdir/"c5_downloads","--run",workdir/"replay"]
    run(command,workdir/"replay.log",env)
    manifest.update(stage="complete",finished_utc=datetime.now(timezone.utc).isoformat(),
                    main_csv_sha256=sha256((workdir/"replay/main.csv").read_bytes()).hexdigest(),
                    checks=json.loads((workdir/"replay/checks.json").read_bytes()))
    (workdir/"receipt.json").write_text(json.dumps(manifest,indent=2),encoding="utf8")
    print(manifest["stage"],manifest["main_csv_sha256"])

if __name__=="__main__":
    p=ArgumentParser(description=__doc__)
    p.add_argument("--kit",type=Path,required=True)
    p.add_argument("--work",type=Path,required=True)
    p.add_argument("--python39",type=Path,required=True)
    p.add_argument("--python311",type=Path,required=True)
    prepare(p.parse_args())
