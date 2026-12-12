"""Rebuild native feature vectors and the two registered readouts."""
import argparse
import json
import os
import subprocess
import sys
from pathlib import Path
from zipfile import ZipFile
from fetch_surya_assets import prepare, MODEL, SOURCE, sha

HERE=Path(__file__).resolve().parent

def verify():
    for line in (HERE/"SHA256SUMS").read_text(encoding="utf8").splitlines():
        digest,name=line.split("  ",1)
        if sha(HERE/name)!=digest:
            raise ValueError("Kit integrity failure: "+name)

def verified_code(job):
    archive=job/"code/official-source.zip"
    if sha(archive)!=MODEL["code/official-source.zip"][1]:
        raise ValueError("Code archive differs")
    with ZipFile(archive) as src:
        prefix="Surya-"+SOURCE+"/"
        for info in src.infolist():
            if not info.filename.startswith(prefix) or ".." in Path(info.filename).parts:
                raise ValueError("Unexpected archive layout")
            if info.is_dir():
                continue
            f=job/"code"/info.filename
            data=src.read(info)
            if f.is_file() and f.read_bytes()!=data:
                raise ValueError("Extracted official code differs: "+info.filename)
            if not f.is_file():
                f.parent.mkdir(exist_ok=True,parents=True)
                f.write_bytes(data)

def run(args):
    verify()
    if args.run.exists():
        raise ValueError("Choose a new run directory")
    job=args.image_cache.resolve()
    prepare(job,args.download_workers)
    verified_code(job)
    args.run.mkdir(parents=True)
    manifest=json.loads((HERE/"input_manifest.json").read_bytes())
    plan=args.run/"image_plan.json"
    plan.write_text(json.dumps({a:r["data"] for a,r in sorted(manifest.items())})+"\n",encoding="utf8")
    env={**os.environ,"CUDA_VISIBLE_DEVICES":args.gpu,"OPENBLAS_NUM_THREADS":"1","MKL_NUM_THREADS":"1","OMP_NUM_THREADS":"1"}
    subprocess.run([sys.executable,"-B",str(HERE/"extract_surya_queued.py"),"--job",str(job),
                    "--out",str(args.run/"features"),"--plan",str(plan)],env=env,check=True)
    for task,python in (("c1",args.python_c1),("c2",args.python_c2)):
        subprocess.run([str(python.resolve()),"-B",str(HERE/"readout.py"),"--task",task,
                        "--kit",str(args.benchmark.resolve()),"--source",str(args.scalar_source.resolve()),
                        "--run",str(args.benchmark_run.resolve()),"--features",str(args.run/"features"),
                        "--out",str(args.run/task)],check=True)

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for name in ("image-cache","benchmark","benchmark-run","scalar-source","python-c1","python-c2","run"):
        p.add_argument("--"+name,type=Path,required=True)
    p.add_argument("--gpu",required=True,help="One visible idle BF16-capable CUDA device UUID or index")
    p.add_argument("--download-workers",type=int,default=4)
    run(p.parse_args())
