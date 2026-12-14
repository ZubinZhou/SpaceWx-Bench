"""Verify the offline examples with only Python 3.11 and its standard library.

--tables accepts COMPANION/outputs or the portable example tables.
--templates optionally checks the 13 CSV templates from check_submissions.py.
The test writes synthetic inputs and scores to --out and never accesses the web.
"""

import argparse
import csv
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))
EXP = ROOT / "experiments"
LEARN = EXP / "learning"
sys.path.insert(0, str(LEARN))
import paired_bulletins as paired
import schedules
import offline


def need(v, msg):
    if not v:
        raise ValueError(msg)


def rows(p):
    with p.open(encoding="utf8", newline="") as f:
        yield from csv.DictReader(f, strict=True)


def run(script, *args):
    subprocess.run([sys.executable, "-IBS", script, *args], check=True)


def write(path, data):
    with path.open("w", encoding="utf8", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerows(data)


def bad_files(slots, path, entry):
    row = next(rows(entry))
    initial = list(row.values())
    errors = 0

    def rejected(fn):
        nonlocal errors
        try:
            fn()
        except ValueError:
            errors += 1
        else:
            raise ValueError("Expected rejection")

    for i, v in (
        (0, "2023-01-01"),
        (1, "2025-12-01T00:30:00Z"),
        (1, "2022-12-29T12:30:00Z"),
        (1, ""),
        (1, "2022-12-30"),
        (2, "2"),
        (10, "0.1"),
        (11, "-1"),
        (11, "nan"),
        (11, "10"),
        (19, "101"),
        (19, "inf"),
        (19, "-0.1"),
    ):
        trial = initial.copy()
        trial[i] = v
        write(path, [paired.HEADER, trial])
        rejected(lambda: paired.submission(path, slots))
    for bad in [[initial, initial], [initial[:4]], [initial[:2] + [""] * 18]]:
        write(path, [paired.HEADER] + bad)
        rejected(lambda: paired.submission(path, slots))
    rejected(lambda: paired.check_clock({"a": {("s", "t"): ("a", 2)}, "b": {("s", "u"): ("b", 1)}}))
    fields = offline.KEY + ["probability"]
    keyed = next(schedules.events())[0][:-1]
    # Check the rejection reason so a short fixture cannot pass by truncation.
    for q in [
        "",
        "nan",
        "-0.01",
        "1.00001",
        "+inf",
        "x",
        "1e999",
        "1_0",
        " 0.5",
        "0" * 65,
        "1.00000000000000001",
        "1e-400",
        "-1e-400",
        "١",
    ]:
        write(path, [fields, keyed + [q]])
        try:
            offline.parse(path)
        except ValueError as e:
            need(
                "entry 2" in str(e) or "probability at 2" in str(e),
                "Unexpected error for probability",
            )
            errors += 1
        else:
            raise ValueError("Invalid probability accepted")
    write(path, [fields, keyed + ["0.1"], keyed + ["0.1"]])
    rejected(lambda: offline.parse(path))
    return errors


def compare(out, tables):
    fields = 0
    maximum = 0.0

    def check(x, y):
        nonlocal maximum, fields
        err = abs(float(x) - float(y))
        need(err < 1e-10, "Point score discrepancy")
        fields += 1
        maximum = max(maximum, err)

    key = lambda r: tuple(r[k] for k in ("task", "period", "clock", "cycle", "labels"))
    raw = {key(r): r for r in rows(tables / "learning/scores.csv") if r["method"] == "raw"}
    actual = {key(r): r for r in rows(out / "events/scores.csv")}
    need(actual.keys() == raw.keys() and len(actual) == 64, "Learning keys")
    for k, r in actual.items():
        for (
            name
        ) in "total scored lost positives rate mean brier log_loss average_precision".split():
            check(r[name], raw[k][name])
    ref = {
        (r["period"], r["new"], r["old"]): r
        for r in rows(tables / "shared/recovery.csv")
        if r["domain"] == "full" and r["product"] == "gfz"
    }
    n = 0
    for r in rows(out / "paired/comparisons.csv"):
        if r["a_model"] == r["b_model"] == "reference":
            src = ref[r["period"], r["a_cycle"], r["b_cycle"]]
            target = int(src["n"])
            kp = r["task"] == "D4"
            check(r["n"], target * (8 if kp else 1))
            check(
                r["delta"],
                int(src["kp_sum" if kp else "flare_sum"]) / (target * (24 if kp else 10000)),
            )
            n += 1
        if r["a_model"] == r["b_model"] == "candidate":
            check(r["delta"], 0)
    need(n == 16 and fields == 624, "Comparisons")
    return dict(comparisons=fields, maximum_absolute_difference=maximum)


def check_all(out, templates, tables):
    out.mkdir(parents=True, exist_ok=False)
    catalog = schedules.public()
    need(catalog == schedules.catalog(), "Schedule digests")
    targets = catalog["tasks"]
    tested = {}

    def test(name, path):
        got = sha256(path.read_bytes()).hexdigest()
        need(got == targets[name]["template_sha256"], "Template " + name)
        tested[name] = got

    for name in targets:
        if name.startswith(("registered/", "rolling/")):
            if templates:
                test(name, templates / ("-".join(name.split("/")[1:]) + "-template.csv"))
        elif name.startswith("warnings/"):
            era = name.split("/")[1]
            path = out / (era + "-alerts.csv")
            run(EXP / "entry/alerts.py", "--era", era, "--template", "--out", path)
            test(name, path)
        elif name.startswith("bulletins/") and not name.endswith("/paired"):
            _, period, task = name.split("/")
            path = out / (period + task + ".csv")
            run(
                HERE / "bulletins.py",
                "--template",
                "--task",
                task,
                "--period",
                period,
                "--out",
                path,
            )
            test(name, path)
    path = out / "combined.csv"
    run(EXP / "replication/task.py", "--template", "--out", path)
    test("combine/Kp5", path)
    path = out / "outlook.csv"
    run(EXP / "outlook/submit.py", "--template", "--out", path)
    test("outlook/peak", path)
    path = out / "evening.csv"
    run(EXP / "evening/submit.py", "--template", "--out", path)
    test("evening/D5", path)
    path = out / "streams.csv"
    run(EXP / "streams/submit.py", "--template", "--out", path)
    test("streams/Dst", path)
    path = out / "dispatch.csv"
    run(EXP / "dispatch/submit.py", "--template", "--out", path)
    test("dispatch/Ap", path)
    run(EXP / "dispatch/submit.py", "--constant", "10", "--out", out / "ap")
    for r in rows(out / "ap/scores.csv"):
        need(int(r["direct"]) == int(r["n"]) and float(r["rmse_difference"]) == 0.0, "Immediate Ap")
    run(LEARN / "snapshots.py", out / "snapshots")
    path = out / "events-template.csv"
    run(LEARN / "example.py", out / "snapshots", path, "--template")
    test("learning/events", path)
    run(LEARN / "example.py", out / "snapshots", out / "entry.csv")
    run(LEARN / "offline.py", "--submission", out / "entry.csv", "--out", out / "events")
    path = out / "paired-template.csv"
    run(HERE / "paired_bulletins.py", "--template", "--out", path)
    test("bulletins/all/paired", path)
    slots = paired.schedule()
    need(len(paired.submission(path, slots)[0]) == 0, "Empty template")
    run(HERE / "paired_bulletins.py", "--demo", "--out", out / "demo.csv")
    invalid = bad_files(slots, out / "invalid.csv", out / "demo.csv")
    # A single New Year file must project into four lists at one timestamp.
    # The two periods share the preceding day's two slots (December 30).
    k = "2025-12-30T00:30:00Z"
    sample, _ = paired.submission(out / "demo.csv", slots)
    need(
        sum(
            (k, t) in q
            for q in sample.values()
            for t in ("2025-12-31T00:00:00Z", "2026-01-01T00:00:00Z")
        )
        == 4,
        "Boundary",
    )
    run(HERE / "paired_bulletins.py", "--submission", out / "demo.csv", "--out", out / "paired")
    count = 0
    for period in paired.b.PANELS:
        for task in ["D4", "D5"]:
            for x in rows(out / "paired" / (task + "-" + period) / "decisions.csv"):
                d = x["deadline_utc"]
                need(d < x["target_utc"] and int(x["source"]) <= int(x["cycle"]), "Schedule")
                if x["source_available_utc"]:
                    need(x["source_available_utc"] <= d, "Late decision")
                if x["model"] == "candidate":
                    need(int(x["source"]) == 2 * (int(x["cycle"]) // 2), "Carried PM")
                count += 1
    need(count == 98568, "Decisions")
    need(len(tested) == len(targets) - (0 if templates else 13), "Unchecked standalone template")
    report = dict(
        status="passed",
        templates=tested,
        reconstructed=len(targets),
        decisions=count,
        rejected=invalid,
    )
    if tables:
        report.update(compare(out, tables))
    (out / "report.json").write_bytes((json.dumps(report, indent=2) + "\n").encode())
    print(
        report["status"], len(tested), "submission templates,", invalid, "invalid entries rejected"
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--templates", type=Path)
    p.add_argument("--tables", type=Path)
    a = p.parse_args()
    check_all(a.out, a.templates, a.tables)
