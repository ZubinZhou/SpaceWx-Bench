"""Replay the storm study from the D2-only or full CPU release."""

import argparse
import hashlib
import json
from pathlib import Path
import stat
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
REVISION = "436b4568f1069d45f8ac0d380c41b9cb27077f56"
CONTROL = json.loads((HERE / "study-hashes.json").read_bytes())


def verify(directory):
    for k, v in CONTROL.items():
        path = directory / k
        if (
            path.is_symlink()
            or not path.is_file()
            or hashlib.sha256(path.read_bytes()).hexdigest() != v
        ):
            raise ValueError("Missing or incorrect storm file " + k)


def unpack(archive, dest):
    if archive.stat().st_size > 64_000_000:
        raise ValueError("Oversized input archive")
    base = "SpaceWx-Bench-" + REVISION + "/companions/time-transfer/storm-grid/"
    dest.mkdir(parents=True, exist_ok=False)
    targets = {base + k: k for k in CONTROL}
    with ZipFile(archive) as z:
        for f in z.infolist():
            if f.filename not in targets:
                continue
            k = targets[f.filename]
            if (
                Path(k).name != k
                or k in (".", "..")
                or f.file_size > 1_000_000
                or stat.S_ISLNK(f.external_attr >> 16)
            ):
                raise ValueError("Invalid input " + k)
            with (dest / k).open("xb") as out:
                out.write(z.read(f))
    verify(dest)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--run", type=Path, required=True, help="Existing D2 or paper replay")
    p.add_argument("--out", type=Path, required=True, help="New output directory")
    source = p.add_mutually_exclusive_group()
    source.add_argument("--archive", type=Path, help="Offline materials ZIP at the pinned revision")
    source.add_argument("--study", type=Path, help="Offline study from full-materials")
    p.add_argument("--refit", action="store_true", help="Also refit the scalar model on CPU")
    p.add_argument(
        "--features", type=Path, nargs="+", help="Also refit both heads with local image features"
    )
    a = p.parse_args()
    if not any((a.run / k / "dst-grid/inputs/hourly.csv").is_file() for k in ("calendar", "")):
        p.error("Supply a D2 or paper replay directory containing the hourly Dst register")
    if a.out.exists():
        p.error("--out must be new")
    a.out.mkdir(parents=True)
    study = a.study
    if study:
        verify(study)
    else:
        study = a.out / "study"
        if a.archive:
            unpack(a.archive, study)
        else:
            sys.path.insert(0, str(HERE.parents[1] / "reproduce"))
            from public_materials import retrieve

            with TemporaryDirectory(dir=a.out) as tmp:
                archive = Path(tmp) / "materials.zip"
                retrieve(
                    "https://codeload.github.com/ZubinZhou/SpaceWx-Bench/zip/" + REVISION, archive
                )
                unpack(archive, study)

    def run(script, *opts):
        subprocess.run(
            [
                sys.executable,
                "-B",
                str(HERE / script),
                "--study",
                str(study),
                "--run",
                str(a.run),
                *map(str, opts),
            ],
            check=True,
        )

    run("score.py", "--out", a.out / "scores")
    run("check.py", "--scores", a.out / "scores", "--out", a.out / "verification.json")
    if a.refit or a.features:
        extra = ["--features", *a.features] if a.features else []
        run("refit.py", "--out", a.out / "refit.json", *extra)
    print("Verified", len(CONTROL), "study files. Results in", a.out / "scores/summary.csv")


if __name__ == "__main__":
    main()
