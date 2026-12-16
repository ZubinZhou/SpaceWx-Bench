"""Replace predict(row), then run the nine separate public Kp views."""

import sys
import csv
import json
import math
from pathlib import Path
from datetime import datetime, timedelta
from collections import defaultdict

here = Path(__file__).resolve().parent
sys.path.insert(0, str(here.parent / "replication"))
import task as t
import example


def predict(row):
    native = float(row["native"])
    if row["kp_thirds"] == "":
        return native
    return (native + int(int(row["kp_thirds"]) >= 15)) / 2


def submit(views, out, seal):
    t.need(t.digest(seal) == example.SEAL, "Reference parameters")
    params = json.loads(seal.read_bytes())["parameters"]
    matched = {}
    # One forecast at a time. Only public fields are passed to predict.
    native = {}
    blend = {}
    for mode in t.CLOCKS:
        for lead in (24, 48, 72):
            (spec,) = [
                x["models"] for x in params if x["clock"] == mode and x["lead"] == lead
            ]
            last = ""
            for r in t.rows(views / mode / str(lead) / "test.csv"):
                key = tuple(r[k] for k in t.KEY)
                now, target, h, c = key
                t.need(tuple(r) == t.PUBLIC and c == mode and int(h) == lead, "Schema")
                t.need(
                    datetime.fromisoformat(target) - datetime.fromisoformat(now)
                    == timedelta(hours=lead),
                    "Lead",
                )
                t.need(
                    now > last
                    and now >= t.CUT
                    and max(r[k] for k in ("slot_utc", "printed_utc", "evidence_utc"))
                    <= now,
                    "Time",
                )
                last = now
                native[key] = float(r["native"])
                blend[key] = predict(dict(r))
                # Same calibration support as joint whenever a bulletin exists.
                a = spec["matched" if r["kp_thirds"] else "cal_native"]
                p = max(1e-6, min(1 - 1e-6, native[key]))
                linear = a["intercept"] + a["coef"][0] * math.log(p / (1 - p))
                matched[key] = 1 / (1 + math.exp(-linear))
    for name, preds in [("native", native), ("blend", blend), ("matched", matched)]:
        t.publish(
            out / (name + ".csv"),
            t.HEADER,
            ((*k, preds.pop(k)) for k in map(t.key, t.roster())),
        )
        t.need(not preds, "Extra keys")


def verify(out, files):
    # Only called once submissions and scoring receipts are sealed.
    labels = {}
    for sub in ["data", "data-2026"]:
        with (here.parent / "kp" / sub / "observations.csv").open() as f:
            for r in csv.DictReader(f):
                if r["target_utc"] >= t.CUT:
                    labels[r["target_utc"]] = int(r["kp_thirds"]) >= 15
    matched = set()
    for file in (out / "views").glob("*/*/test.csv"):
        with file.open() as f:
            for r in csv.DictReader(f):
                if r["kp_thirds"]:
                    matched.add(tuple(r[k] for k in t.KEY))
    summary = {}
    for name in files:
        sq = defaultdict(list)
        receipt = json.loads((out / name / "receipt.json").read_bytes())
        assert receipt["submission"] == files[name] == t.digest(out / (name + ".csv"))
        with (out / (name + ".csv")).open() as f:
            for o, target, h, c, v in list(csv.reader(f))[1:]:
                loss = (float(v) - labels[target]) ** 2
                for scope in ["complete", "paired"]:
                    if scope == "complete" or (o, target, h, c) in matched:
                        sq[o[:4], h, c, scope].append(loss)
        with (out / name / "scores.csv").open() as f:
            for r in csv.DictReader(f):
                k = tuple(r[x] for x in ("period", "lead", "clock", "scope"))
                sample = sq.pop(k, [])
                assert len(sample) == int(r["n"])
                if sample:
                    assert abs(sum(sample) / len(sample) - float(r["brier"])) < 1e-11
                else:
                    assert r["brier"] == ""
                row = summary.setdefault(k, [len(sample)])
                assert len(sample) == row[0]
                row.append(r["brier"])
        assert not sq
    assert len(summary) == 36 and all(len(v) == 5 for v in summary.values())
    t.publish(
        out / "comparison.csv",
        ["year", "lead", "clock", "scope", "n", *files],
        ((*k, *v) for k, v in sorted(summary.items())),
    )
    print("Verified all 144 Brier rows including empty groups.")


def run(ref, out):
    out.mkdir(parents=True, exist_ok=False)
    views = out / "views"
    t.build(ref, views)
    submit(views, out, ref / "forecasts/exceedance/seal.json")
    example.run(views, ref, out / "calibrated.csv")
    files = {
        name: t.digest(out / (name + ".csv"))
        for name in ["native", "blend", "matched", "calibrated"]
    }
    t.save(
        out / "frozen.json",
        dict(
            code=t.digest(Path(__file__)),
            submissions=files,
            views=t.digest(views / "views.json"),
        ),
    )
    for name in files:
        t.score(out / (name + ".csv"), out / name)
    verify(out, files)


if __name__ == "__main__":
    run(Path(sys.argv[1]), Path(sys.argv[2]))
