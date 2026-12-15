"""Translate an intact single-model stream run into a three-lead report case.

Fixed fits and independent test rows only. Cap 3,542 s. No participant imports.
The join uses only the published Joint inputs and an already completed stream run.
"""
import argparse
import csv
from collections import defaultdict
from datetime import date, datetime, timedelta
from decimal import Decimal
from hashlib import sha256
from io import StringIO
import json
from pathlib import Path
import re
from zipfile import ZipFile

CLOCK = 3542
LEADS = (21, 45, 69)
UNIT = 10**12
RAW = "dc1584058b0de9c8348a4919071e4834327824bc9e4a19c741a57a42b31191e7"
VIEWS = "4e92e3188e713c215672f86183c3d2308812bb987ba820d1cff2e148c1d7471a"
DRIVER = "bf214372045fdad2aa2fc378daeb66232fe4b89e549d5a62ef7ebe53a38fede2"
SCORER = "8ad5fe91244618ceea4e468be0deb39e220015397e84cc824ecbefe9b7a4b658"
TASKS = {
    True: "e07dcdb0224cb303929764399dd18fb3c6b3cffd58bd847cf6a98b362a76cdba",
    False: "85e2f4fbb34e355d0344f99f55e60531ecd3c97809b848e0f8685d4754e39ffa",
}
KEY = ["target_utc", "lead", "decision_utc"]
DAY = timedelta(days=1)


def need(ok, msg):
    if not ok:
        raise ValueError(msg)


def unique(items):
    d = dict(items)
    need(len(d) == len(items), "Duplicate field")
    return d


def raw(f, expected=None):
    data = f.read_bytes()
    need(expected is None or sha256(data).hexdigest() == expected, "Digest " + f.name)
    return data


def doc(f, expected=None):
    return json.loads(raw(f, expected), object_pairs_hook=unique)


def write(f, values):
    with f.open("x", encoding="utf8", newline="\n") as out:
        json.dump(values, out, indent=2, sort_keys=True, allow_nan=False)
        out.write("\n")


def csv_rows(data, fields=None):
    it = csv.DictReader(StringIO(data.decode("utf8"), newline=""))
    if fields:
        need(it.fieldnames == fields, "Prediction fields")
    return list(it)


def validate(trial):
    done = doc(trial / "complete.json")
    need(done["forecasts"] == 6024 and done["processes"] == 18
         and done["reference"] is False, "Expected a complete single-model run")
    seal = doc(trial / "seal.json", done["seal"])
    need(seal["views"] == VIEWS and seal["source"] == DRIVER and seal["scorer"] == SCORER
         and seal["timestamp_checks"] == 8214 and set(seal["entries"]) == {"entrant"},
         "Unknown stream version")
    entry = seal["entries"]["entrant"]
    older = entry["older"]
    need(type(older) is bool, "History flag")
    root = trial / ("prior" if older else "history")
    deck = doc(root / "arms.json", TASKS[older])
    folder = trial / "entrant"
    scores = folder / "results"
    receipt = doc(scores / "receipt.json")
    need(receipt == dict(files=entry["files"], views=VIEWS, keys=3012), "Scoring receipt")
    refs = done["scores"]["entrant"]
    totals = csv_rows(raw(scores / "scores.csv", refs["scores"]))
    raw(scores / "bands.csv", refs["bands"])
    dest = folder / "predictions"
    names = {k + ".csv" for k in deck["folds"]}
    need(sorted(names) == sorted(entry["files"]) == sorted(entry["counts"])
         == sorted(f.relative_to(dest).as_posix() for f in dest.rglob("*") if f.is_file())
         and len(names) == 18, "Prediction roster")
    complete = {}
    for k, digest in sorted(deck["folds"].items()):
        tag, arm = k.split("/")
        year, h = map(int, tag.split("-"))
        view = root / k
        spec = doc(view / "task.json", digest)
        raw(view / "train.csv", spec["train"])
        test = csv_rows(raw(view / "test.csv", spec["test"]))
        name = k + ".csv"
        answers = csv_rows(raw(dest / name, entry["files"][name]), KEY + ["as_of_utc", "prediction"])
        need(len(test) == len(answers) == entry["counts"][name], "Missing prediction")
        for record, ans in zip(test, answers, strict=True):
            target = datetime.fromisoformat(record["target_utc"])
            t = target.date()
            clock = record["decision_utc"]
            when = ans["as_of_utc"]
            need(None not in ans and all(ans[c] == record[c] for c in KEY)
                 and t.year == year and record["lead"] == str(h)
                 and target - datetime.fromisoformat(clock) == timedelta(hours=h)
                 and when == datetime.fromisoformat(when).strftime("%Y-%m-%dT%H:%M:%SZ")
                 and record["latest_release"] <= when <= clock, "Key or input clock")
            value = ans["prediction"]
            need(re.fullmatch(r"-?\d{1,158}\.\d{12}", value), "Expected twelve-place prediction")
            v = int(value.replace(".", ""))
            paired = record["pair"] == "1"
            need(paired or v == int(record["x"]) * UNIT, "Invalid backup")
            point = complete.setdefault((t, h), dict(paired=paired, at=clock))
            need(point["paired"] == paired and point["at"] == clock and arm not in point,
                 "Duplicate or unpaired output")
            point[arm] = v
    need(len(complete) == 3012 and all(set(z) == {"at","base","plus","paired"}
         for z in complete.values()), "Calendar")
    return complete, totals, done["seal"], older


