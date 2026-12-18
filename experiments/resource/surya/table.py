"""Regenerate Appendix H from the released paired summaries."""
from pathlib import Path
import csv
from math import isclose

root = Path(__file__).resolve().parent
with (root / "scores.csv").open() as f:
    rows = list(csv.DictReader(f))
with (root / "coverage.csv").open() as f:
    coverage = list(csv.DictReader(f))
print("Task  Calls  Pairs  Surya   Reference  Loss")
for k in ("D1", "D2", "D5"):
    flare = k == "D5"
    ref = "rule" if flare else "ridge"
    split = "val" if flare else "test"
    n = sum(int(c["scored"]) for c in coverage if (c["task"], c["split"]) == (k, split))
    r, = [v for v in rows if (v["task"], v["period"], v["h"], v["ref"]) == (k, "pooled", "72", ref)]
    a, b = float(r["loss"]), float(r["baseline"])
    if n != int(r["n"]) or not isclose(a - b, float(r["delta"]), abs_tol=1e-10):
        raise ValueError(k)
    digits = 4 if flare else 3
    label = "Outlook" if flare else "Ridge"
    print(f"{k} {n:7d} {r['anchors']:>6}  {a:.{digits}f}  {label:10s} {b:.{digits}f}")
