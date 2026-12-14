"""Offline D4 and D5 replay with optional follow-up to the core replay.

All downloads are separate. --reference checks the public numbers. --reuse skips
all fits here, restoring local backups from the source history for D1 to D3.
"""

import argparse
import csv
import gzip
import hashlib
import json
import math
import os
from pathlib import Path
import shutil
import subprocess
import sys
from time import monotonic

ROOT = Path(__file__).resolve().parents[1]
EXP = ROOT / "experiments"
KP = EXP / "kp"
REV = EXP / "revision"
ROLL = EXP / "epochs"
GROUPS = {
    "kp": "availability constant coverage revisions sensitivity thresholds updates",
    "kp-2026": "availability constant coverage revisions sensitivity thresholds updates",
    "calibration": "comparisons scores",
    "transfer": "blend comparisons scores",
    "from-jan3": "comparisons scores",
    "concealment": "concealment windows",
    "influence": "runs periods deletions influence",
    "wire": "updates coverage thresholds bounds sources",
    "products": "agreement joint estimates envelopes scenarios stress",
    "learning": "coverage scores reliability alerts comparisons changes",
    "wait": "cycles complete effects",
    "registered": "bounds coverage horizons services",
    "rolling": "annual calibration contrasts coverage horizons",
    "blend": "annual curves donors mixtures",
    "deadlines": "alerts annual coverage metrics",
    "neural": "annual contrasts horizons seeds",
    "exceedance": "annual calibration costs coverage gaps scores",
    "flare": "alerts bounds calibration changes coverage joint overlap scores verification",
}


def need(value, why):
    if not value:
        raise ValueError(why)


def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def write(p, d):
    p.write_bytes((json.dumps(d, indent=2, allow_nan=False) + "\n").encode())


def compare(file, ref):
    def read(p):
        with p.open(encoding="utf-8-sig", newline="") as f:
            return list(csv.reader(f, strict=True))

    given, expect = read(file), read(ref)
    need(len(given) == len(expect) and given[0] == expect[0], "Schema " + file.name)
    numeric = 0
    maximum = 0.0
    for i, (a, b) in enumerate(zip(given[1:], expect[1:]), 2):
        need(len(a) == len(b) == len(expect[0]), "Row length")
        for key, x, y in zip(expect[0], a, b):
            if x == y:
                continue
            failure = f"{file.name} row {i} field {key} expected {y}, found {x}"
            try:
                r, s = float(x), float(y)
            except ValueError:
                raise ValueError(failure) from None
            need(
                math.isfinite(r)
                and math.isfinite(s)
                and math.isclose(r, s, rel_tol=1.0e-8, abs_tol=1.0e-8),
                failure,
            )
            maximum = max(maximum, abs(r - s))
            numeric += 1
    return dict(
        rows=len(expect) - 1,
        different_numeric_strings=numeric,
        max_abs=maximum,
        byte_identical=digest(file) == digest(ref),
    )


def restore(source, dest, names):
    dest.mkdir(parents=True, exist_ok=False)
    for n in names:
        shutil.copyfile(source / n, dest / n)


