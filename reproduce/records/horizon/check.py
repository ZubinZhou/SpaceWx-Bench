"""Verify the historical lead study, optionally replay it in a fresh directory."""

import argparse
import sys
import json
import os
import platform
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from protocol import HERE, archive, require, sha, write, dump
from readout import check, summary
from viewer import render


def preflight():
    names = set()
    for line in (HERE / "SHA256SUMS").read_text(encoding="utf8").splitlines():
        h, k = line.split("  ", 1)
        path = HERE / k
        require(
            path.resolve().is_relative_to(HERE) and k not in names and len(h) == 64,
            "unsafe or duplicate entry",
        )
        names.add(k)
        require(sha(path.read_bytes()) == h, "changed file " + k)
    require(
        {
            "check.py",
            "tables.zip",
            "expected.json",
            "Weights.html",
            "protocol.py",
            "README.md",
        }
        <= names,
        "incomplete kit",
    )
    return len(names)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    mode = p.add_mutually_exclusive_group()
    mode.add_argument("--extract", type=Path, help="write the checked numerical tables")
    mode.add_argument(
        "--replay", type=Path, help="recompute and independently verify all outputs"
    )
    args = p.parse_args()
    files = preflight()
    pin = check()
    print(
        "Checked",
        files,
        "files, the archived summaries, a named-set tie and the viewer",
        flush=True,
    )
    if args.extract:
        args.extract.mkdir(parents=True, exist_ok=False)
        with archive((HERE / "tables.zip").read_bytes()) as z:
            for name in pin["tables"]:
                to = args.extract / name
                require(
                    to.resolve().is_relative_to(args.extract.resolve()), "archive path"
                )
                write(to, z.read(name))
        print("Extracted", len(pin["tables"]), "tables and records")
    if not args.replay:
        return
    for variable in (
        "OPENBLAS_NUM_THREADS",
        "MKL_NUM_THREADS",
        "BLIS_NUM_THREADS",
        "OMP_NUM_THREADS",
    ):
        os.environ[variable] = "1"
    import numpy as np
    from select_rules import plan
    from experiments import execute
    from seasons import trends
    from application import outcome
    from regions import build
    import audit_grids
    import audit_plans
    import audit_regions
    import selftest
    from sealed import check_plans

    root = args.replay.resolve()
    root.mkdir(parents=True, exist_ok=False)
    plans = root / "plans"
    print("Replay", platform.python_version(), np.__version__, flush=True)
    plan(plans)
    check_plans(plans)
    print("Verified earlier choices before testing", flush=True)
    for name in ("solar", "fitted", "demand"):
        execute(plans, root / name, name)
    trends(plans, root / "chronology")
    for name in ("US", "GB"):
        outcome(plans, root / name, name)
    build(plans, root / "guide")
    actual = {
        v.relative_to(root).as_posix(): v.read_bytes()
        for v in root.rglob("*")
        if v.is_file()
    }
    signed = {name: sha(b) for name, b in actual.items()}
    if signed != pin["tables"]:
        changed = sorted(
            k
            for k in set(signed) | set(pin["tables"])
            if signed.get(k) != pin["tables"].get(k)
        )
        raise ValueError("Replay mismatch in " + ", ".join(changed))
    require(
        sha(dump(summary(actual))) == pin["summary"]
        and sha(render(actual)) == pin["viewer"],
        "derived displays",
    )
    print("All numerical files agree. Starting independent calculations.", flush=True)
    tests = dict(
        grids=audit_grids.audit(root),
        policies=audit_plans.audit(plans, root),
        regions=audit_regions.audit(root / "guide/regions.json"),
        small=selftest.run(),
    )
    require(
        tests == json.loads((HERE / "audit.json").read_bytes())
        and sha(dump(tests)) == pin["audit"],
        "independent verification",
    )
    write(root / "audit.json", dump(tests))
    print(
        "Replicated tables, independent checks and viewer",
        write(root / "verified.json", dump(pin)),
        flush=True,
    )


if __name__ == "__main__":
    main()
