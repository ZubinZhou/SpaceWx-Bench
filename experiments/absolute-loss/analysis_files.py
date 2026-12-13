"""Files and identity checks shared by the secondary absolute-loss scripts."""
import argparse
import csv
import hashlib
import json
from pathlib import Path


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
PLAN = "a4699408fbdb3385336ad6a584d634ec96fcd70bee2cccc45be17906103ee74f"


def check(ok, message):
    if not ok:
        raise ValueError(message)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def data(path):
    return json.loads(path.read_bytes())


def read(path):
    with path.open(encoding="utf8", newline="") as f:
        return list(csv.DictReader(f))


def write(path, rows):
    path.parent.mkdir(exist_ok=True, parents=True)
    with path.open("x", encoding="utf8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


def save(path, obj):
    with path.open("x", encoding="utf8", newline="\n") as f:
        json.dump(obj, f, indent=2, allow_nan=False)
        f.write("\n")


def arguments(doc):
    p = argparse.ArgumentParser(description=doc)
    p.add_argument("--run", type=Path, required=True, help="Completed extended CPU replay")
    p.add_argument("--out", type=Path, required=True, help="Separate analysis directory")
    p.add_argument("--cache", type=Path, help="Defaults to RUN/inputs")
    p.add_argument("--expected", type=Path, help="Defaults to CACHE/expected")
    a = p.parse_args()
    a.cache = a.cache or a.run/"inputs"
    a.expected = a.expected or a.cache/"expected"
    return a


def verified(run):
    check(digest(HERE/"protocol.md") == PLAN, "Check the analysis plan")
    receipt = data(run/"verification.json")
    check(receipt["status"] == "passed" and receipt["extended"], "Complete an extended replay first")
    for k, h in receipt["proofs"].items():
        check(digest(run/k) == h, "Changed replay proof " + k)
    ref = data(ROOT/"reproduce/result-hashes.json")
    ref.update(data(ROOT/"reproduce/decision-hashes.json"))
    comp = data(run/"comparison.json")
    check(comp["status"] == "passed" and comp["files"].keys() == ref.keys() and len(ref) == 52,
          "Require all extended comparisons")
    for k, item in comp["files"].items():
        check(digest(run/k) == item["sha256"] and ref[k] == item["reference"],
              "Changed replay output " + k)