def run(a):
    start = monotonic()
    root = a.out.resolve()
    root.mkdir(parents=True, exist_ok=False)
    outputs = root / "outputs"
    outputs.mkdir()
    checks = root / "checks"
    checks.mkdir()
    d = KP / "data"
    t = KP / "data-2026"
    groups = ["kp", "kp-2026", "calibration", "transfer", "from-jan3", "concealment", "influence"]
    if a.reuse:
        need(a.reference, "--reuse requires --reference")
        store = a.reference / "forecasts"
    env = os.environ.copy()
    env.update(
        OPENBLAS_NUM_THREADS="1",
        OMP_NUM_THREADS="1",
        MKL_NUM_THREADS="1",
        NUMEXPR_NUM_THREADS="1",
        PYTHONUTF8="1",
        PYTHONDONTWRITEBYTECODE="1",
    )

    def call(script, *args, save=None):
        print(">>", script.relative_to(ROOT), flush=True)
        cmd = [sys.executable, "-B", str(script)] + list(map(str, args))
        reply = subprocess.run(cmd, env=env, stdout=subprocess.PIPE if save else None, check=True)
        if save:
            info = json.loads(reply.stdout)
            need(info["status"] == "passed", "Check failed")
            write(checks / (save + ".json"), info)

    call(ROOT / "reproduce/check_update_inputs.py", checks / "adversarial")
    call(KP / "check_availability.py", save="small-panels")
    call(KP / "quickstart.py")
    call(KP / "conceal.py", d, t, outputs / "concealment")
    call(KP / "influence.py", d, t, outputs / "influence")
    call(KP / "evaluate.py", d, outputs / "kp")
    cal = root / "forecasts/calibration"
    transfer = root / "forecasts/transfer"
    if a.reuse:
        restore(
            store / "calibration",
            cal,
            ["coefficients.csv", "parameters.json", "forecasts.csv", "seal.json"],
        )
        restore(store / "transfer", transfer, ["forecasts.csv", "seal.json"])
    else:
        call(KP / "calibrate.py", "predict", d, cal)
        call(KP / "transfer.py", "predict", d, t, cal, transfer)
    call(KP / "calibrate.py", "score", d, cal)
    call(KP / "transfer.py", "score", d, t, cal, transfer)
    call(KP / "check_calibration.py", d, t, cal, transfer, save="calibration")
    for name, stream in [
        ("calibration", cal),
        ("transfer", transfer),
        ("from-jan3", transfer / "separate"),
    ]:
        restore(stream, outputs / name, [n + ".csv" for n in GROUPS[name].split()])
    restore(
        transfer / "raw",
        outputs / "kp-2026",
        [n + ".csv" for n in GROUPS["kp-2026"].split() if n != "availability"],
    )
    for i, (label, data) in enumerate([("kp", d), ("kp-2026", t)]):
        extra = ["--later"] if i else []
        file = outputs / label
        call(KP / "availability.py", data, file, file / "availability.csv", *extra)
        call(KP / "audit.py", data, file, *extra, save=label)
    call(KP / "wire_score.py", d, t, outputs, outputs / "wire")
    call(KP / "check_wire.py", d, t, outputs / "wire", save="wire")
    call(KP / "wait.py", d, t, outputs / "wait")
    call(KP / "check_wait.py", d, t, outputs / "wait", save="wait")
    call(EXP / "flare/verify.py", outputs / "flare")
    call(EXP / "flare/audit.py", outputs / "flare", save="flare")
    call(KP / "products.py", outputs, outputs / "products")
    call(KP / "stress.py", outputs / "products")
    call(KP / "check_products.py", outputs / "products", save="products")
    learning = EXP / "learning"
    rows = root / "examples"
    models = root / "forecasts/learning"
    call(learning / "snapshots.py", rows)
    if a.reuse:
        restore(store / "learning", models, ["models.json", "probabilities.csv", "seal.json"])
    else:
        call(learning / "predict.py", rows, models)
    call(learning / "score.py", rows, models, outputs / "learning")
    call(learning / "check.py", rows, models, cal, transfer, outputs / "learning", save="learning")
    groups += ["wire", "wait", "flare", "products", "learning"]

    if a.legacy:
        old = a.legacy.resolve()
        cache = (a.cache or old / "inputs").resolve()
        refs = (a.expected or cache / "expected").resolve()
        calendar = old / "calendar"
        source = calendar / "dst-grid/source/omni"
        run_dir = root / "registered-private"
        if a.registered_run:
            # This optional path is for repeat verification of one's own private run.
            run_dir = a.registered_run.resolve()
        else:
            common = ["--cache", cache, "--calendar", calendar, "--out", run_dir]
            if a.kit:
                common.extend(["--kit", a.kit])
            if a.reuse:
                call(REV / "projection.py", "restore", "--source", store / "registered", *common)
            else:
                call(REV / "generate.py", "forecast", *common)
            call(REV / "generate.py", "attach", *common)
            if a.reuse:
                meta = json.loads((store / "registered/projection.json").read_bytes())
                need(
                    digest(run_dir / "evaluation.csv") == meta["original_evaluation_sha256"],
                    "Registered observation digest",
                )
        scratch = root / "registered-scores"
        call(REV / "score.py", "--calendar", calendar, "--run", run_dir, "--out", scratch)
        call(
            REV / "audit.py",
            "--cache",
            cache,
            "--calendar",
            calendar,
            "--run",
            run_dir,
            "--tables",
            scratch,
            *([] if not a.kit else ["--kit", a.kit]),
            save="registered",
        )
        restore(scratch, outputs / "registered", [n + ".csv" for n in GROUPS["registered"].split()])
        future = root / "forecasts/rolling"
        common = [
            "--cache",
            cache / "decision",
            "--history",
            cache / "early",
            "--recent",
            source,
            "--out",
            future,
        ]
        if a.reuse:
            restore(store / "rolling", future, ["forecast.json"])
            files = json.loads((future / "forecast.json").read_bytes())["files"]
            for n in ["early.csv", "historical.csv", "recent.csv"]:
                with gzip.open(store / "rolling" / (n + ".gz"), "rb") as src:
                    data = src.read(80 * 1024 * 1024 + 1)
                    need(
                        len(data) <= 80 * 1024 * 1024
                        and hashlib.sha256(data).hexdigest() == files[Path(n).stem],
                        "Forecast hash",
                    )
                    (future / n).write_bytes(data)
        else:
            call(ROLL / "fit.py", *common)
        call(ROLL / "evaluate.py", *common, "--references", refs, "--tables", outputs / "rolling")
        call(ROLL / "blend.py", *common, "--tables", outputs / "blend")
        call(
            ROLL / "check_blend.py",
            *common,
            "--rolling",
            outputs / "rolling",
            "--tables",
            outputs / "blend",
            save="blend",
        )
        call(ROLL / "deadlines.py", *common, "--data", d, "--tables", outputs / "deadlines")
        call(ROLL / "audit.py", *common, "--tables", outputs / "rolling", save="rolling")
        call(
            ROLL / "check_deadlines.py",
            "--recent",
            source,
            "--out",
            future,
            "--data",
            d,
            "--tables",
            outputs / "deadlines",
            save="deadlines",
        )
        probability = root / "forecasts/exceedance"
        provenance = ["--recent", source, "--data", d, "--rolling", future]
        if a.reuse:
            restore(store / "exceedance", probability, ["annual.csv", "forecast.csv", "seal.json"])
        else:
            call(ROLL / "exceedance.py", *provenance, "--out", probability)
        call(
            ROLL / "score_exceedance.py",
            "--data",
            d,
            "--run",
            probability,
            "--out",
            outputs / "exceedance",
        )
        call(
            ROLL / "audit_exceedance.py",
            *provenance,
            "--run",
            probability,
            "--tables",
            outputs / "exceedance",
            save="exceedance",
        )
        groups += ["registered", "rolling", "blend", "deadlines", "exceedance"]
        if a.network:
            options = common + ["--network", a.network.resolve(), "--tables", outputs / "neural"]
            call(ROLL / "score_neural.py", *options)
            call(ROLL / "audit_neural.py", *options, save="neural")
            groups.append("neural")
    else:
        need(
            not (a.registered_run or a.cache or a.expected or a.kit or a.network),
            "Specify --legacy for core studies",
        )
    files = {}
    for group in groups:
        for name in GROUPS[group].split():
            file = f"{group}/{name}.csv"
            entry = dict(sha256=digest(outputs / file))
            if a.reference:
                entry.update(compare(outputs / file, a.reference / "outputs" / file))
            files[file] = entry
    report = dict(
        status="passed",
        comparison=bool(a.reference),
        reused_public_forecasts=a.reuse,
        reused_private_registered_run=bool(a.registered_run),
        legacy=bool(a.legacy),
        neural=bool(a.network),
        tables=len(files),
        seconds=round(monotonic() - start, 2),
        files=files,
    )
    write(root / "report.json", report)
    print(
        "Verified",
        len(files),
        "tables.",
        "Reference comparison passed." if a.reference else "No reference requested.",
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out", type=Path, required=True, help="A new work directory")
    p.add_argument("--reference", type=Path, help="full-materials/companions/updates directory")
    p.add_argument(
        "--reuse",
        action="store_true",
        help="Use released predictions and reconstruct observation-derived backups",
    )
    p.add_argument(
        "--legacy", type=Path, help="Also run core studies, given a completed replay_paper.py run"
    )
    p.add_argument(
        "--network", type=Path, help="Score and check the packed neural forecasts with --legacy"
    )
    p.add_argument("--cache", type=Path, help="Override LEGACY/inputs")
    p.add_argument("--expected", type=Path, help="Override CACHE/expected")
    p.add_argument("--kit", type=Path, help="Equivalent v1.1.0 ZIP for the independent reader")
    p.add_argument(
        "--registered-run", type=Path, help="Private generate.py run to audit rather than refit"
    )
    run(p.parse_args())
