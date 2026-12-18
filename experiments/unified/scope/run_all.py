"""Rebuild fixed T1 through T3 contrasts on Windows x64 or Linux in a clean output directory."""

from pathlib import Path
import subprocess as sp, os, sys, shutil, hashlib
from collect import collect

src = Path(__file__).resolve().parent


def rebuild(repo, work):
    if not __debug__:
        raise RuntimeError("enable Python checks")
    ex = repo / "experiments"
    work.mkdir(parents=True)
    env = dict(
        os.environ,
        EXPERIMENTS=str(ex),
        OPENBLAS_NUM_THREADS="1",
        PYTHONDONTWRITEBYTECODE="1",
        PYTHONUTF8="1",
    )
    for home, keys in [
        (ex / "unified/matrix", "engine.cpp protocol.py PLAN.md reverse.py"),
        (src, "peak.csv panels3.py study.py"),
    ]:
        for k in keys.split():
            shutil.copyfile(home / k, work / k)

    def call(*a):
        sp.run(a, check=True, cwd=work, env=env)

    if os.name == "nt":
        call("cl", "/nologo", "/O2", "/EHsc", "/LD", "engine.cpp")
    else:
        call(os.getenv("CXX","g++"), "-std=c++17","-O3","-fPIC","-shared","-include","cmath","-D__declspec(x)=", "engine" + ".cpp", "-o", "engine" + ".dll")
    call(sys.executable, ex / "certify/options/export.py", "options")
    call(sys.executable, "-u", "study.py")
    dest = work / "tables"
    collect([work / "out"], dest)

    def inv(d):
        return {
            k.name: hashlib.sha256(k.read_bytes()).hexdigest() for k in d.glob("*.csv")
        }

    assert inv(src / "out") == inv(dest)
    print("All tables match.")


if __name__ == "__main__":
    rebuild(Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve())
