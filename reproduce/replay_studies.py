"""Check complementary studies using one environment and a completed paper replay."""

import argparse
from datetime import timezone, datetime
from hashlib import sha256
import json
import os
from pathlib import Path
import platform
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import perf_counter
from public_materials import REPOSITORY, retrieve, unpack_selected
from report_replay import report as verify_replay

HERE = Path(__file__).resolve().parent
EX = HERE.parent / "experiments"
INDEX = json.loads((HERE / "study-inputs.json").read_bytes())
REV = INDEX["revision"]
SECTIONS = ("scores", "decisions", "instruments", "magnet")


def read(path):
    return json.loads(path.read_bytes())


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def materials():
    """All pinned companion files. No code from the downloaded archive runs."""
    want = dict(INDEX["files"])
    for key in ("storm-grid", "time-transfer/parent-archive", "review-intervals/support"):
        folder = "time-transfer/" + key.removeprefix("time-transfer/") + "/"
        for name, value in read(EX / key / "study-hashes.json").items():
            if folder + name in want:
                raise ValueError("Duplicate study file")
            want[folder + name] = value
    return want


def prepare(cache, offline):
    want = materials()
    out = cache / REV
    if not out.exists():
        if offline:
            raise FileNotFoundError("Missing companion directory " + str(out))
        cache.mkdir(parents=True, exist_ok=True)
        with TemporaryDirectory(dir=cache) as tmp:
            archive = Path(tmp) / "materials.zip"
            retrieve(f"https://codeload.github.com/{REPOSITORY}/zip/{REV}", archive)
            selected = {"companions/" + k: (k, v) for k, v in want.items()}
            staged = Path(tmp) / "verified"
            unpack_selected(archive, staged, REV, selected)
            if out.exists() or out.is_symlink():
                raise FileExistsError(out)
            staged.rename(out)
    if out.is_symlink() or not out.is_dir():
        raise ValueError("Unexpected companion directory")
    for name, value in want.items():
        f = out / name
        if f.is_symlink() or not f.resolve().is_relative_to(out.resolve()) or digest(f) != value:
            raise ValueError("Changed companion file " + name)
    print("Verified", len(want), "files from", REV, flush=True)
    return out


