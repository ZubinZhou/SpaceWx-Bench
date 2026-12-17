"""Check the public calendar commands on submissions with no shared issue.

The two artificial submissions partition the template. A third, complete file
acts as a backup. Compare the resulting service scores with those obtained by
writing both completed forecasts in full before calling the evaluator.
"""

import argparse
import csv
import hashlib
import json
import math
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
CLI = ROOT / "reproduce/run_calendar.py"
HEADER = ["issue_utc", "target_utc", "prediction"]
# Scheduled and verified counts, followed by the origin and scale of the toy values.
TASKS = {
    "wind-field-grid": (692, 671, 6, 0.25),
    "dst-grid": (8760, 8760, -20, 1),
    "psp-to-solo-grid": (522, 419, 405, 5),
    "solo-to-psp-grid": (818, 349, 405, 5),
}


def check(condition, message):
    if not condition:
        raise ValueError(message)


def close(a, b, message):
    check(math.isfinite(a) and math.isfinite(b) and abs(a - b) <= 1e-8, message)


def submissions(task, folder):
    n, _, center, step = TASKS[task]
    template = ROOT / "benchmark/origins" / (task + ".csv")
    with template.open(encoding="utf-8", newline="") as stream:
        header, *rows = csv.reader(stream, strict=True)
    check(header == HEADER and len(rows) == n, "Template header or size")
    check(rows == sorted(rows) and len({r[0] for r in rows}) == n, "Issue keys")
    data = {k: [] for k in ("A", "B", "C", "AC", "BC")}
    for i, (issue, target, empty) in enumerate(rows):
        check(empty == "", "Expected an empty template")
        a = center + step * ((3 * i) % 17 - 11)
        b = center + step * ((7 * i) % 19 - 5)
        c = center + step * ((5 * i) % 7 - 3)
        if i % 2 == 0:
            data["A"].append((issue, target, a))
            b = c
        else:
            data["B"].append((issue, target, b))
            a = c
        data["C"].append((issue, target, c))
        data["AC"].append((issue, target, a))
        data["BC"].append((issue, target, b))
    files = {}
    for k, rows in data.items():
        path = folder / (k + ".csv")
        with path.open("x", encoding="utf-8", newline="") as stream:
            writer = csv.writer(stream, lineterminator="\n")
            writer.writerow(HEADER)
            writer.writerows(rows)
        files[k] = path
    return files


def run_commands(task, run, folder):
    files = submissions(task, folder)
    env = dict(
        os.environ, OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1", MKL_NUM_THREADS="1",
        LOKY_MAX_CPU_COUNT="1", PYTHONUTF8="1", PYTHONNOUSERSITE="1",
    )

    def call(mode, name, *args):
        dest = folder / (name + ".json")
        subprocess.run(
            [sys.executable, "-B", CLI, mode, "--task", task, "--run", run, "--out", dest, *args],
            check=True, env=env, stdout=subprocess.DEVNULL,
        )
        return json.loads(dest.read_bytes())

    def pair(name, first, second, mode="compare"):
        options = [] if mode == "compare" else ["--alternate", files["C"]]
        return call(mode, name, "--a", files[first], "--b", files[second], *options)

    ab = pair("split", "A", "B")["calendar_summary"]
    ba = pair("swap", "B", "A")["calendar_summary"]
    tie = pair("tie", "A", "A")["calendar_summary"]
    full = pair("complete", "AC", "BC")["calendar_summary"]
    pol = pair("policies", "A", "B", "policies")
    mae = pair("absolute", "A", "B", "absolute")
    filled = pair("filled", "AC", "BC", "absolute")
    cap = ["--wind-cap", "100"] if task == "wind-field-grid" else []
    board = call(
        "winners", "winners", "--entry", "A", files["A"], "--entry", "B", files["B"],
        "--alternate", files["C"], *cap,
    )
    return ab, ba, tie, full, pol, mae, filled, board


