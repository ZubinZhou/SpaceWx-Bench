"""An offline calibration task with label-free test features and all issue keys.

Construct blank submission keys with --template, generate views with --build
or score all complete participant probabilities with --submission. See README.md.
"""

from argparse import ArgumentParser
from collections import defaultdict
from contextlib import ExitStack
import csv
from datetime import datetime, timedelta
from email.utils import parsedate_to_datetime
import gzip
from hashlib import sha256
from itertools import islice
import json
import math
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
KP = HERE.parent / "kp"
sys.path.insert(0, str(ROOT / "reproduce"))
from value_rules import decimal_value

H = timedelta(hours=1)
UTC = "%Y-%m-%dT%H:%M:%SZ"
CUT = "2025-02-01T00:00:00Z"
CLOCKS = ("header", "modified", "wmo")
KEY = ("issue_utc", "target_utc", "lead", "clock")
VALUES = ("native", "inclusive", "linear", "climate", "mean_forecast", "missing")
PUBLIC = KEY + VALUES + ("slot_utc", "printed_utc", "evidence_utc", "kp_thirds")
TARGET = "kp_ge_5"
HEADER = KEY + ("probability",)
HIST = (datetime(2023, 1, 1), datetime(2025, 1, 1))
TEST = ((datetime(2025, 2, 1), datetime(2026, 1, 1)), (datetime(2026, 1, 1), datetime(2026, 10, 1)))
FIXED = {
    "wire.csv": "87c1fbff7821cdf4df550fe78c561e5d369e95f5decf138157abe359d8851c1c",
    "data/updates.csv": "4608ece4d429a2f53b72fa3cdb9346ff2c8dece23450a51720e244c215752a11",
    "data-2026/updates.csv": "39f8efc50f808a15aa1303e7b0464d10c881263a8ff8656b57b96ae62983e451",
    "data/observations.csv": "7b6fb3e76570a0b3fdf39c7d58a430f2b0d9b90849c511622c8c9bfb95073c8d",
    "data-2026/observations.csv": "b013ac067e6c6f30f8597d05fcf3bc60eebf04676e1aca54a4b4eb42043c34cf",
    "sources.json": "62961c7dfb263692b21e898b04af93b68352df56c0990933e5c1cfbf9e9aebb0",
}


def need(ok, reason):
    if not ok:
        raise ValueError(str(reason))


def digest(p):
    return sha256(p.read_bytes()).hexdigest()


def source(name):
    p = KP / name
    need(digest(p) == FIXED[name], "Changed input " + name)
    return p


def rows(file):
    with (gzip.open if file.name.endswith(".gz") else open)(
        file, "rt", newline="", encoding="utf8"
    ) as f:
        yield from csv.DictReader(f, strict=True)


def roster(train=False):
    for start, stop in [HIST] if train else TEST:
        for k in (24, 48, 72):
            begin = start
            while begin + k * H < stop:
                for clock in CLOCKS:
                    yield begin, begin + k * H, str(k), clock
                begin += 3 * H


def key(item):
    t, y, k, c = item
    return (t.strftime(UTC), y.strftime(UTC), k, c)


def writer(stream, header):
    w = csv.writer(stream, lineterminator="\n")
    w.writerow(header)
    return w


def publish(out, header, items):
    with out.open("x", encoding="utf8", newline="") as f:
        w = writer(f, header)
        w.writerows(items)


def sample():
    return ((*key(r), "") for r in roster())


def truth(train):
    if train:
        modified = json.loads(source("sources.json").read_bytes())["modified"]
        for year in (2023, 2024):
            need(
                parsedate_to_datetime(modified[f"Kp_def{year}.wdc"]) < datetime.fromisoformat(CUT),
                "Label released too late",
            )
        labels = islice(rows(source("data/observations.csv")), 5848)
    else:
        labels = (
            r
            for name in ("data", "data-2026")
            for r in rows(source(name + "/observations.csv"))
            if r["target_utc"] >= CUT
        )
    y = {r["target_utc"]: int(int(r["kp_thirds"]) >= 15) for r in labels}
    if train:
        need(len(y) == 5848 and max(y) == "2024-12-31T21:00:00Z", "Training labels")
    return y


def index(seq, fields):
    out = {}
    for r in seq:
        k = tuple(r[v] for v in fields)
        need(k not in out, "Duplicate key")
        out[k] = r
    return out


def histories(ref):
    checks = {
        "forecasts/exceedance/annual.csv": "bf30a1fa1a7e78f7b750179c1c2ad088c9ee19bff51f16e14b9cb3dea09fbc92",
        "forecasts/replication/base.csv.gz": "170cca25e7827dffcd4ea265d7f324c79d82899d314c338a08fee1af1e000be8",
    }
    keys = list(checks)
    for k in keys:
        need(digest(ref / k) == checks[k], "Forecast release " + k)
    p = index(rows(ref / keys[0]), ("issue_utc", "lead"))
    q = index((r for r in rows(ref / keys[1]) if r["fit_year"] == "2026"), ("issue_utc", "lead"))
    need(not p.keys() & q.keys() and len(q) == 6504, "Rolling grid")
    return {**p, **q}


def candidates():
    # Separate versions of the same target are never combined across clocks.
    by = defaultdict(list)
    for name in ("data", "data-2026"):
        for r in rows(source(name + "/updates.csv")):
            if r["kp_thirds"]:
                by[r["target_utc"], "ncei"].append(
                    (r["scheduled_utc"], r["issued_utc"], r["modified_utc"], r["kp_thirds"])
                )
    for r in rows(source("wire.csv")):
        if r["state"] != "chosen":
            continue
        stamp = r["scheduled_utc"]
        midnight = datetime.strptime(stamp, UTC).replace(hour=0, minute=0)
        for day in (1, 2):
            for h in range(0, 24, 3):
                target = (midnight + (day * 24 + h) * H).strftime(UTC)
                v = r[f"day{day}_h{h:02d}"]
                if v:
                    by[target, "wmo"].append((stamp, r["issued_utc"], r["wmo_utc"], v))
    return by