def main(a):
    started = datetime.now(timezone.utc).isoformat(timespec="seconds")
    start = perf_counter()
    sections = [k for k in SECTIONS if not a.only or k in a.only]
    out = a.out
    if out.exists() or out.is_symlink():
        raise FileExistsError("Specify a new --out directory")
    paper = None
    if a.run:
        inputs = a.inputs or a.run / "inputs"
        verify_replay(a.run, a.expected or inputs / "expected")
        paper = digest(a.run / "paper-verification.json")
    elif sections != ["magnet"] or a.inputs or a.expected:
        raise ValueError("A completed --run is required except for --only magnet")
    offline = ["--offline"] if a.offline else []
    data = prepare(a.cache, a.offline) if sections != ["decisions"] else None
    out.mkdir(parents=True)
    env = dict(
        os.environ,
        LOKY_MAX_CPU_COUNT="1",
        OMP_NUM_THREADS="1",
        MKL_NUM_THREADS="1",
        OPENBLAS_NUM_THREADS="1",
        PYTHONUTF8="1",
        PYTHONNOUSERSITE="1",
    )
    stages = []
    results = {}

    def step(script, *args):
        print("Running", script, flush=True)
        before = perf_counter()
        subprocess.run([sys.executable, "-B", str(EX / script), *map(str, args)], env=env, check=True)
        stages.append(dict(script=script, seconds=round(perf_counter() - before, 3)))

    def keep(*files):
        for name in files:
            results[name] = digest(out / name)

    if "scores" in sections:
        for script, folder, name in (
            ("ap/availability", "coverage-followup/ap", "ap-coverage"),
            ("ap/products", "verification-followup/ap", "ap-products"),
            ("surya/age_scores", "surya-image-age", "image-age"),
        ):
            step(script + ".py", "--study", data / folder, "--out", out / (name + ".json"))
            keep(name + ".json")
        step(
            "storm-grid/replay.py",
            "--study",
            data / "time-transfer/storm-grid",
            "--run",
            a.run,
            "--out",
            out / "storms",
        )
        keep("storms/verification.json", "storms/scores/summary.csv")
    if "decisions" in sections:
        step(
            "review-intervals/run.py",
            "--run",
            a.run,
            "--cache",
            inputs,
            "--out",
            out / "decisions",
            "--reference",
            EX / "review-intervals/reference.json",
        )
        keep(*["decisions/" + k + ".csv" for k in ("summary", "by-phase", "natural")])
        for mode in ("choose", "score"):
            step(
                "review-intervals/controls/run.py",
                mode,
                "--run",
                a.run,
                "--cache",
                inputs,
                "--decisions",
                out / "decisions",
                "--out",
                out / "controls",
            )
        keep("controls/summary.csv", "controls/by-phase.csv")
    if "instruments" in sections:
        step(
            "time-transfer/parent-archive/replay.py",
            "--study",
            data / "time-transfer/parent-archive",
            "--run",
            a.run,
            "--out",
            out / "spc",
            "--cache",
            a.cache / "spc",
            *offline,
        )
        keep("spc/report.json", "spc/check.json")
        study = data / "time-transfer/review-intervals/support"
        common = ["--study", study, "--cache", a.cache / "pas"]
        step(
            "review-intervals/support/replay.py",
            *common,
            "--out",
            out / "halt.json",
            "--run",
            a.run,
            "--inputs",
            inputs,
            *offline,
        )
        step(
            "review-intervals/support/timestamps.py",
            *common,
            "--out",
            out / "timestamps.json",
            "--offline",
        )
        for key in ("halt.json", "timestamps.json"):
            if digest(out / key) != digest(study / key):
                raise ValueError("Changed PAS audit " + key)
            keep(key)
    if "magnet" in sections:
        panel = out / "magnet"
        src = a.cache / "magnet"
        step("magnet/retrieve.py", "--cache", src, *offline)
        step(
            "magnet/prepare_panel.py",
            src / "public.zip",
            src / "private.zip",
            EX / "magnet/training-label-provenance.json",
            panel,
        )
        for phase in ("predict", "score"):
            step("magnet/evaluate.py", phase, panel)
        step(
            "magnet/check_kdd_coverage.py",
            panel / "paired.csv",
            "--key",
            "issue_utc",
            "--truth",
            "dst",
            "--reference",
            "reference",
            "--method",
            "strict",
            "--out",
            panel / "crosscheck.json",
        )
        step("magnet/check_replay.py", "--panel", panel, "--study", data / "magnet")
        keep("magnet/scores.json", "magnet/crosscheck.json", "magnet/verification.json")

    report = dict(
        status="passed",
        started_utc=started,
        seconds=round(perf_counter() - start, 2),
        os=platform.system(),
        architecture=platform.machine(),
        python=platform.python_version(),
        offline=a.offline,
        revision=REV if data else None,
        paper_sha256=paper,
        sections=sections,
        stages=stages,
        results=results,
    )
    with (out / "studies.json").open("x", encoding="utf-8", newline="\n") as f:
        json.dump(report, f, indent=2, allow_nan=False)
        f.write("\n")
    print("Verified", ", ".join(sections), "in", report["seconds"], "seconds.")
    if "instruments" in sections:
        print("The PAS value study stopped as registered. Timestamps alone do not restore labels.")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--run", type=Path, help="Completed 75-table replay. Optional for --only magnet.")
    p.add_argument(
        "--expected", type=Path, help="Override the 75 reference tables in INPUTS/expected"
    )
    p.add_argument("--inputs", type=Path, help="Override the existing RUN/inputs cache")
    p.add_argument("--cache", type=Path, required=True, help="Companion files and source archives")
    p.add_argument("--out", type=Path, required=True, help="New results directory")
    p.add_argument("--offline", action="store_true", help="No downloads. Requires a populated cache.")
    p.add_argument(
        "--only", action="append", choices=SECTIONS, help="Run selected sections. Repeatable."
    )
    main(p.parse_args())