def verify(task, ab, ba, tie, full, pol, mae, filled, board):
    n, measured, _, _ = TASKS[task]
    for row in (ab, ba, tie, full):
        check(row["eligible"] == n and row["verified"] == measured, "Schedule")
        check(row["unknown"] == n - measured, "Unobserved count")
    for row in (ab, ba):
        check(row["common_verified"] == 0, "Disjoint submissions")
        check(row["issued_a"] == row["issued_b"] == n // 2, "Issued count")
        check(row["verified_a"] + row["verified_b"] == measured, "Measured partition")
        check(row["common_rmse_a"] is row["common_rmse_b"] is None, "Invented paired RMSE")
        close(row["policy_delta"], row["policy_rmse_a"] - row["policy_rmse_b"], "Service gap")
    for x, y in (("a", "b"), ("b", "a")):
        check(ab["verified_" + x] == ba["verified_" + y] > 0, "Reversed support")
        check(ab["fallback_verified_" + x] == ab["verified_" + y], "Backup count")
        close(ab["policy_rmse_" + x], ba["policy_rmse_" + y], "Reversed service")
    close(ab["policy_delta"], -ba["policy_delta"], "Reversed gap")
    close(ab["lower95"], -ba["upper95"], "Reversed lower percentile")
    close(ab["upper95"], -ba["lower95"], "Reversed upper percentile")
    check(tie["common_verified"] == ab["verified_a"], "Identical coverage")
    check(tie["policy_delta"] == tie["lower95"] == tie["upper95"] == 0, "Identical pair")
    check(full["common_verified"] == measured, "Complete submissions")
    for method in (pol, mae):
        check(method["scheduled"] == n and method["measured"] == measured, "Policy support")
        common = method["common"]
        check(common["n"] == 0 and common["a"] is common["b"] is None, "Absent pair")
    check(pol["common"]["delta"] is mae["common"]["gap"] is None, "Invented gap")
    check(board["common"] == 0 and board["measured"] == measured, "Board support")
    check(board["ranking"]["unknown_targets"] == n - measured, "Board targets")
    for idx, key in enumerate((ab["fallback"], "submitted")):
        entry = pol["policies"][key]
        service = entry["policy"]
        check(service["n"] == measured, "Policy size")
        check(entry["cells"]["both"]["scheduled"] == 0, "Overlapping issues")
        check(entry["cells"]["neither"]["scheduled"] == 0, "Dropped issues")
        for side in ("a", "b"):
            check(entry["cells"][side + "_only"]["observed"] == ab["verified_" + side], "Cell")
            method = board["methods"][side.upper()]
            check(method["common_rmse"] is None, "Board common error")
            check(method["measured_issued"] == ab["verified_" + side], "Board measured support")
            expected = (ab if idx == 0 else full)["policy_rmse_" + side]
            close(service[side], expected, "Equivalent service")
            close(method["measured_service_rmse"][idx], expected, "Board service")
            close(full["common_rmse_" + side], full["policy_rmse_" + side], "Full service")
        close(service["delta"], service["a"] - service["b"], "Gap accounting")
        close(
            sum(x["mse_contribution"] for x in entry["cells"].values()),
            service["a"] ** 2 - service["b"] ** 2,
            "Loss by issuance group",
        )
        if ab["dataset"] == "D3":
            lower, upper = entry["scheduled_mse_bounds"]
            row = ab if idx == 0 else full
            close(lower, row["d3_full_mse_lower"], "D3 lower")
            close(upper, row["d3_full_mse_upper"], "D3 upper")
            # With two services the optimal margin is the extreme of one gap.
            detail = board["ranking"]["policies"][idx]["entries"]
            for endpoint in ("lower", "upper"):
                close(detail["A"][endpoint], -lower, "D3 A margin")
                close(detail["B"][endpoint], upper, "D3 B margin")
    if ab["dataset"] == "D3":
        close(ab["d3_full_mse_lower"], -ba["d3_full_mse_upper"], "D3 reversed lower")
        close(ab["d3_full_mse_upper"], -ba["d3_full_mse_lower"], "D3 reversed upper")
        check(tie["d3_full_mse_lower"] == tie["d3_full_mse_upper"] == 0, "D3 ties")
    alt = mae["policies"]["submitted"]
    check(alt["measured"] == filled["common"], "Equivalent absolute loss")
    check(alt == filled["policies"]["submitted"], "Absolute loss sensitivity")
    rows = [entry for p in board["ranking"]["policies"] for entry in p["entries"].values()]
    rows.extend(board["ranking"]["joint"])
    for r in rows:
        check([r["lower"], r["upper"]] == sorted((r["primal"], r["dual"])), "Margin order")
    return dict(
        scheduled=n, measured=measured, issued_each=n // 2,
        verified_a=ab["verified_a"], verified_b=ab["verified_b"],
        paired=ab["common_verified"], missing_outcomes=n - measured,
        checked_margins=len(rows),
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", type=Path, required=True, help="Completed full primary calendar")
    parser.add_argument("--out", type=Path, help="New JSON receipt. Prints to stdout by default.")
    args = parser.parse_args()
    if args.out:
        if args.out.exists():
            parser.error("Use a new output path")
        args.out.parent.mkdir(exist_ok=True, parents=True)
    results = {}
    with TemporaryDirectory(dir=args.out.parent if args.out else None) as tmp:
        for task in TASKS:
            folder = Path(tmp) / task
            folder.mkdir()
            results[task] = verify(task, *run_commands(task, args.run, folder))
    record = dict(
        status="passed", scope="Synthetic predictions on historical calendars. Interface check only.",
        script_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        commands=8 * len(results), tasks=results,
    )
    data = json.dumps(record, indent=2, allow_nan=False)
    if args.out:
        with args.out.open("x", encoding="utf8", newline="\n") as stream:
            stream.write(data + "\n")
    print(data)


if __name__ == "__main__":
    main()
