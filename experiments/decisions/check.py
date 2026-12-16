"""Offline kit verification in a fresh output directory, CPython 3.11."""

from pathlib import Path
import csv
import hashlib
import json
import sys
import subprocess
import os

here = Path(__file__).resolve().parent
base = here.parents[1]


def sha(f):
    return hashlib.sha256(f.read_bytes()).hexdigest()


def main(out):
    if not __debug__ or sys.version_info[:2] != (3, 11):
        raise RuntimeError("Use CPython 3.11 without optimization")
    out.mkdir(exist_ok=False, parents=True)
    for line in (base / "SHA256SUMS").read_text().splitlines():
        digest, name = line.split("  ")
        if digest != sha(base / name):
            raise ValueError(name)

    def run(path, *args, stdlib=False):
        subprocess.run(
            [sys.executable, "-IBS" if stdlib else "-IB", path, *args],
            cwd=base,
            check=True,
            env=dict(
                os.environ,
                OPENBLAS_NUM_THREADS="1",
                OMP_NUM_THREADS="1",
                MKL_NUM_THREADS="1",
            ),
        )

    run(here / "participant.py", "reference", out / "demo", stdlib=True)
    run(
        here.parent / "replication/test_task.py",
        "--reference",
        "reference",
        "--out",
        out / "controls",
        stdlib=True,
    )
    run(here / "events.py", out)
    run(here / "audit_pairs.py", out)
    run(here / "decide.py", out)
    run(here / "audit_solar.py", out)
    checks = {}
    for f in sorted((here / "results").iterdir()):
        source = (
            out / "demo" / f.name
            if f.name in ("frozen.json", "comparison.csv")
            else out / f.name
        )
        checks[f.name] = sha(source)
        if checks[f.name] != sha(f):
            # Python libm can differ across operating systems.
            if f.name == "frozen.json":
                # Native and the fixed blend have no transcendental functions.
                # Check logistic scores separately, not by cross-platform float strings.
                got, want = [json.loads(v.read_bytes()) for v in (source, f)]
                for key in ("views", "code"):
                    assert got[key] == want[key]
                for key in ("native", "blend"):
                    assert got["submissions"][key] == want["submissions"][key]
                continue
            if f.name != "comparison.csv":
                raise ValueError(f.name)
            with source.open() as a, f.open() as b:
                for r, s in zip(csv.reader(a), csv.reader(b), strict=True):
                    assert r[:5] == s[:5]
                    for x, y in zip(r[5:], s[5:], strict=True):
                        assert x == y or abs(float(x) - float(y)) < 1e-12
    assert len(checks) == 7
    import numpy

    result = dict(
        outputs=checks,
        python=sys.version.split()[0],
        numpy=numpy.__version__,
        platform=sys.platform,
        controls=json.loads((out / "controls/report.json").read_bytes()),
        manifest=sha(base / "SHA256SUMS"),
    )
    (out / "receipt.json").write_text(
        json.dumps(result, indent=2, sort_keys=True) + "\n"
    )
    print("All checks passed", sys.platform)


if __name__ == "__main__":
    main(Path(sys.argv[1]).resolve())
