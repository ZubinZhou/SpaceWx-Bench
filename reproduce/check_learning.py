"""Offline negative controls and invalid inputs for the bulletin learning task."""

import argparse
import csv
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys


HERE = Path(__file__).resolve().parents[1] / "experiments/learning"
sys.path.insert(0, str(HERE))
import score
from predict import load
from snapshots import KEY, snapshot


def need(x, why):
    if not x:
        raise ValueError(why)


def adversarial():
    # No model, catalog, or real measurement. Each synthetic update has a distinct number.
    t = "2025-04-10T00:00:00Z"
    slots = [f"2025-04-0{k}T{h}:30:00Z" for k in (8, 9) for h in ("00", "12")]
    source = {("D4", t, z): (z, z, v) for z, v in zip(slots, [0, 1, 2, 3])}
    tests = 0
    for clock in ("modified_5", "header"):
        for j in range(4):
            args = ("D4", "2025", clock, j, slots, t)
            row = snapshot(*args, source)
            need(row[7:11] == list(range(j + 1)) + [""] * (3 - j), "Synthetic versions")
            future = {k: (a, b, 99 if a > slots[j] else v) for k, (a, b, v) in source.items()}
            need(snapshot(*args, future) == row, "Access to a later issue")
            tests += 2
            for side in [0, 1]:
                late = source.copy()
                parts = list(late["D4", t, slots[j]])
                parts[side] = slots[j].replace("30:00", "35:01")
                late["D4", t, slots[j]] = tuple(parts)
                q = snapshot(*args, late)
                need(q[7 + j] == (j if clock == "header" and side == 1 else ""), "Clock boundary")
                tests += 1
                if j < 3:
                    later = snapshot("D4", "2025", clock, j + 1, slots, t, late)
                    need(later[7 + j] == j, "Late issue failed to reappear")
                    tests += 1
    return tests


def run(a):
    out = a.out
    out.mkdir(exist_ok=False, parents=True)
    frames = score.panel(a.rows, a.models)
    temporal = adversarial()
    invalid = []
    scratch = out / "fixtures"
    scratch.mkdir()

    def call(script, *v):
        subprocess.run([sys.executable, "-B", str(HERE / script), *map(str, v)], check=True)

    demo = scratch / "raw.csv"
    call("example.py", a.rows, demo)
    trial = scratch / "tables"
    call("score.py", a.rows, a.models, trial, "--submission", demo)
    with (trial / "scores.csv").open(encoding="utf8", newline="") as f:
        metrics = list(csv.DictReader(f))

    def scores(name):
        return [
            {k: v for k, v in row.items() if k != "method"}
            for row in metrics
            if row["method"] == name
        ]

    need(
        len(scores("raw")) == 64 and scores("raw") == scores("participant"),
        "Raw submission parity",
    )
    with demo.open(encoding="utf8", newline="") as f:
        rows = csv.reader(f)
        header = next(rows)
        x = next(rows)
        y = next(rows)
    mini = frames.iloc[:2].copy()
    bad = scratch / "bad.csv"
    cases = dict(
        duplicated=[x, x],
        short=[x],
        wrong_order=[y, x],
        extra=[x, y, y],
        width=[x[:-1], y],
        hidden_column=[x + ["1"], y],
        changed_time=[x[:5] + [y[6]] + x[6:], y],
        wrong_task=[["D5"] + x[1:], y],
    )
    cases.update(
        {
            "value_" + str(i): [x[:-1] + [p], y]
            for i, p in enumerate(
                [
                    "",
                    "NaN",
                    "inf",
                    "1e309",
                    "-0.01",
                    "1.0001",
                    "1_0",
                    "0.1 ",
                    "=1/2",
                    "1.00000000000000001",
                    "-1e-400",
                    "1e-400",
                    "١",
                ]
            )
        }
    )
    for key, records in cases.items():
        with bad.open("w", encoding="utf8", newline="") as f:
            w = csv.writer(f, lineterminator="\n")
            w.writerow(header)
            w.writerows(records)
        try:
            score.submission(mini, bad)
        except ValueError:
            invalid.append(key)
        else:
            raise ValueError("Accepted corrupt row " + key)
    # A new test-label column or mutated CSV cannot pass the sealed training input.
    source = scratch / "forged"
    source.mkdir()
    for n in ["snapshots.json", "train.csv"]:
        (source / n).write_bytes((a.rows / n).read_bytes())
    (source / "test.csv").write_bytes(
        (a.rows / "test.csv").read_bytes().replace(b"target_utc,", b"target_utc,event,", 1)
    )
    try:
        load(source)
    except ValueError as exc:
        need("Snapshot hash" in str(exc), "Expected locked test roster")
        invalid.append("test_labels")
    else:
        raise ValueError("Accepted test-label column")
    need(list(frames[KEY]) == KEY, "Key order")
    report = dict(
        status="passed",
        raw_rows=len(frames),
        service_parity=64,
        temporal_controls=temporal,
        invalid_rejected=invalid,
        submission_sha256=sha256(demo.read_bytes()).hexdigest(),
    )
    (out / "report.json").write_bytes((json.dumps(report, indent=2) + "\n").encode())
    print(json.dumps(report))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for arg in ("rows", "models", "out"):
        p.add_argument(arg, type=Path)
    run(p.parse_args())
