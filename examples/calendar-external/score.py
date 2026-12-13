"""Score the completed median submissions against four original strict strategies."""
from pathlib import Path
import argparse
import csv
import hashlib
import json
import os
import subprocess
import sys

from submit import TASKS, check


def run(args):
    receipt = json.loads((args.submissions/"checks.json").read_bytes())
    check([r["task"] for r in receipt] == list(TASKS), "Unexpected task list")
    args.out.mkdir(exist_ok=False, parents=True)
    summaries = []
    env = dict(os.environ, OPENBLAS_NUM_THREADS="1", MKL_NUM_THREADS="1", OMP_NUM_THREADS="1",
               PYTHONUTF8="1", LOKY_MAX_CPU_COUNT="1")
    for record in receipt:
        task = record["task"]
        f = args.submissions / (task + ".csv")
        check(record["sha256"] == hashlib.sha256(f.read_bytes()).hexdigest(), "Different submission")
        output = args.out / (task + ".json")
        command = [sys.executable, "-B", args.root/"reproduce/run_calendar.py", "score",
                   "--task", task, "--csv", f, "--run", args.run, "--out", output]
        if record["abstentions"]:
            command.append("--partial")
        subprocess.run(command, check=True, env=env)
        summary = json.loads(output.read_bytes())["calendar_summary"]
        check(summary["eligible"] == record["eligible"] and summary["issued_a"] == record["issued"],
              "Forecast count mismatch")
        summaries.append(summary)
        print(task, summary["common_verified"], summary["policy_delta"])
    with (args.out/"summary.csv").open("x", encoding="utf-8", newline="") as fp:
        writer = csv.DictWriter(fp, fieldnames=list(summaries[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(summaries)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[2])
    parser.add_argument("--run", type=Path, required=True)
    parser.add_argument("--submissions", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    run(parser.parse_args())
