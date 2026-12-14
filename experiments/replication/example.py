"""Example using the original 2025 coefficients, one lead and scenario at a time.

predict() sees a single test record and no labels, timestamps from future
cycles, other leads or other clock scenarios. No training or external data.
"""

from argparse import ArgumentParser
import json
import math
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from task import CLOCKS, CUT, HEADER, KEY, PUBLIC, digest, need, rows, publish, key, roster

SEAL = "a045b08744dac3ba794ebbfbbcda86638abd83b06599b09c4699484b8602d2aa"


def predict(row, models):
    p = max(1e-6, min(1 - 1e-6, float(row["native"])))
    x = math.log(p / (1 - p))
    if row["kp_thirds"]:
        spec = models["joint"]
        a, b = spec["coef"]
        z = spec["intercept"] + a * x + b * (int(row["kp_thirds"]) / 3)
    else:
        spec = models["cal_native"]
        z = spec["intercept"] + spec["coef"][0] * x
    return 1 / (1 + math.exp(-z))


def forecasts(views, seal):
    need(digest(seal) == SEAL, "Calibration coefficients")
    specs = json.loads(seal.read_bytes())
    need(specs["cutoff"] == CUT, "Training cutoff")
    result = {}
    for h in (24, 48, 72):
        for mode in CLOCKS:
            (group,) = (m for m in specs["parameters"] if m["lead"] == h and m["clock"] == mode)
            last = ""
            for row in rows(views / mode / str(h) / "test.csv"):
                need(
                    tuple(row) == PUBLIC and row["clock"] == mode and row["lead"] == str(h),
                    "Unexpected features",
                )
                now = row["issue_utc"]
                need(
                    now >= CUT
                    and now > last
                    and max(row["slot_utc"], row["printed_utc"], row["evidence_utc"]) <= now,
                    "Causality",
                )
                last = now
                ix = tuple(row[c] for c in KEY)
                result[ix] = predict(row, group["models"])
    need(len(result) == 43416, "Support")
    for job in roster():
        k = key(job)
        yield *k, result.pop(k)
    need(not result, "Schedule")


def run(views, reference, out):
    publish(out, HEADER, forecasts(views, reference / "forecasts/exceedance/seal.json"))


if __name__ == "__main__":
    p = ArgumentParser(description=__doc__)
    for name in ("views", "reference", "out"):
        p.add_argument("--" + name, type=Path, required=True)
    a = p.parse_args()
    run(a.views, a.reference, a.out)
