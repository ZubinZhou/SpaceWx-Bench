"""Reissue, select, score and audit. Pass a new output directory."""

import argparse
import os
from pathlib import Path
import sys

for v in (
    "OMP_NUM_THREADS",
    "OPENBLAS_NUM_THREADS",
    "MKL_NUM_THREADS",
    "BLIS_NUM_THREADS",
    "NUMEXPR_NUM_THREADS",
):
    os.environ[v] = "1"
sys.path.insert(0, str(Path(__file__).resolve().parent))


def execute(root, tz=False):
    import numpy
    from records import HERE, credit, check, load, save, canonical, manifest
    import issue
    import choose
    import score
    import extra
    import time_checks
    import verify

    check(
        sys.version_info[:2] == (3, 11) and numpy.__version__ == "2.2.6",
        "use Python 3.11 and the pinned NumPy version",
    )
    expected = load(HERE / "expected.json")
    root.mkdir(parents=True, exist_ok=False)
    credit(root)
    job = [
        ("offered", issue.issue, []),
        ("frozen", choose.sealed, ["offered"]),
        ("primary", score.score, ["offered", "frozen"]),
        ("mechanisms", extra.additions, ["offered", "frozen", "primary"]),
        ("years", time_checks.temporal, ["mechanisms"]),
        (
            "checks",
            verify.verify,
            ["offered", "frozen", "primary", "mechanisms", "years"],
        ),
    ]
    complete = {}
    for stage, worker, requires in job:
        print("Checking", stage, flush=True)
        args = [root / k for k in requires] + [root / stage]
        worker(*args, **({"tz": tz} if stage == "checks" else {}))
        complete[stage] = manifest(root / stage)
        check(complete[stage] == expected[stage], stage + " result mismatch")
    check(complete == expected, "stage inventory")
    receipt = save(root / "verified.json", canonical(complete))
    print("PASS", receipt, flush=True)
    return complete


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("out", type=Path)
    ap.add_argument(
        "--zoneinfo",
        action="store_true",
        help="also require the system Europe/London time zone in the independent check",
    )
    a = ap.parse_args()
    execute(a.out, a.zoneinfo)
