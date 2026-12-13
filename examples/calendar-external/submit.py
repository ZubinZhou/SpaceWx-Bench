"""Four prospective-style median submissions from an existing historical calendar run.

Only the feature files and empty templates are opened. There is no training step.
The optional audits examine temporal visibility, not the accuracy of the clock proxy.
"""
import argparse
import csv
import hashlib
import json
import math
from collections import deque
from datetime import datetime, timedelta
from pathlib import Path
from statistics import median


TASKS = {
    "wind-field-grid": (72, 692, "input-grid/d1/features.csv", "field_mag_avg"),
    "dst-grid": (24, 8760, "dst-grid/inputs/features.csv", "dst_nt"),
    "psp-to-solo-grid": (24, 522, "input-grid/d3/solo-features.csv", "vr"),
    "solo-to-psp-grid": (24, 818, "input-grid/d3/psp-features.csv", "vr"),
}
HEADER = ("issue_utc", "target_utc", "prediction")
HOUR = timedelta(hours=1)
LAGS = range(7, 1, -1)


def check(condition, message):
    if not condition:
        raise ValueError(message)


def read(path):
    with path.open("r", encoding="utf-8", newline="") as stream:
        yield from csv.DictReader(stream, strict=True)


def utc(key):
    return datetime.strptime(key, "%Y-%m-%dT%H:%M:%SZ")


def parse(value):
    if value == "":
        return None
    x = float(value)
    check(math.isfinite(x), "Use a blank for unavailable sensor values")
    return x


def schedule(root, task):
    lead, size = TASKS[task][:2]
    rows = list(read(root / "benchmark/origins" / (task + ".csv")))
    check(len(rows) == size, "Schedule size changed")
    times = []
    for r in rows:
        check(tuple(r) == HEADER and not r["prediction"], "Expected an empty template")
        t = utc(r["issue_utc"])
        check(t + lead * HOUR == utc(r["target_utc"]), "Wrong lead")
        check(not times or times[-1] < t, "Unordered or duplicate origin")
        times.append(t)
    return rows, times


def samples(run, task, times):
    """Reconstruct a stream of source-hour values without verification fields."""
    _, _, filename, channel = TASKS[task]
    path = run / filename
    points = {}
    if task == "dst-grid":
        last = None
        for source in (path.with_name("features_warmup.csv"), path):
            for row in read(source):
                t = utc(row["source_hour_utc"])
                check(utc(row["issue_utc"]) == t + 2 * HOUR, "D2 clock mismatch")
                check(last is None or t == last + HOUR, "D2 hour missing or repeated")
                last = t
                points[t] = parse(row[channel])
    else:
        for t, row in zip(times, read(path), strict=True):
            check(utc(row["issue_utc"]) == t, "Template and feature order disagree")
            for lag in LAGS:
                key = t - lag * HOUR
                check(key not in points, "Overlapping issue histories")
                points[key] = parse(row[f"{channel}_t_minus_{lag}"])
    return points


def predict(window):
    """Numerical model interface: six scalars or missing entries, ordered oldest first."""
    valid = [x for x in window if x is not None]
    return median(valid) if len(valid) >= 3 else None


def extract(t, stream):
    return tuple(stream[t - lag * HOUR] for lag in LAGS)


class Perturbed:
    """A different counterfactual for each issue, evaluated lazily on access."""
    def __init__(self, past, cutoff, replacement):
        self.past = past
        self.cutoff = cutoff
        self.replacement = replacement

    def __getitem__(self, hour):
        if hour > self.cutoff:
            return self.replacement
        return self.past[hour]


def dispatch(t, record):
    # Only the honest sensor stream is projected into the predictor.
    return predict(extract(t, record["sensor"]))


def audit(t, full, past):
    """Check both forecast and abstention invariance; None is an abstention."""
    streamed = predict(past)
    check(tuple(past) == extract(t, full), "Truncated and full feature slices differ")
    poison = [dict(sensor=Perturbed(full, t - 2 * HOUR, v),
                   mock_truth=v, mock_event=bool(i)) for i, v in enumerate((-77., 888.))]
    for alternate in poison:
        check(dispatch(t, alternate) == streamed, "Later values changed a decision")
    # Negative control places an actual six-entry look-ahead model behind the
    # same perturbation. All six source hours violate the original issue cutoff.
    leaked = [dispatch(t + 6 * HOUR, alt) for alt in poison]
    check(leaked[0] != leaked[1], "Failed to detect the look-ahead control")
    check(poison[0]["mock_truth"] != poison[1]["mock_truth"] and
          poison[0]["mock_event"] != poison[1]["mock_event"], "Metadata control failed")


def generate(root, run, task, out):
    rows, times = schedule(root, task)
    points = samples(run, task, times)
    ordered = iter(sorted(points.items()))
    item = next(ordered, None)
    active = deque(maxlen=6)
    issued = 0
    target = out / (task + ".csv")
    with target.open("x", encoding="utf-8", newline="") as fp:
        w = csv.writer(fp, lineterminator="\n")
        w.writerow(HEADER)
        for t, row in zip(times, rows, strict=True):
            # Monotone release. Value at source hour h becomes available at h+2h.
            while item is not None and item[0] + 2 * HOUR <= t:
                active.append(item)
                item = next(ordered, None)
            check([h for h, _ in active] == [t - lag * HOUR for lag in LAGS],
                  "Missing or invalid lag slot")
            window = tuple(value for _, value in active)
            audit(t, points, window)
            prediction = predict(window)
            if prediction is not None:
                issued += 1
                w.writerow([row["issue_utc"], row["target_utc"], prediction])
    return dict(task=task, eligible=len(rows), issued=issued, abstentions=len(rows)-issued,
                prefix_checks=len(rows), counterfactual_checks=2*len(rows),
                lookahead_detected=len(rows), sha256=hashlib.sha256(target.read_bytes()).hexdigest())


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[2])
    p.add_argument("--run", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    args = p.parse_args()
    args.out.mkdir(parents=True, exist_ok=False)
    receipt = [generate(args.root, args.run, task, args.out) for task in TASKS]
    (args.out/"checks.json").write_bytes((json.dumps(receipt, indent=2)+"\n").encode())
    for r in receipt:
        print(r["task"], r["issued"], "/", r["eligible"])
