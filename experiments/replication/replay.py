"""Reapply frozen calibrations, verify the original probability ledger and rescore on all dates.

Pass --refit with the recent archive directory and the exact later prefix to fit
both sets of base learners. With no raw files, use the public model forecasts.
The optional --decimal-check uses a separate evaluation of the same logistic maps.
"""

from argparse import ArgumentParser
from pathlib import Path
from hashlib import sha256
from collections import Counter
from io import TextIOWrapper
import math
import csv
import gzip
import json
import subprocess
import sys
import os

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "reproduce"))
from get_updates import inventory


def need(ok, why):
    if not ok:
        raise ValueError(why)


def digest(f):
    return sha256(f.read_bytes()).hexdigest()


def compare(path, old, compressed):
    with (
        gzip.open(path, "rb") if compressed else path.open("rb") as a,
        gzip.open(old, "rb") if compressed else old.open("rb") as b,
    ):
        r, t = [
            csv.reader(TextIOWrapper(x, encoding="utf8", newline=""), strict=True) for x in (a, b)
        ]
        head = next(r)
        need(head == next(t), "Schema")
        max_gap = 0.0
        n = 0
        fields = Counter()
        for n, (u, v) in enumerate(zip(r, t, strict=True), 1):
            for col, x, y in zip(head, u, v, strict=True):
                if x != y:
                    if compressed:
                        need(
                            col
                            in {
                                "native",
                                "inclusive",
                                "linear",
                                "strict",
                                "climate",
                                "mean_forecast",
                                "cal_native",
                                "cal_mean",
                                "matched",
                                "bulletin_only",
                                "joint",
                                "binary",
                            },
                            "Changed key, bulletin or date",
                        )
                    x1, x2 = float(x), float(y)
                    gap = abs(x1 - x2)
                    need(
                        math.isfinite(gap) and gap <= (5e-13 if compressed else 1e-10),
                        (n, col, x, y),
                    )
                    fields[col] += 1
                    max_gap = max(max_gap, gap)
    return dict(rows=n, max_abs=max_gap, differences=dict(sorted(fields.items())))


def run(a):
    out = a.out
    ref = a.reference / "forecasts/replication"
    need(
        (a.refit and a.prefix and a.recent) or (not a.refit and not a.prefix and not a.recent),
        "--refit, --recent and --prefix must be used together",
    )
    need(not out.resolve().is_relative_to(a.reference.resolve()), "Separate output")
    out.mkdir(exist_ok=False, parents=True)
    for k, v in inventory().items():
        if k.startswith(("forecasts/replication/", "outputs/replication/")):
            need(digest(a.reference / k) == v["sha256"], "Published file changed: " + k)
    env = dict(
        os.environ,
        OPENBLAS_NUM_THREADS="1",
        MKL_NUM_THREADS="1",
        OMP_NUM_THREADS="1",
        NUMEXPR_NUM_THREADS="1",
        PYTHONUTF8="1",
    )

    def cli(name, *args):
        subprocess.run(
            [
                sys.executable,
                "-B",
                str(HERE / (name + ".py")),
                "--reference",
                str(a.reference),
                *map(str, args),
            ],
            env=env,
            check=True,
        )

    series = {}
    base = ref
    if a.refit:
        base = out / "base"
        cli("base", "--recent", a.recent, "--prefix", a.prefix, "--out", base)
        new, old = [json.loads((p / "base.json").read_bytes()) for p in (base, ref)]
        need(new["evidence"] == old["evidence"], "Training membership")
        series["base"] = compare(base / "base.csv.gz", ref / "base.csv.gz", True)
    ledger = out / "ledger"
    cli("reuse", "--base", base, "--out", ledger, *(["--decimal-check"] if a.decimal_check else []))
    series["ledger"] = compare(ledger / "forecast.csv.gz", ref / "forecast.csv.gz", True)
    # Always separate published-forecast scoring from a newly trained or
    # higher-precision run, which must recompute scores on its own predictions.
    scored = ledger if a.refit or a.decimal_check else ref
    cli("score", "--forecasts", scored, "--out", out / "tables")
    cli(
        "audit",
        "--base",
        base,
        "--forecasts",
        scored,
        "--tables",
        out / "tables",
        "--out",
        out / "audit.json",
    )
    result = json.loads((out / "audit.json").read_bytes())
    need(
        result["status"] == "passed"
        and result["forecast_rows"] == 39024
        and result["rows"] == 12330,
        "Audit",
    )
    for key in result["files"]:
        series[key] = compare(
            out / "tables" / key, a.reference / "outputs/replication" / key, False
        )
    report = dict(
        status="passed",
        fit=a.refit,
        decimal_check=a.decimal_check,
        scored="recomputed" if scored == ledger else "archived",
        checks=series,
    )
    with (out / "report.json").open("x", encoding="utf8", newline="\n") as f:
        json.dump(report, f, indent=2)
        f.write("\n")
    print(
        "Transfer check",
        report["scored"],
        "max absolute gap",
        max(r["max_abs"] for r in series.values()),
    )


if __name__ == "__main__":
    p = ArgumentParser(description=__doc__)
    for name in ("reference", "out", "recent", "prefix"):
        p.add_argument("--" + name, type=Path, required=name in ("reference", "out"))
    p.add_argument("--refit", action="store_true")
    p.add_argument("--decimal-check", action="store_true")
    run(p.parse_args())