def release_map(z, clocks):
    ready = {a["doc"]: a for a in csv_rows(z.read("report.csv")) if a["status"] == "ready"}
    ids = {}
    for item in csv_rows(z.read("documents.csv")):
        file = item["doc"]
        if item["kind"] != "RSGA" or item["status"] != "ready" or file not in ready:
            continue
        printed = datetime.fromisoformat(item["issued_utc"])
        need(printed.second == 0, "Printed precision")
        when = max(printed + timedelta(seconds=59), datetime.fromisoformat(item["archive_utc"]))
        need(when == datetime.fromisoformat(ready[file]["release"]), "Report release")
        relevant = str(when.date()) + "T23:00:00Z"
        if relevant not in clocks:
            continue
        # Next decision is at least 23 h away for a release after today's 23 UTC.
        room = (datetime.fromisoformat(relevant) - when).total_seconds()
        if 0 <= room < CLOCK:
            need(item["origin"] == str(when.date()) == ready[file]["date"]
                 and relevant not in ids, "Delayed older report needs re-issuance")
            ids[relevant] = file
    need(len(set(ids.values())) == len(ids) == 985, "Uncertain report inventory")
    return ids


def make_case(trial, inputs, out, fixed):
    need(fixed is True, "Read GUIDE.md first. Only fixed rules independent across test rows qualify.")
    out.mkdir(parents=True)
    cases, totals, seal, older = validate(trial)
    clocks = {z["at"] for z in cases.values()}
    need(len(clocks) == 1006, "Decision dates")
    raw(inputs, RAW)
    with ZipFile(inputs) as z:
        ids = release_map(z, clocks)
        need({x["at"] for x in cases.values() if x["paired"]} == set(ids), "Loss mask")
        need(all(a["paired"] == (a["at"] in ids) for a in cases.values()), "Cross-lead eligibility")
        # Only now read verification labels for the already frozen predictions.
        labels = {}
        for v in csv_rows(z.read("daily.csv")):
            t = date.fromisoformat(v["date"])
            if t.year < 2024:
                continue
            need(t not in labels and v["primary"] == "1" and int(v["flux"]) > 0
                 and str(t) + "T20:00:00Z" < max(v["modified_utc"], v["issue_upper_utc"])
                 <= "2026-12-13T15:09:54Z", "Verification release")
            labels[t] = int(v["flux"]) * UNIT
    need(len(labels) == 1004, "Verification coverage")
    vectors = defaultdict(lambda: [0, 0, 0])
    for (t, h), x in cases.items():
        vectors[x["at"]][LEADS.index(h)] = abs(x["plus"] - labels[t]) - abs(x["base"] - labels[t])
    names = ["plus_minus_base_" + str(h) for h in LEADS]
    sums = [sum(column) for column in zip(*vectors.values(), strict=True)]
    for index, h in enumerate(LEADS):
        ref, = [r for r in totals if r["reference"] == "base" and r["period"] == "all"
                and r["lead"] == str(h)]
        need(ref["n"] == "1004" and ref["pairs"] == "983" and
             abs(Decimal(ref["delta"]) - Decimal(sums[index])/(1004 * UNIT)) < Decimal("1e-8"),
             "Nominal scores")
    groups = []
    for clock in sorted(vectors):
        states = [dict(late=[], loss_sums=vectors[clock])]
        if clock in ids:
            states.append(dict(late=[ids[clock]], loss_sums=[0,0,0]))
        groups.append(dict(id=clock[:10], states=states))
    case = out / "case.json"
    write(case, dict(names=names, episodes=groups))
    info = dict(case=sha256(raw(case)).hexdigest(), seal=seal, older=older, scale=UNIT,
                rows=len(cases)*2, targets=1004, decisions=len(groups), cap=CLOCK, files=len(ids),
                sums=sums, ties=[k for k, v in zip(names, sums, strict=True) if v == 0])
    write(out / "entry.json", info)
    return info


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    for name in ("trial", "inputs", "out"):
        cli.add_argument(name, type=Path)
    cli.add_argument("--fixed", action="store_true", required=True,
                     help="Confirm fixed fits, current row only, no test-time state or arrival feature")
    a = cli.parse_args()
    info = make_case(a.trial, a.inputs, a.out, a.fixed)
    print(json.dumps(info, indent=2))
    if info["ties"]:
        print("Nominal tie. No joint strict sign test for this full set.")
