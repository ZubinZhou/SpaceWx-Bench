"""Replay the paper examples or regenerate the joint boundary (C++17)."""

import argparse
from collections import Counter
import csv
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

import numpy as np

from build import prepare, replay

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
CHOICE = ROOT / "experiments/choice"


def compile_scan(folder):
    exe = folder / ("scan.exe" if sys.platform == "win32" else "scan")
    if shutil.which("cl") and sys.platform == "win32":
        cmd = ["cl", "/nologo", "/EHsc", "/O2", "/std:c++17", "scan.cpp"]
    else:
        cmd = ["c++", "-std=c++17", "-O3", "scan.cpp", "-o", exe.name]
    shutil.copyfile(HERE / "calendar.hpp", folder / "calendar.hpp")
    shutil.copyfile(HERE / "scan.cpp", folder / "scan.cpp")
    subprocess.run(cmd, cwd=folder, check=True)
    return exe


def search(panel, bank, exe):
    prepare(panel, bank, exe.parent)
    result, groups, cases = {}, {}, {}
    for line in subprocess.check_output([exe], cwd=exe.parent, text=True).splitlines():
        key, *fields = line.split()
        if key == "case":
            name = fields.pop(0)
            a, b, c, d, *vec = map(int, fields)
            cases[name] = dict(files=[*range(a, b + 1), *range(c, d + 1)], vector=vec)
        elif key == "group":
            groups[fields[0]] = int(fields[1])
        else:
            result[key] = list(map(int, fields))
    result.update(replay(panel, bank, cases))
    pairs = [int(k) for k in groups if int(k).bit_count() >= 2]
    assert all(k.bit_count() == 2 for k in pairs)
    result["groups"] = groups
    result["joint24"] = dict(
        no_add=sum(groups.values()),
        two_shared=sum(groups[str(k)] for k in pairs),
        pairs=len(pairs),
        distinct=int(np.bitwise_or.reduce(pairs)).bit_count(),
    )
    return result


def paired():
    with (CHOICE / "results/event_detail.csv").open(encoding="utf8") as f:
        rows = {
            (r["panel"], r["onset"]): r["timely"]
            for r in csv.DictReader(f)
            if r["model"] == "linear" and r["rule"] == "primary"
        }
    fixed = {t for p, t in rows if p == "fixed-later"}
    assert fixed == {t for p, t in rows if p == "rolling-later"} and len(fixed) == 33
    return dict(Counter(rows["fixed-later", t] + rows["rolling-later", t] for t in fixed))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--full", action="store_true", help="enumerate both panels and compare results")
    p.add_argument("--out", type=Path, help="write results to a new JSON file")
    args = p.parse_args()
    if not __debug__:
        p.error("use Python without -O to enable checks")
    for rel, sha in json.loads((HERE / "inputs.json").read_bytes()).items():
        if hashlib.sha256((ROOT / rel).read_bytes()).hexdigest() != sha:
            raise ValueError("input bytes differ: " + rel)
    data = json.loads(
        (ROOT / "paper/Choice.html")
        .read_text(encoding="utf8")
        .split("const bank=")[1]
        .split(";", 1)[0]
    )
    expected = json.loads((HERE / "results.json").read_bytes())
    report = {"paired": paired()}
    assert report["paired"] == {"00": 19, "11": 8, "10": 6}
    with tempfile.TemporaryDirectory() as tmp:
        exe = compile_scan(Path(tmp)) if args.full else None
        for year, panel in data.items():
            bank = dict(np.load(CHOICE / ("bank/fixed-year" + year + ".npz")))
            if args.full:
                result = search(panel, bank, exe)
            else:
                result = replay(panel, bank, expected[year]["cases"])
                assert all(expected[year][key] == value for key, value in result.items())
            report[year] = result
            for label in ("matched", "original", "joint", "score"):
                row = result["cases"][label]
                print(
                    "20" + year,
                    label,
                    "files",
                    row["files"],
                    "net",
                    row["net"][:4],
                    "changed",
                    row["changed"][0],
                    "added",
                    row["added"][0],
                    "Brier x1000 change",
                    row["delta_brier_x1000"],
                )
            print(
                "Original list, timely counts by fallback",
                {
                    k: v["hits"]
                    for k, v in result["fallback"]["original"].items()
                    if k != "affected"
                },
            )
            if args.full:
                print("All 24 settings", result["joint24"])
    if args.out:
        with args.out.open("x", encoding="utf8", newline="\n") as f:
            json.dump(report, f, indent=2, sort_keys=True)
            f.write("\n")
    if args.full:
        assert report == expected, "full results differ"
    print("Verified", "full search and direct replay" if args.full else "direct replay only")


if __name__ == "__main__":
    main()