def latest(available, when, mode, train):
    good = []
    for slot, printed, second, v in available:
        if not slot or slot > when or not printed or printed > when:
            continue
        if train and (not second or second >= CUT):
            continue
        if mode != "header" and (not second or second > when):
            continue
        need(0 <= int(v) <= 27, "Bulletin range")
        # No late metadata in a participant view, even for the header scenario.
        good.append((slot, printed, second if mode != "header" else "", v))
    return max(good, default=("", "", "", ""))


def build(reference, out):
    inputs = histories(reference)
    reports = candidates()
    events = truth(True)
    out.mkdir(exist_ok=False, parents=True)
    hashes = {}
    for training, name in ((True, "train.csv"), (False, "test.csv")):
        total = 0
        written = {}
        with ExitStack() as stack:
            views = {}
            for lead in ("24", "48", "72"):
                for clock in CLOCKS:
                    subdir = out / clock / lead
                    subdir.mkdir(exist_ok=True, parents=True)
                    stream = stack.enter_context(
                        (subdir / name).open("x", encoding="utf8", newline="")
                    )
                    views[lead, clock] = writer(stream, PUBLIC + ((TARGET,) if training else ()))
                    written[lead, clock] = 0
            for item in roster(training):
                ik = key(item)
                origin, target, k, mode = ik
                b = inputs[origin, k]
                need(
                    b["target_utc"] == target and (target < "2025" if training else origin >= CUT),
                    "Test split",
                )
                choices = reports[target, ("wmo" if mode == "wmo" else "ncei")]
                pick = latest(choices, origin, mode, training)
                row = (*ik, *(b[x] for x in VALUES), *pick)
                written[k, mode] += 1
                views[k, mode].writerow((*row, events[target]) if training else row)
                total += 1
        need(total == (52488 if training else 43416), "Roster size")
        for (k, mode), n in written.items():
            path = f"{mode}/{k}/{name}"
            hashes[path] = {"rows": n, "sha256": digest(out / path)}
    save(out / "views.json", dict(fit=CUT, files=hashes))
    print("Wrote", sum(v["rows"] for v in hashes.values()), "rows in", len(hashes), "views")


def save(path, data):
    with path.open("x", encoding="utf8", newline="\n") as f:
        json.dump(data, f, indent=2)
        f.write("\n")


def read_submission(path):
    with path.open(encoding="utf8", newline="") as f:
        reader = csv.reader(f, strict=True)
        need(tuple(next(reader, ())) == HEADER, "Use the five template columns")
        for j, (row, case) in enumerate(zip(reader, roster(), strict=True), 2):
            need(
                len(row) == len(HEADER) and tuple(row[:-1]) == key(case),
                f"Wrong key or order at line {j}",
            )
            yield tuple(row[:4]), decimal_value(row[-1], upper=1, name=f"Line {j}")


def evaluate(samples):
    n = len(samples)
    if not n:
        return [0, "", "", "", "", "", ""]
    positives = sum(y for q, y in samples)
    brier = math.fsum((q - y) ** 2 for q, y in samples) / n
    rate = positives / n
    mean = math.fsum(q for q, y in samples) / n
    logs = 0
    by = defaultdict(list)
    for p, y in samples:
        q = min(1 - 1e-6, max(1e-6, p))
        logs -= math.log(q if y else 1 - q)
        by[p].append(y)
    tp = seen = 0
    value = 0.0
    for q in sorted(by, reverse=True):
        tp += sum(by[q])
        seen += len(by[q])
        value += sum(by[q]) * tp / seen
    return [n, positives, rate, mean, brier, logs / n, value / positives if positives else ""]


def score(submission, out):
    received = digest(submission)
    values = list(read_submission(submission))
    need(digest(submission) == received, "File changed while reading")
    need(len(values) == 43416, "Every test row is required")
    # Close the participant ledger before loading outcomes.
    y = truth(False)
    by = defaultdict(list)
    reports = candidates()
    for (o, target, k, c), p in values:
        slot = latest(reports[target, "wmo" if c == "wmo" else "ncei"], o, c, False)[0]
        by[o[:4], k, c, "complete"].append((p, y[target]))
        if slot:
            by[o[:4], k, c, "paired"].append((p, y[target]))
    out.mkdir(parents=True, exist_ok=False)
    result = [
        (year, k, clock, s, *evaluate(by[year, k, clock, s]))
        for year in ("2025", "2026")
        for k in ("24", "48", "72")
        for clock in CLOCKS
        for s in ("complete", "paired")
    ]
    publish(
        out / "scores.csv",
        "period lead clock scope n positive base_rate mean_probability brier log_loss average_precision".split(),
        result,
    )
    save(
        out / "receipt.json",
        dict(submission=received, rows=len(values), scores=digest(out / "scores.csv")),
    )
    print("Verified", len(values), "probabilities on a fixed calendar")


def main():
    p = ArgumentParser(description=__doc__)
    action = p.add_mutually_exclusive_group(required=True)
    action.add_argument("--template", action="store_true")
    action.add_argument("--build", action="store_true")
    action.add_argument("--submission", type=Path)
    p.add_argument("--reference", type=Path, default=Path("reference"))
    p.add_argument("--out", type=Path, required=True)
    a = p.parse_args()
    if a.template:
        publish(a.out, HEADER, sample())
    elif a.build:
        build(a.reference, a.out)
    else:
        score(a.submission, a.out)


if __name__ == "__main__":
    main()
