"""Reproduce the update study offline from the four pinned public kits."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import shutil
import subprocess
import sys
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
PACK = {
    "Deadlines": ("updates", "6663f8b525e8ae3b071e3dcd34bb4d69a6957e7fb540f69953d6e18683fc4325"),
    "Refresh": ("refresh", "ce58431057b99568e23f3cfc3680083178e959df9b1c5dbf38477e534a98fce6"),
    "Radio": ("radio", "a9588e0c156ba86cd373052d833b8a79e46b35b2dec18ee2093f97fc4dbf44b8"),
    "Inspection": ("inspection", "09f8a645ae7fe7e429d48823a15f6ed9ed8908022914a21cf14686e2f5114403"),
}
PIN = "c72098165d4b818b8b0a74eb1af82611ef26a02b5bf6873df3c72640a1638e3e"


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def doc(path):
    return json.loads(path.read_bytes())


def need(ok, msg):
    if not ok:
        raise ValueError(msg)


def archives(src):
    files = {}
    for key, (part, digest) in PACK.items():
        name = f"SpaceWx-Bench-{key}.zip"
        f = src/part/name
        need(not f.is_symlink() and sha(f) == digest, name)
        files[key] = f
    return files


def command(directory, path, *args, std=False):
    print("Starting", path, flush=True)
    args = [sys.executable, "-IBS" if std else "-B", path, *args]
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1", PYTHONNOUSERSITE="1",
               OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1", NUMEXPR_NUM_THREADS="1",
               MKL_NUM_THREADS="1", PYTHONUTF8="1")
    subprocess.run(args, cwd=directory, env=env, check=True)


def unpack(file, out):
    home = out/file.stem
    with ZipFile(file) as z:
        names = z.namelist()
        need(len(names) == len({k.casefold() for k in names}) and z.testzip() is None, "ZIP")
        for k in names:
            need((out/k).resolve().is_relative_to(home) and ":" not in k
                 and "\\" not in k and ".." not in k, k)
        z.extractall(out)
    return home


def check(src, out):
    import numpy
    import threadpoolctl
    files = archives(src)
    out.mkdir(parents=True, exist_ok=False)
    b = out/"results"
    b.mkdir()
    steps = ROOT/"reproduce"
    a = ROOT/"experiments"/"arrival"
    if (ROOT/"SHA256SUMS").is_file():
        for line in (ROOT/"SHA256SUMS").read_text(encoding="utf8").splitlines():
            h, name = line.split("  ", 1)
            f = (ROOT/name).resolve()
            need(f.is_relative_to(ROOT) and sha(f)==h, name)
    paths = {k:unpack(f, out) for k,f in files.items() if k != "Refresh"}
    d = paths["Deadlines"]
    command(d, "reproduce/verify_deadlines.py", std=True)
    command(d, "reproduce/check_deadlines.py", "--out", out/"submission",
            "--tables", d/"reference/outputs", std=True)
    need(doc(out/"submission/report.json")["status"] == "passed", "Deadlines")
    command(paths["Inspection"], "experiments/inspection/replay.py", "--out", b/"inspection",
            std=True)
    (b/"radio").mkdir()
    command(paths["Radio"], "experiments/radio/replay.py", "--out", b/"radio/results")
    inputs = out/"archive"
    inputs.mkdir()
    for part in ("kp", "flare", "vintages"):
        shutil.copytree(paths["Inspection"]/"experiments"/part, inputs/part)
    shutil.copytree(paths["Radio"]/"experiments/radio/data", inputs/"radio/data")
    menus = out/"menus"
    f = b/"arrival"
    results = f/"results"
    command(ROOT, a/"flow.py", menus, "--root", inputs, std=True)
    command(ROOT, a/"bounds.py", menus, results, "--root", inputs)
    command(ROOT, a/"audit.py", menus, results, f/"audit.json", "--root", inputs)
    command(ROOT, a/"family.py", menus, results/"summary.csv", f/"family.csv", "--root", inputs)
    predictions = out/"controls.json"
    command(ROOT, a/"controls.py", "predict", menus/"menu.jsonl", predictions)
    command(ROOT, a/"controls.py", "score", predictions, PIN, results/"summary.csv",
            f/"alternatives", "--root", inputs)
    command(ROOT, a/"check_controls.py", predictions, f/"alternatives", f/"verified.json",
            "--root", inputs)
    command(ROOT, steps/"check_refresh.py", files["Refresh"], out/"cold", PACK["Refresh"][1])
    checkdir = out/"cold"/files["Refresh"].stem
    command(checkdir, "experiments/refresh/play.py", out/"voting",
            "--player", steps/"vote_refresh.py", std=True)
    shutil.copytree(out/"cold/full/tables", b/"refresh/results")
    command(ROOT, steps/"value_tables.py", b, out/"paper", "--tables-only", std=True)
    reference = doc(steps/"value_expected.json")
    for name, h in reference["results"].items():
        target = (out/name).resolve()
        need(target.is_relative_to(out) and sha(target) == h, name)
    details = dict(platform=platform.system(), python=platform.python_version(),
                   numpy=numpy.__version__, threadpoolctl=threadpoolctl.__version__,
                   scripts=sha(steps/"check_value.py"), expected=sha(steps/"value_expected.json"),
                   archives={k:sha(f) for k,f in files.items()}, verified=len(reference["results"]),
                   tables=sha(out/"paper/value-inputs.json"), refresh_rows=doc(out/"cold/cold.json")["rows"])
    with (out/"verified.json").open("x", encoding="ascii", newline="\n") as f:
        f.write(json.dumps(details, sort_keys=True, indent=2)+"\n")
    print("Offline checks complete", details)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out", type=Path)
    parser.add_argument("--companions", type=Path, default=ROOT/"companions")
    args = parser.parse_args()
    check(args.companions.resolve(), args.out.resolve())
