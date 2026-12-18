"""Compare KP, D5 and D6 on shared outages. KP uses joint validation calibration."""
import argparse
import csv
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
EXP = ROOT / "experiments"
sys.path.insert(0, str(EXP / "certify"))


def matrix(out):
    from tasks import load, need, write
    from guarantees import solve

    need(not out.exists(), "choose a fresh output folder")
    ref = EXP / "unified/matrix/out/pairs.csv"
    with ref.open(encoding="utf8") as f:
        lookup = {
            (r["task"], r["period"], frozenset([r["a"], r["b"]])): r
            for r in csv.DictReader(f)
            if r["protocol"] == ("joint5" if r["task"] == "KP" else "original")
            and r["metric"] in ("H", "negMAE") and r["pct"] == "5" and r["runs"] == "2"
        }
    rows, windows = [], []
    for task, make in load.items():
        for t in make(**({"joint": True} if task == "KP" else {})):
            pairs = solve(t)
            keep = set(t.names)
            for pair in pairs:
                a, b = pair["a"], pair["b"]
                r = lookup[task, t.period, frozenset([a, b])]
                lo, hi = int(r["low"]), int(r["high"])
                if a != r["a"]:
                    lo, hi = -hi, -lo
                need((lo, hi) == (pair["low"], pair["high"]), "published interval")
                if lo > 0:
                    keep.discard(b)
            rows.extend(pairs)
            windows.append(dict(task=task, period=t.period, pairs=len(pairs),
                                independent=sum(int(p["separate"] > 0) for p in pairs),
                                shared=sum(int(p["low"] > 0) for p in pairs),
                                retained=" ".join(sorted(keep))))
            print({"KP": "joint-5, 12h notice, continuous events, any timely hit",
                   "D5": "5% negative days", "D6": "negative MAE"}[task],
                  "5% files, at most two runs", windows[-1], flush=True)
    need(len(rows) == 48, "incomplete core roster")
    out.mkdir(parents=True)
    write(out / "summary.csv", windows)
    write(out / "pairs.csv", rows)


if __name__ == "__main__":
    if sys.argv[1:2] in (["matrix"], ["all"]):
        parser = argparse.ArgumentParser(description="Recompute core pairs or demo all tasks")
        parser.add_argument("mode", choices=["all", "matrix"])
        parser.add_argument("--out", required=True, type=Path)
        args = parser.parse_args()
        if args.out.exists():
            parser.error("choose a fresh output folder")
        if args.mode == "matrix":
            matrix(args.out)
        else:
            for task in ("KP", "D5", "D6"):
                subprocess.run([sys.executable, __file__, "demo", task,
                                "--out", args.out / task], check=True)
    elif len(sys.argv) == 1 or sys.argv[1] in ("--help", "-h"):
        print(__doc__)
        print("KP demo/compare use joint-5 by default. Add --per-lead for separate caps.")
        print("python benchmark.py all --out trial        # demo + replay all three")
        print("python benchmark.py matrix --out core      # verify 48 core pairs")
        print("python benchmark.py {demo,prepare,example,compare,replay} {KP,D5,D6} --help")
    else:
        from run import main
        main(joint=True)
