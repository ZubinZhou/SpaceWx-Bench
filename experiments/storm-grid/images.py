"""Inspect the locked image manifest, probe object versions, or re-encode.

Inspect mode needs no packages or network. Full encoding is a separate opt-in GPU job.
"""

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys

SURYA = Path(__file__).resolve().parents[1] / "surya"
MANIFEST = "940533ea1627b0610b9dd8165c78c0c62e15b4f8ac2c12af9d7ef938b10c4b73"


def inventory(study):
    raw = (study / "native.json").read_bytes()
    if hashlib.sha256(raw).hexdigest() != MANIFEST:
        raise ValueError("Changed native input list")
    manifest = json.loads(raw)
    plan = {t: r["data"] for t, r in sorted(manifest.items())}
    files = {}
    for pair in plan.values():
        if len(pair) != 2:
            raise ValueError("Expected two frames per input")
        for row in pair:
            k = row["key"]
            if not re.fullmatch(r"[0-9]{4}/[0-9]{2}/[0-9]{8}_[0-9]{4}\.nc", k):
                raise ValueError("Invalid archive key")
            if k in files and files[k] != row:
                raise ValueError("Conflicting entry " + k)
            files[k] = row
    if len(files) != len({Path(k).name for k in files}):
        raise ValueError("Repeated filename")
    print(
        f"{len(plan)} pairs, {len(files)} frames, {sum(r['bytes'] for r in files.values()):,} native bytes"
    )
    return plan, files


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--study", required=True, type=Path)
    request = p.add_mutually_exclusive_group()
    request.add_argument(
        "--probe", type=Path, help="Test archive range requests and save a JSON report"
    )
    request.add_argument(
        "--encode", type=Path, help="Fresh native cache and encoding output directory"
    )
    p.add_argument("--gpu", help="Select the single CUDA device for encoding")
    p.add_argument("--workers", type=int, choices=range(1, 5), default=2)
    a = p.parse_args()
    plan, frames = inventory(a.study)
    if not a.probe and not a.encode:
        return
    sys.path.insert(0, str(SURYA))
    import fetch_surya_assets as assets
    from reproduce import verified_code, verify

    verify()
    # Reuse the version-checked Surya fetcher with this study's exact input set.
    assets.objects = lambda: dict(frames)
    if a.probe:
        assets.probe(a.probe, a.workers)
        return
    if not a.gpu or "," in a.gpu:
        p.error("Specify one CUDA index or UUID with --gpu")
    job = a.encode.resolve()
    job.mkdir(parents=True, exist_ok=True)
    listing = job / "image-plan.json"
    if listing.exists():
        if json.loads(listing.read_bytes()) != plan:
            raise ValueError("Refusing to replace a different image plan")
    else:
        with listing.open("x", encoding="utf8") as f:
            json.dump(plan, f, indent=2)
    assets.prepare(job, a.workers)
    verified_code(job)
    env = {
        **os.environ,
        "CUDA_VISIBLE_DEVICES": a.gpu,
        "OPENBLAS_NUM_THREADS": "1",
        "MKL_NUM_THREADS": "1",
        "OMP_NUM_THREADS": "1",
    }
    subprocess.run(
        [
            sys.executable,
            "-B",
            str(SURYA / "extract_surya_queued.py"),
            "--job",
            str(job),
            "--out",
            str(job / "features"),
            "--plan",
            str(listing),
        ],
        env=env,
        check=True,
    )


if __name__ == "__main__":
    main()
