"""Create a small optional local report after replay_paper.py. No upload or network."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import re
import subprocess

from compare_results import compare, identities, digest, require


ROOT = Path(__file__).resolve().parents[1]
STAGES = ["reproduce/verify_benchmark.py","experiments/absolute-loss/run.py",
          "experiments/time-transfer/review/run.py","reproduce/check_review.py",
          "experiments/dst-history/decision/delivery/run.py","experiments/training-coverage/run.py",
          "experiments/time-transfer/near_first.py","reproduce/check_archive_growth.py",
          "reproduce/compare_results.py",
          "reproduce/check_comparison.py"]


def checkout():
    """Optional public commit ID of the current checkout. Avoid inspecting enclosing repositories."""
    if not (ROOT/".git").exists():
        return None
    try:
        result = subprocess.check_output(["git","-C",ROOT,"rev-parse","HEAD"],
                                         stderr=subprocess.DEVNULL,text=True).strip()
        return result if re.fullmatch("[a-f0-9]{40}",result) else None
    except (OSError,subprocess.CalledProcessError):
        return None


def report(run,expected):
    def data(path):
        return json.loads((run/path).read_bytes())
    paper = data("paper-verification.json")
    ext = data("verification.json")
    require(paper["status"]==ext["status"]=="passed" and ext["extended"] is True,"Incomplete replay")
    require([r["script"] for r in paper["stages"]]==STAGES,"Different workflow")
    require(tuple(map(len,(paper["proofs"],ext["proofs"])))==(20,29),"Incomplete evidence")
    # Recheck the reference index and every CSV or JSON field using local files only.
    reference = identities(True,near_first=True)
    result = compare(run,expected,near_first=True)
    require(result==data("paper-comparison.json"),"Comparison changed")
    for rec in (paper,ext):
        for name,h in rec["proofs"].items():
            path = (run/name).resolve()
            require(path.is_relative_to(run.resolve()) and (path.suffix==".json" or name in reference) and
                    digest(path)==h, "Unexpected or changed proof")
    for name in ("tables","values","csv_rows","identical_bytes","maximum_difference",
                 "changed_bindings","changed_values"):
        require(result[name]==paper[name],"Summary differs")
    require(data("extended-inventory.json")["identities"]==371,"Source set")
    require(digest(ROOT/STAGES[0])==ext["script_sha256"],"Replay script differs")
    require(type(paper["offline"]) is bool and paper["offline"]==ext["offline"],"Mode")
    time = float(paper["seconds"])
    require(math.isfinite(time) and 0<time<1.e8,"Elapsed time")
    # Never forward arbitrary strings from receipts, the environment or Git remotes.
    def category(name,allowed):
        v = paper[name]
        return v if v in allowed else "other"
    py = paper["python"]
    require(re.fullmatch(r"3[.]11[.][0-9]{1,3}",py),"Unexpected Python")
    ref = hashlib.sha256(json.dumps(reference,sort_keys=True).encode("ascii")).hexdigest()
    return dict(workflow="SpaceWx-Bench CPU replay",checked_tables=result["tables"],
                checked_fields=result["values"],identical_files=result["identical_bytes"],
                maximum_difference=result["maximum_difference"],checked_inputs=371,python=py,
                os=category("os",("Windows","Linux","Darwin")),
                architecture=category("architecture",("AMD64","x86_64","aarch64","arm64")),
                offline=paper["offline"],seconds=round(time,2),current_checkout=checkout(),
                reference_set_sha256=ref,result_report_sha256=digest(run/"paper-comparison.json"))


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run",type=Path,required=True)
    parser.add_argument("--expected",type=Path,help="Defaults to RUN/inputs/expected")
    parser.add_argument("--out",type=Path,help="New JSON file. Prints to stdout by default.")
    args = parser.parse_args()
    obj = report(args.run,args.expected or args.run/"inputs/expected")
    text = json.dumps(obj,indent=2,allow_nan=False)
    if args.out:
        with args.out.open("x",encoding="utf8",newline="\n") as f:
            f.write(text+"\n")
    else:
        print(text)
