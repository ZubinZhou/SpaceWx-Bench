"""From the full checkout, supply only a fresh destination."""

from pathlib import Path
import sys
import os
import subprocess as sp
import shutil

src = Path(__file__).resolve().parent


def rebuild(d):
    if not __debug__:
        raise RuntimeError("Enable Python assertions")
    ex = src.parents[1]
    d.mkdir(parents=True)
    env = dict(
        os.environ,
        EXPERIMENTS=str(ex),
        OPENBLAS_NUM_THREADS="1",
        PYTHONUTF8="1",
        PYTHONDONTWRITEBYTECODE="1",
    )
    for a, names in [
        (src, "blocks.py actions.py weighted.cpp summary.py"),
        (src.parent / "matrix", "engine.cpp protocol.py reverse.py PLAN.md"),
        (src.parent / "transfer", "kpcheck.py commoncheck.py P1.md"),
        (src.parent / "scope", "panels3.py peak.csv"),
    ]:
        for f in names.split():
            shutil.copyfile(a / f, d / f)

    def call(*args):
        sp.run(args, check=True, env=env, cwd=d)

    for k in ["engine", "weighted"]:
        if os.name == "nt":
            call("cl", "/nologo", "/O2", "/EHsc", "/LD", k + ".cpp")
        else:
            call(os.getenv("CXX","g++"), "-std=c++17","-O3","-fPIC","-shared","-include","cmath","-D__declspec(x)=", k + ".cpp", "-o", k + ".dll")
    call(sys.executable, ex / "certify/options/export.py", "options")
    for k in ["blocks", "actions", "summary"]:
        call(sys.executable, "-u", k + ".py")

    def tables(root):
        return {p.name: p.read_bytes() for p in (root / "out").glob("*.csv")}

    assert len(tables(d)) == 8 and tables(src) == tables(d)
    print("All eight tables match.")


if __name__ == "__main__":
    rebuild(Path(sys.argv[1]).resolve())
