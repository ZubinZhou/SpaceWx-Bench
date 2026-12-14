"""Verify the Ap CLI against the privately reconstructed reports, including late filings.

Requires the Ap replay directory. The test does not export any mail values.
"""

import argparse
import csv
import json
import math
from pathlib import Path
import subprocess
import sys

SUBMIT = Path(__file__).resolve().parents[1] / "experiments/dispatch/submit.py"
sys.path.insert(0, str(SUBMIT.parent))
import submit


def require(ok, why):
    if not ok:
        raise ValueError(why)


def records(p):
    with p.open(encoding="utf8", newline="") as f:
        yield from csv.DictReader(f, strict=True)


def call(*v):
    subprocess.run([sys.executable, "-IBS", str(SUBMIT), *map(str, v)], check=True)


def run(a):
    a.out.mkdir(exist_ok=False, parents=True)
    template = a.out / "template.csv"
    call("--template", "--out", template)
    rows = list(records(template))
    archive = list(records(a.replay / "private/issues.csv"))
    require(len(rows) == len(archive) == 18345, "Wrong roster length")
    data = a.out / "private-entry.csv"
    with data.open("x", encoding="utf8", newline="") as f:
        wr = csv.writer(f, lineterminator="\n")
        wr.writerow(submit.COLUMNS)
        for key, row in zip(rows, archive):
            require(
                not key["prediction"]
                and not key["issued_utc"]
                and (key["nominal"], key["target"]) == (row["nominal"], row["target"]),
                "Wrong template key",
            )
            # A dispatch after its own target starts is unusable at every available deadline.
            if row["au"] and row["au_stamp"] < row["target"]:
                wr.writerow([key["nominal"], key["target"], row["au_stamp"], row["au"]])
    dest = a.out / "replay"
    call("--submission", data, "--out", dest)

    def key(r):
        return tuple(r[k] for k in ["period", "days", "deadline", "clock"])

    ref = a.replay / "outputs/dispatch"
    data1 = {
        key(r): r
        for r in records(ref / "services.csv")
        if r["subset"] == "all" and r["backup"] == "RSGA"
    }
    data2 = {key(r): r for r in records(ref / "coverage.csv")}
    total = 0
    for r in records(dest / "scores.csv"):
        z = key(r)
        cover = data2[z]
        measured = data1.pop(z)
        require(
            int(r["direct"]) == int(cover["au_own_n"])
            and int(r["current_us"]) == int(cover["us_own_n"]),
            "Support",
        )
        for n in (
            "n",
            "reused",
            "changed",
            "rmse_immediate",
            "rmse_reuse",
            "rmse_difference",
            "mae_immediate",
            "mae_reuse",
            "mae_difference",
        ):
            require(
                math.isclose(float(r[n]), float(measured[n]), abs_tol=1.0e-10, rel_tol=1.0e-11),
                "Score " + n,
            )
        total += 11
    require(not data1 and total == 330, "Panels")
    row0 = ["2010-01-01", "2010-01-03", "2010-01-01T23:45:00Z", "21"]
    row1 = ["2010-01-01", "2010-01-04", "2010-01-01T23:45:01Z", "5"]
    tests = {
        "repeated": [row0, row0],
        "two_clocks": [row0, row1],
        "unknown": [["2010-01-02", "2010-01-07", *row0[2:]]],
        "too_early": [row0[:2] + ["2009-12-31T23:45:00Z", "21"]],
        "after_target": [row0[:2] + ["2010-01-03T00:00:00Z", "1"]],
        "column": [row0 + ["0"]],
        "blank": [row0[:-1] + [""]],
    }
    for s in [
        "NaN",
        "inf",
        "-1",
        "401",
        "1_1",
        "1e501",
        "12 ",
        "400.00000000000000001",
        "-1e-400",
        "1e-400",
        "١",
    ]:
        tests["invalid_" + s] = [row0[:-1] + [s]]
    for group in tests.values():
        bad = a.out / "invalid.csv"
        with bad.open("w", encoding="utf8", newline="") as f:
            w = csv.writer(f)
            w.writerow(submit.COLUMNS)
            w.writerows(group)
        try:
            submit.load(bad)
        except ValueError:
            continue
        raise ValueError("Invalid submission accepted")
    chosen = submit.choices(
        {
            tuple(row0[:2]): (row0[2], 21.0),
            ("2010-01-02", "2010-01-04"): ("2010-01-03T00:00:00Z", 5),
        }
    )
    exact = [r for r in chosen if r["target"] == "2010-01-03" and r["deadline"] == "2345"]
    require(
        exact[1]["direct"] == 1 and exact[2]["previous"] == "2010-01-01",
        "Deadline or reuse boundary",
    )
    late = [r for r in chosen if r["target"] == "2010-01-04" and r["deadline"] == "0000"]
    require(not late[1]["direct"] and late[2]["previous"] == "2010-01-02", "Strict midnight")
    receipt = dict(
        status="passed", equal_fields=total, panels=30, invalid_inputs=len(tests), timing_checks=4
    )
    (a.out / "report.json").write_bytes((json.dumps(receipt, indent=2) + "\n").encode())
    print(json.dumps(receipt))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("replay", type=Path)
    p.add_argument("out", type=Path)
    run(p.parse_args())
