"""Score a SpaceWx-Bench submission with an extracted v1.1.0 benchmark kit."""

import argparse
from pathlib import Path
import subprocess
import sys


TASK_ALIASES = {"c3-solo": "c5-solo", "c3-psp": "c5-psp"}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--kit", type=Path, required=True, help="Extracted v1.1.0 benchmark kit")
    parser.add_argument("--task", choices=("c1", "c2", *TASK_ALIASES, *TASK_ALIASES.values()), required=True)
    parser.add_argument("--run", type=Path, required=True, help="Completed benchmark replay or C3 example run")
    parser.add_argument("--csv", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--partial", action="store_true")
    args = parser.parse_args()

    scorer = args.kit / "benchmark.py"
    if not scorer.is_file():
        parser.error(f"No scorer found in the extracted kit: {scorer}")

    # The archived scorer verifies the kit and writes its registered task ID.
    task = TASK_ALIASES.get(args.task, args.task)
    command = [
        sys.executable, "-B", str(scorer), "score", "--task", task,
        "--run", str(args.run), "--csv", str(args.csv), "--out", str(args.out),
    ]
    if args.partial:
        command.append("--partial")
    return subprocess.run(command).returncode


if __name__ == "__main__":
    sys.exit(main())
