"""Solve and audit both deadline tasks with a common archive. No fitting or network.

Supply a new --out directory. With --reference COMPANION the three tables
and all certificates are compared byte for byte. With --baseline OUTPUTS
audit against results of an independent local call to updates.py.
"""

import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
EXP = ROOT / "experiments/kp"


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def call(script, *args):
    subprocess.run([sys.executable, "-B", script, *args], check=True)


def run(out, reference, baseline):
    clock = time.monotonic()
    source = reference / "outputs" if reference else baseline
    if not any(source.glob("products/envelopes.csv")):
        raise ValueError("Missing earlier results directory")
    out.mkdir(parents=True, exist_ok=False)
    output = out / "outputs/shared"
    audit = out / "checks"
    audit.mkdir()
    call(ROOT / "reproduce/check_archive_bounds.py", audit / "archive-bounds.json")
    call(EXP / "shared.py", output)
    proof = audit / "joint-examples.json"
    (output / "certificates.json").rename(proof)
    call(EXP / "recover_joint.py", output / "recovery.csv")
    call(EXP / "check_shared.py", output, proof, source, audit / "joint.json")
    files = {}
    rows = 0
    for path in sorted([*output.glob("*.csv"), *audit.glob("*.json")]):
        name = path.relative_to(out).as_posix()
        files[name] = sha(path)
        if reference and files[name] != sha(reference / name):
            raise ValueError("Joint mismatch " + name)
        if path.suffix == ".csv":
            rows += len(path.read_bytes().splitlines()) - 1
    report = dict(
        status="passed",
        compared=bool(reference),
        files=files,
        rows=rows,
        seconds=round(time.monotonic() - clock, 2),
    )
    (out / "report.json").write_bytes((json.dumps(report, indent=2) + "\n").encode())
    print(
        "Verified",
        rows,
        "rows",
        "against the reference" if reference else "with local baseline tables",
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out", type=Path, required=True)
    sources = p.add_mutually_exclusive_group(required=True)
    sources.add_argument("--reference", type=Path)
    sources.add_argument("--baseline", type=Path)
    a = p.parse_args()
    run(a.out, a.reference, a.baseline)
