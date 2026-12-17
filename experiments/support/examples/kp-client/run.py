"""Issue, seal, grade, then independently verify a Kp participant offline."""
import argparse
from pathlib import Path
import re
import subprocess
import sys


EXAMPLE = Path(__file__).resolve().parent
ROOT = EXAMPLE.parents[1]
SCORER = ROOT / "experiments" / "linked" / "participant.py"
DATA = ROOT / "kits" / "SpaceWx-Bench-Decisions.zip"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("trial", type=Path, help="new output directory")
    parser.add_argument("--model", type=Path, help="trusted local Python callback")
    args = parser.parse_args()
    source = (args.model or EXAMPLE / "half.py").resolve(strict=True)
    if args.trial.exists():
        parser.error("please choose a fresh output directory")
    call = [sys.executable, "-B", SCORER]
    issue = subprocess.check_output(call + ["issue", DATA, source, args.trial], text=True)
    digest = issue.strip().splitlines()[-1]
    if not re.fullmatch("[0-9a-f]{64}", digest):
        raise RuntimeError("no SHA-256 at issue")
    print("Issued", digest, flush=True)
    subprocess.run(call + ["grade", args.trial, digest], check=True)
    test = [sys.executable, "-IBS", EXAMPLE / "verify.py", args.trial, digest]
    if args.model is None:
        test.append("--half")
    subprocess.run(test, check=True)


if __name__ == "__main__":
    main()
