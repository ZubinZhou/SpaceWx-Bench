"""Check a pinned SpaceWx-Bench-Refresh ZIP in an empty work directory."""

import argparse
import hashlib
import json
import os
import platform
import re
import subprocess
import sys
import zipfile
from pathlib import Path


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def require(value, message):
    if not value:
        raise ValueError(message)


def main(file, out, digest):
    import numpy
    import threadpoolctl

    require(sha(file) == digest, "Archive identity")
    top = out.resolve()
    top.mkdir(parents=True, exist_ok=False)
    home = top / "SpaceWx-Bench-Refresh"
    with zipfile.ZipFile(file) as z:
        names = z.namelist()
        require(len(names) == len(set(n.casefold() for n in names)) and z.testzip() is None, "ZIP")
        for name in names:
            require(
                (top / name).resolve().is_relative_to(home)
                and ".." not in name
                and ":" not in name
                and "\\" not in name,
                "Member",
            )
        z.extractall(top)
    actual = {p.relative_to(home).as_posix(): sha(p) for p in home.rglob("*") if p.is_file()}
    hashes = {
        n: h for h, n in (q.split("  ", 1) for q in (home / "SHA256SUMS").read_text().splitlines())
    }
    require(actual == dict(hashes, SHA256SUMS=sha(home / "SHA256SUMS")), "Manifest")
    links = 0
    for k in hashes:
        if not k.endswith(".md"):
            continue
        for url in re.findall(r"\]\(([^)\n]+)\)", (home / k).read_text(encoding="utf8")):
            if url.startswith(("https://", "http://")):
                continue
            dest = ((home / k).parent / url.split("#")[0]).resolve()
            require(dest.is_relative_to(home) and dest.is_file(), (k, url))
            links += 1

    def cmd(name, *args, std=False):
        print("Starting", name, flush=True)
        flags = "-IBS" if std else "-B"
        env = dict(
            os.environ,
            PYTHONDONTWRITEBYTECODE="1",
            PYTHONNOUSERSITE="1",
            OMP_NUM_THREADS="1",
            OPENBLAS_NUM_THREADS="1",
            MKL_NUM_THREADS="1",
            NUMEXPR_NUM_THREADS="1",
        )
        subprocess.run([sys.executable, flags, name, *args], cwd=home, env=env, check=True)

    cmd("reproduce/package_refresh.py", "--out", "../rebuilt.zip", std=True)
    require(sha(top / "rebuilt.zip") == digest, "Different package")
    p = "experiments/refresh/"
    cmd(p + "describe.py")
    cmd(p + "check_entrant.py", "../key.json")
    cmd(p + "replay.py", "../demo", "--demo", std=True)
    cmd(p + "replay.py", "../full", "--strict")
    full = top / "full/report.json"
    res = json.loads(full.read_bytes())
    require(
        not res["different_bytes"] and res["checked_rows"] == 312166 and res["csv_rows"] == 313012,
        "Full verification",
    )
    require(
        sha(top / "demo/starter/decisions.csv") == sha(top / "full/tables/policies/reference.csv"),
        "Starter",
    )
    details = dict(
        platform=platform.system(),
        python=platform.python_version(),
        numpy=numpy.__version__,
        threadpoolctl=threadpoolctl.__version__,
        files=len(names),
        links=links,
        kit=digest,
        rebuilt=sha(top / "rebuilt.zip"),
        report=sha(full),
        decisions=sha(top / "demo/starter/decisions.csv"),
        entry=sha(top / "key.json"),
        demo=sha(top / "demo/demo.json"),
        tables=len(res["files"]),
        rows=res["csv_rows"],
    )
    with (top / "cold.json").open("x", encoding="ascii", newline="\n") as f:
        json.dump(details, f, indent=2, sort_keys=True)
        f.write("\n")
    print(details)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("file", type=Path)
    parser.add_argument("out", type=Path)
    parser.add_argument("sha256")
    args = parser.parse_args()
    main(args.file, args.out, args.sha256)
