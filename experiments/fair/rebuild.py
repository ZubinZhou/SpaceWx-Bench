"""Rebuild decision, flare and paired tables from the pinned forecasts."""

import argparse, subprocess, sys
from pathlib import Path
from comparison import BASE, need, np
from common import read, load, HERE, sha


def check(folder):
    reference = BASE / "tables"
    need(len(list(reference.glob("*/*"))) == 19, "missing reference tables")
    for f in sorted(reference.glob("*/*")):
        actual = folder / f.relative_to(reference)
        need(sha(f) == sha(actual), str(f.relative_to(reference)))
    # Cross-check individual endpoints against the original six-model study,
    # which predates this paired protocol and used independent code paths for selection.
    prior = {
        (v["panel"], v["model"], v["rate"], v["threshold"]): v
        for v in read(HERE / "results/alarm_budget.csv")
    }
    matches = 0
    for r in read(folder / "decision/scores.csv"):
        tag = "ordinary" if r["threshold"] == "ordinary" else "stress"
        k = (r["panel"], r["model"], r["rate"], tag)
        if k not in prior:
            continue
        for a, b in [
            ("intact", "timely"),
            ("minimum", "minimum"),
            ("merged_h", "merged_hours"),
            ("max_h", "max_hours"),
            ("fp24", "nominal24"),
            ("fp48", "nominal48"),
        ]:
            need(r[a] == prior[k][b], str((k, a)))
        matches += 1
    need(matches >= 108, "incomplete cross-check")
    print(matches, "prior model rows agree")
    for y in ("2025", "2026"):
        freq = [r for r in read(folder / "cross/frequency.csv") if r["year"] == y]
        check = load(folder / ("cross/shared-" + y + ".json"))
        need(sum(int(r["count"]) for r in freq) == check["count"], "joint total")
    print("All published scientific tables agree. Timings are machine-dependent.")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out", type=Path, required=True)
    a = p.parse_args()
    a.out.mkdir(parents=True, exist_ok=False)
    for script, name in [
        ("decisions", "decision"),
        ("drift", "drift"),
        ("transfer", "cross"),
        ("screen", "short"),
    ]:
        subprocess.run(
            [sys.executable, "-B", BASE / (script + ".py"), "--out", a.out / name], check=True
        )
    check(a.out)
