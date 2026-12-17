"""Refit the consecutive-year D2 study from pinned OMNI2 files, without downloading scores.

With --rolling, reuse a freshly fitted, uncompressed epochs/fit.py run for the original
26 years. The other 25 full years and 611 policy fits always run here.
Use --through-2025 for the complete years without the optional 2026 raw extension. Only the held-out
forecasts, raw observation histories, and dated training records enter the computation.
"""

import argparse
import gzip
from hashlib import sha256
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from time import monotonic

HERE = Path(__file__).resolve().parent
EXPERIMENTS = HERE.parent / "experiments"
CONT = EXPERIMENTS / "continuity"
sys.path.insert(0, str(HERE))
from get_updates import inventory, INDEX


def digest(file):
    return sha256(file.read_bytes()).hexdigest()


def need(condition, message):
    if not condition:
        raise ValueError(message)


def run(a):
    start = monotonic()
    root = a.out.resolve()
    root.mkdir(parents=True, exist_ok=False)
    hashes = inventory()
    if a.through_2025:
        full_years = json.loads((CONT / "complete-years.json").read_bytes())
        for key, h in full_years.items():
            hashes[key] = {"sha256": h}
    end = 2025 if a.through_2025 else 2026
    audit = {}
    logs = root / "logs"
    logs.mkdir()

    def check(key, file):
        h = digest(file)
        need(h == hashes[key]["sha256"], "Unexpected digest for " + key)
        audit[key] = h

    env = dict(
        os.environ,
        OPENBLAS_NUM_THREADS="1",
        OMP_NUM_THREADS="1",
        MKL_NUM_THREADS="1",
        NUMEXPR_NUM_THREADS="1",
        PYTHONDONTWRITEBYTECODE="1",
        PYTHONUTF8="1",
    )
    steps = []

    def invoke(program, *args):
        t = monotonic()
        cmd = [sys.executable, "-B", str(program), *map(str, args)]
        log = logs / (program.stem + ".txt")
        print(program.relative_to(EXPERIMENTS), flush=True)
        with log.open("xb") as f:
            done = subprocess.run(cmd, env=env, stdout=f, stderr=subprocess.STDOUT)
        if done.returncode:
            print(log.read_text(encoding="utf8", errors="replace")[-1600:], file=sys.stderr)
            raise RuntimeError(str(log))
        steps.append(
            dict(
                script=program.relative_to(EXPERIMENTS).as_posix(),
                seconds=round(monotonic() - t, 2),
            )
        )

    raw = ["--cache", a.cache / "decision", "--history", a.cache / "early", "--recent", a.recent]
    if end == 2026:
        invoke(
            CONT / "check_prefix.py",
            (a.extra or a.recent) / "omni2_2026_Jan-Sep.dat",
            root / "prefix.json",
        )
    if not a.rolling:
        a.rolling = root / "initial"
        invoke(EXPERIMENTS / "epochs/fit.py", *raw, "--out", a.rolling)
    initial = a.rolling
    roll = root / "rolling"
    roll.mkdir()
    check("forecasts/rolling/forecast.json", initial / "forecast.json")
    shutil.copyfile(initial / "forecast.json", roll / "forecast.json")
    receipt = json.loads((roll / "forecast.json").read_bytes())
    need(len(receipt["folds"]) == 234, "Original 26-year panel")
    series = {}
    for k in ("early", "historical", "recent"):
        name = k + ".csv"
        data = (initial / name).read_bytes()
        series[k] = sha256(data).hexdigest()
        need(series[k] == receipt["files"][k], "Unsealed prediction file " + name)
        with (roll / (name + ".gz")).open("xb") as f:
            with gzip.GzipFile(filename="", mode="wb", fileobj=f, compresslevel=6, mtime=0) as g:
                g.write(data)
    raw.extend(["--extra", a.extra or a.recent])
    pred = root / "continuity"
    counts = {"interval1": 108, "interval2": 117}
    if end == 2026:
        counts["extension"] = 9
    invoke(
        CONT / "issue.py",
        *raw,
        "--out",
        pred,
        "--jobs",
        a.jobs,
        "--bands",
        *counts,
    )
    for k, expected in counts.items():
        file = pred / (k + ".json")
        check("forecasts/continuity/" + file.name, file)
        info = json.loads(file.read_bytes())
        need(len(info["folds"]) == expected, "Added-year fold count")
        with gzip.open(pred / (k + ".csv.gz"), "rb") as f:
            series[k] = sha256(f.read()).hexdigest()
        need(series[k] == info["sha256"], "Unsealed additional predictions")
    common = [*raw, "--rolling", roll, "--forecasts", pred]
    policy = root / "policy"
    invoke(CONT / "learn.py", *common, "--out", policy)
    for name in ("policy.json", "weights.csv"):
        check("forecasts/aggregate/" + name, policy / name)
    aggregate = root / "aggregate"
    invoke(CONT / "blocks.py", *common, "--policy", policy, "--out", aggregate, "--end", end)
    for name in ("policy.json", "weights.csv"):
        shutil.copyfile(policy / name, aggregate / name)
    for name in ("blocks.csv", "horizons.csv", "summary.json"):
        check("forecasts/aggregate/" + name, aggregate / name)
    proof = root / "proof"
    results = root / "tables"
    invoke(CONT / "report.py", aggregate, results, "--audit", root / "aggregates.json")
    invoke(CONT / "check_raw.py", *common, "--basis", aggregate, "--out", proof)
    invoke(CONT / "check_results.py", aggregate, proof, results, root / "check.json")
    checks = json.loads((root / "check.json").read_bytes())
    need(
        checks["raw"]["checks"]["folds"] == 234 + sum(counts.values())
        and checks["status"] == "passed",
        "Fold audit",
    )
    for k in ("annual_leads", "contrasts", "services"):
        check("outputs/continuity/" + k + ".csv", results / (k + ".csv"))
    report = dict(
        status="passed",
        inventory=digest(INDEX),
        original_fits=234 if root / "initial" == initial else 0,
        original_supplied=initial != root / "initial",
        added_fits=sum(counts.values()),
        annual_raw_end_exclusive="2026-01-01" if a.through_2025 else "2026-10-01",
        policies=611,
        prediction_sha256=series,
        byte_identical=audit,
        raw=checks["raw"],
        outcomes=checks["outcomes"],
        aggregates={f.name: digest(f) for f in sorted(aggregate.iterdir())},
        steps=steps,
        seconds=round(monotonic() - start, 2),
    )
    with (root / "report.json").open("x", encoding="utf8", newline="\n") as f:
        json.dump(report, f, indent=2)
        f.write("\n")
    print("Annual replay checked", report["raw"]["checks"], report["seconds"], flush=True)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--cache", type=Path, required=True, help="Parent of decision and early")
    p.add_argument("--recent", type=Path, required=True, help="Location of 2011–25 annual files")
    p.add_argument(
        "--extra", type=Path, help="2010 and optional 2026 prefix directory, defaults to --recent"
    )
    p.add_argument("--through-2025", action="store_true", help="Refit the 51 complete years only")
    p.add_argument("--rolling", type=Path, help="26-year epochs/fit.py output, otherwise fit here")
    p.add_argument("--out", type=Path, required=True, help="A new working directory")
    p.add_argument(
        "--jobs", type=int, choices=(1, 2), default=1, help="Concurrent added-year workers"
    )
    run(p.parse_args())
