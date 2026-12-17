"""Exercise public submission CLIs on real schedules without fitting any models.

Use a completed updates.py directory, plus the corresponding OMNI2 inputs.
The examples intentionally resubmit released forecasts, so test reproducibility
and abstention handling, not out-of-sample performance. Keep scratch files local.
"""

import argparse
import csv
import json
import math
import os
from pathlib import Path
import subprocess
import sys
from time import monotonic

ROOT = Path(__file__).resolve().parents[1]
EXP = ROOT / "experiments"
HORIZONS = ("24", "48", "72")


def csv_rows(file):
    with file.open(encoding="utf8", newline="") as f:
        return list(csv.DictReader(f, strict=True))


def read(file):
    return json.loads(
        file.read_bytes(), parse_constant=lambda v: (_ for _ in ()).throw(ValueError(v))
    )


def select(rows, **fields):
    found = [r for r in rows if all(str(r[k]) == str(v) for k, v in fields.items())]
    if len(found) != 1:
        raise ValueError(f"Expected one record for {fields}, got {len(found)}")
    return found[0]


def submit(file, template, expected, field):
    with template.open("r", encoding="utf8", newline="") as f:
        r = csv.DictReader(f, strict=True)
        columns = r.fieldnames
        keys = columns[:-1]
        actual = list(r)
    if len(actual) != len(expected) or columns[-1] != "prediction":
        raise ValueError("Template size or prediction header")
    with file.open("x", encoding="utf8", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(columns)
        for a, b in zip(actual, expected):
            if a["prediction"] or any(a[k] != b[k] for k in keys):
                raise ValueError("Template ordering or anticipatory field")
            if field and b[field] != "":
                w.writerow([*[a[k] for k in keys], b[field]])


def run(a):
    out = a.out
    out.mkdir(parents=True, exist_ok=False)
    start = monotonic()
    outputs = a.run / "outputs"
    private = a.registered or a.run / "registered-private"
    forecasts = a.run / "forecasts/rolling"
    files = checks = 0
    env = os.environ.copy()
    env.update(PYTHONUTF8="1", OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1", MKL_NUM_THREADS="1")

    def cli(script, *params, bare=False):
        nonlocal files
        reply = subprocess.run(
            [sys.executable, "-IBS" if bare else "-B", str(script), *map(str, params)],
            env=env,
            stdout=subprocess.PIPE,
            check=True,
        )
        files += 1
        return reply.stdout

    def eq(x, y, key):
        nonlocal checks
        if x is None or y in ("", None):
            ok = x is None and y in ("", None)
        else:
            ok = math.isclose(float(x), float(y), abs_tol=1.0e-9, rel_tol=1.0e-10)
        if not ok:
            raise ValueError(f"Discrepancy: {key} {x} vs {y}")
        checks += 1

    def check(x, r, keys):
        for k in keys.split():
            eq(x.get(k), r.get(k), k)

    registered = csv_rows(private / "predictions.csv")
    service = csv_rows(outputs / "registered/services.csv")
    bounds = csv_rows(outputs / "registered/bounds.csv")
    for task in ["Wind", "Dst", "psp", "solo"]:
        print("Registered", task, flush=True)
        q = [r for r in registered if r["task"] == task]
        main = EXP / "revision/submit.py"
        cmd = [main, "--run", private, "--task", task]
        template = out / f"{task}-template.csv"
        cli(*cmd, "--template", "--out", template)
        x = out / f"{task}-strict.csv"
        submit(x, template, q, "strict")
        dest = out / f"{task}.json"
        cli(*cmd, "--a", x, "--out", dest)
        result = read(dest)
        for k, r in result["leads"].items():
            eq(r["a_issued"], sum(bool(row["strict"]) and row["lead"] == k for row in q), "Issued")
            eq(r["paired"]["delta"], 0, "Self comparison")
            eq(r["complete"]["changed"], 0, "Backup")
        for scope, z in result["updates"].items():
            ref = select(service, task=task, scope=scope, a="carry", b="direct", subset="total")
            check(
                z["entry_change"], ref, "n changed blocks rmse_a rmse_b mae_a mae_b delta low high"
            )
            eq(z["services"]["delta"], 0, "Self service")
        if task in ("psp", "solo"):
            flex = out / f"{task}-flex.csv"
            dest = out / f"{task}-bounds.json"
            submit(flex, template, q, "flex")
            cli(*cmd, "--a", flex, "--b", x, "--out", dest)
            ref = select(bounds, task=task, scope="equal_leads", a="relaxed", b="direct")
            check(
                read(dest)["all_leads_equal_mse_bounds"],
                ref,
                "unknown_rows unknown_hours active_hours lower upper separate_lower separate_upper",
            )
        else:
            empty = out / f"{task}-empty.csv"
            dest = out / f"{task}-empty.json"
            submit(empty, template, q, None)
            cli(*cmd, "--a", empty, "--b", empty, "--fallback", "current", "--out", dest)
            z = read(dest)
            for k, r in z["leads"].items():
                eq(r["paired"]["n"], 0, "Zero direct")
                eq(r["complete"]["n"], r["measured"], "Open service")
                eq(r["complete"]["delta"], 0, "Identical fallback")

    results = csv_rows(outputs / "rolling/horizons.csv")
    gaps = csv_rows(outputs / "rolling/contrasts.csv")
    sources = {"recent": a.recent}
    if a.cache:
        sources.update(early=a.cache / "decision", historical=a.cache / "early")
    for era, source in sources.items():
        rows = csv_rows(forecasts / (era + ".csv"))
        for task in ("Dst", "Kp", "entry"):
            print("Rolling", era, task, flush=True)
            q = [r for r in rows if r["task"] == task]
            cmd = [EXP / "epochs/submit.py", "--era", era, "--task", task]
            label = f"{era}-{task}"
            tpl = out / f"{label}-template.csv"
            x = out / f"{label}-submit.csv"
            dest = out / f"{label}.json"
            backup = "persistence" if task == "Dst" else "climate"
            cli(*cmd, "--template", "--out", tpl)
            submit(x, tpl, q, "strict")
            extra = [
                "--forecasts",
                forecasts,
                "--source",
                source,
                "--reference",
                "strict",
                "--fallback",
                backup,
            ]
            cli(*cmd, *extra, "--submission", x, "--out", dest)
            report = read(dest)
            for k, r in report["leads"].items():
                z = select(results, era=era, task=task, lead=k, method="strict")
                check(r["candidate"], z, "n rmse mae brier positive log_loss average_precision")
                eq(r["common"], z["n"], "Candidate and reference support")
            r = report["aligned"]
            cmp = r["comparisons"]
            eq(select(cmp, a="reuse", b="reference_reuse")["delta"], 0, "Same policy")
            z = select(gaps, era=era, task=task, a="reuse_" + backup, b="now_" + backup)
            v = select(cmp, a="reuse", b="candidate")
            check(v, z, "changed delta")
            for i, k in enumerate(["block_lo", "block_hi"]):
                eq(v.get("interval", [None, None])[i], z[k], k)
            eq(sum(r["source_counts"].values()), r["n"], "Legitimate sources")
            if era == "recent":
                empty = out / (label + "-empty.csv")
                dest = out / (label + "-empty.json")
                submit(empty, tpl, q, None)
                cli(*cmd, *extra, "--submission", empty, "--out", dest)
                z = read(dest)
                eq(z["aligned"]["source_counts"]["0"], r["n"], "Backstop only")
                eq(
                    z["aligned"]["reference_source_counts"]["24"],
                    r["source_counts"]["24"],
                    "Strict reference retained",
                )
                eq(z["leads"]["24"]["common"], 0, "No common issue")
                eq(
                    z["leads"]["24"]["reference"]["n"],
                    report["leads"]["24"]["reference"]["n"],
                    "Nonzero reference",
                )
        del rows, q
    for period, phase, opt in [("2023-25", "kp", []), ("2026", "kp-2026", ["--later"])]:
        path = out / (phase + "-constant.csv")
        print("Paired bulletin CLI", period, flush=True)
        cli(EXP / "kp/template.py", path, "--constant", *opt, bare=True)
        cli(
            EXP / "kp/evaluate.py",
            EXP / "kp" / ("data-2026" if opt else "data"),
            out / phase,
            "--submission",
            path,
            *opt,
        )
        base = csv_rows(out / phase / "submission.csv")
        portable = out / (phase + "-portable")
        cli(
            ROOT / "reproduce/bulletins.py",
            "--task",
            "D4",
            "--period",
            period,
            "--out",
            portable,
            "--submission",
            path,
            bare=True,
        )
        ref = read(portable / "scores.json")
        for r in base:
            v = select(
                ref["contrasts"],
                a_model="candidate",
                b_model="reference",
                a_cycle=r["cycle"],
                b_cycle=r["cycle"],
                support="direct" if r["comparison"] == "paired" else "complete",
            )
            check(v, r, "n changed delta low high")
            eq(v["a"]["score"], r["mae_a"], "Candidate orientation")
            eq(v["b"]["score"], r["mae_b"], "Reference orientation")
    report = dict(
        status="passed",
        registered_tasks=4,
        rolling_panels=3 * len(sources),
        kp_periods=2,
        cli_runs=files,
        comparisons=checks,
        seconds=round(monotonic() - start, 2),
    )
    (out / "report.json").write_bytes((json.dumps(report, indent=2) + "\n").encode())
    print(report)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for key in ("run", "out", "recent", "cache", "registered"):
        p.add_argument("--" + key, type=Path, required=key in ["run", "out", "recent"])
    run(p.parse_args())
