"""Generate and grade a held-out Solar Orbiter forecast with AlphaSolar-Bench v1.1.0."""

import argparse
import csv
import hashlib
import importlib.metadata
import json
import os
import platform
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path


KIT_SHA256 = "4d4a0ff1c7d8a08c4a4bbb20f7fdbdffdd2ae160ea62df0e364162d94470b9ba"
FIELDS = ("issue_utc", "target_utc", "prediction")


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def runner(log, script, *arguments):
    env = dict(os.environ, PYTHONNOUSERSITE="1", PYTHONUTF8="1",
               OPENBLAS_NUM_THREADS="1", OMP_NUM_THREADS="1", MKL_NUM_THREADS="1")
    env.pop("PYTHONPATH", None)
    with log.open("x", encoding="utf-8") as output:
        process = subprocess.run([sys.executable, "-B", str(script), *map(str, arguments)],
                                 stdout=output, stderr=subprocess.STDOUT, env=env)
    if process.returncode:
        raise RuntimeError(f"{script.name} exited with code {process.returncode}. See {log}")


def package_inputs(kit):
    manifest = kit / "c5" / "core" / "results" / "receipts.json"
    return [record["file"] for record in json.loads(manifest.read_bytes())["files"].values()]


def copy_inputs(kit, source, cache):
    cache.mkdir()
    for filename in package_inputs(kit):
        shutil.copyfile(source / filename, cache / filename)


def generate(kit, cache, full, complete):
    import pandas as pd

    # The pinned toolkit parses the public inputs and applies the registered quality cuts.
    sys.path.insert(0, str(kit / "c5" / "core"))
    try:
        from build import prepare

        observations, _ = prepare(cache, "solo")
    finally:
        sys.path.pop(0)

    with (kit / "origins" / "c5-solo.csv").open(encoding="utf-8", newline="") as stream:
        origins = list(csv.DictReader(stream))

    forecasts = []
    complete_forecasts = []
    for row in origins:
        issue = pd.Timestamp(row["issue_utc"])
        if pd.Timestamp(row["target_utc"]) != issue + pd.Timedelta(hours=24):
            raise ValueError(f"Unexpected target clock for {issue}")
        last_hour = issue - pd.Timedelta(hours=2)
        clock = pd.date_range(end=last_hour, periods=24, freq="h")
        history = observations.vr.reindex(clock)
        radius = observations.r.get(last_hour, float("nan"))
        if not (0.32 <= radius < 0.80 and pd.notna(history.iloc[-1])
                and history.count() >= 18 and history.iloc[-6:].count() >= 4):
            raise ValueError(f"An input window differs from the frozen roster for {issue}")
        forecast = (row["issue_utc"], row["target_utc"], f"{history.median():.10f}")
        forecasts.append(forecast)
        if history.notna().all():
            complete_forecasts.append(forecast)

    for path, rows in ((full, forecasts), (complete, complete_forecasts)):
        with path.open("x", encoding="utf-8", newline="") as stream:
            writer = csv.writer(stream, lineterminator="\n")
            writer.writerow(FIELDS)
            writer.writerows(rows)


def onboard(archive, run, cache):
    if digest(archive) != KIT_SHA256:
        raise ValueError("Use the registered AlphaSolar-Bench-v1.1.0.zip archive")
    run.mkdir(parents=True)
    kit = run / "kit"
    with zipfile.ZipFile(archive) as bundle:
        bundle.extractall(kit)

    inputs = run / "downloaded-inputs"
    if cache is not None:
        copy_inputs(kit, cache, inputs)
    core = kit / "c5" / "core"
    runner(run / "fetch.log", core / "retrieve.py", "--data", inputs)

    full = run / "median.csv"
    complete = run / "median-complete-history.csv"
    generate(kit, inputs, full, complete)

    # Rebuild the score inputs only after both forecast files exist.
    runner(run / "references.log", kit / "replay_c5.py", inputs, run / "c5")
    full_score = run / "score.json"
    complete_score = run / "score-complete-history.json"
    for forecasts, score, extra in ((full, full_score, ()),
                                    (complete, complete_score, ("--partial",))):
        runner(score.with_suffix(".log"), kit / "benchmark.py", "score", "--task", "c5-solo",
               "--run", run, "--csv", forecasts, "--out", score, *extra)
        result = json.loads(score.read_bytes())
        print(f"{forecasts.name}: {result['submitted']}/{result['eligible']} issued, "
              f"{result['scorable']} eligible have truth, {result['matched']} matched. "
              f"RMSE {result['rmse']:.3f} vs matched reference "
              f"{result['matched_reference']:.3f} {result['units']}.")

    receipt = {
        "status": "passed",
        "example_sha256": digest(Path(__file__)),
        "kit_sha256": KIT_SHA256,
        "input_mode": "verified offline copies" if cache is not None else "provider downloads",
        "input_verification": "downloaded-inputs/fetch.json",
        "reference_verification": "c5/verification.json",
        "python": platform.python_version(),
        "platform": platform.platform(),
        "versions": {name: importlib.metadata.version(name) for name in ("numpy", "pandas", "scipy")},
        "files": {path.name: digest(path) for path in (full, complete, full_score, complete_score)},
    }
    (run / "receipt.json").write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--kit", type=Path, required=True, help="Published v1.1.0 ZIP")
    parser.add_argument("--run", type=Path, required=True, help="New directory for outputs")
    parser.add_argument("--cache", type=Path, help="Optional exact copies of the 16 provider files")
    args = parser.parse_args()
    onboard(args.kit.resolve(), args.run.resolve(), args.cache.resolve() if args.cache else None)


if __name__ == "__main__":
    main()
