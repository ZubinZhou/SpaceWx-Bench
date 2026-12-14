"""Create and verify blank multi-horizon submission templates without forecast or outcome data.

Python standard library. Use --list for IDs, --template ID --out NAME.csv to start,
or --check to reconstruct all rosters and compare their public digests.
"""

import argparse
import csv
from datetime import datetime, timedelta
from hashlib import sha256
import io
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
BENCH = ROOT / "benchmark"
MANIFEST = BENCH / "update-tasks.json"
H = timedelta(hours=1)
LEADS = (24, 48, 72)
BASE = {"Wind": "wind-field", "Dst": "dst", "solo": "psp-to-solo", "psp": "solo-to-psp"}
EPOCHS = {"early": (1975, 1984), "historical": (1997, 2009), "recent": (2023, 2025)}
TARGETS = {
    "Wind": ("D1", "Wind field magnitude", "nT", 1, "RMSE"),
    "Dst": ("D2", "Hourly Dst", "nT", 1, "RMSE"),
    "Kp": ("D2", "Three-hour planetary Kp", "Kp", 3, "RMSE"),
    "entry": ("D2", "Dst <= -50 nT after 24 hours above -50", "probability", 24, "Brier"),
    "psp": ("D3", "Radial speed at Parker Solar Probe", "km/s", 1, "orbit-weighted RMSE"),
    "solo": ("D3", "Radial speed at Solar Orbiter", "km/s", 1, "orbit-weighted RMSE"),
    "D4": ("D4", "Definitive three-hour planetary Kp", "Kp", 3, "MAE"),
    "peak": ("D4", "Daily maximum planetary Kp", "Kp", 24, "MAE"),
    "D5": ("D5", "UTC day with at least one GOES X1+ flare peak", "probability", 24, "Brier"),
    "Ap": ("supplement", "Planetary equivalent daily amplitude", "Ap", 24, "RMSE"),
    "paired": ("D4+D5", "Two-day Kp and flare bulletin files", "mixed", [3, 24], ["MAE", "Brier"]),
    "Kp5": ("D2+D4", "Kp >= 5, three-hour bin", "probability", 3, "Brier"),
    "events": ("D4+D5", "Kp >= 5 and X1+ probabilities", "probability", [3, 24], "Brier"),
}
IDS = (
    ["registered/" + k for k in BASE]
    + [f"rolling/{era}/{k}" for era in EPOCHS for k in ("Dst", "Kp", "entry")]
    + [f"bulletins/{p}/{k}" for p in ("2023-25", "2026") for k in ("D4", "D5")]
    + ["dispatch/Ap", "bulletins/all/paired", "learning/events"]
    + [f"warnings/{era}/entry" for era in EPOCHS]
    + ["streams/Dst", "evening/D5", "outlook/peak", "combine/Kp5"]
)


def require(ok, what):
    if not ok:
        raise ValueError(what)


def stamp(t):
    return t.isoformat() + "Z"


def dt(s):
    t = datetime.fromisoformat(s[:-1])
    require(stamp(t) == s, "Time format")
    return t


def records(path):
    with path.open("r", encoding="utf8", newline="") as f:
        return list(csv.DictReader(f, strict=True))


def registered(task):
    path = BENCH / "origins" / (BASE[task] + "-grid.csv")
    arcs = []
    if task in ("psp", "solo"):
        for r in records(ROOT / "experiments/revision/orbits.csv"):
            if r["task"] == task:
                arcs.append((dt(r["start_utc"]), dt(r["end_utc"])))
    previous = None
    for row in records(path):
        t = dt(row["issue_utc"])
        require(not row["prediction"] and (previous is None or previous < t), "Origin ledger")
        previous = t
        require(dt(row["target_utc"]) == t + H * (72 if task == "Wind" else 24), "Core lead")
        if task == "Dst":
            end = datetime(2026, 1, 1)
        elif task in ("psp", "solo"):
            hits = [v for u, v in arcs if u <= t - 25 * H and t < v]
            require(len(hits) == 1, "No unique orbit")
            end = hits[0]
        else:
            end = datetime.max
        for k in LEADS:
            if t + H * (k + 1) <= end:
                yield [stamp(t), stamp(t + H * k), ""], str(k)


def rolling(era, task):
    begin, last = EPOCHS[era]
    stop = datetime(last + 1, 1, 1)
    for y in range(begin, last + 1):
        for k in LEADS:
            t = datetime(y, 1, 1)
            while t < datetime(y + 1, 1, 1):
                u = t + (k - (24 if task == "entry" else 0)) * H
                if u + TARGETS[task][3] * H <= stop:
                    yield [stamp(t), stamp(u), str(k), ""], str(k)
                t += 3 * H


def warnings(era):
    first, last = EPOCHS[era]
    for k in LEADS:
        for split, start, stop in (
            ("validation", datetime(first, 1, 3), datetime(first, 12, 5) - 25 * H),
            ("test", datetime(first + 1, 1, 1), datetime(last + 1, 1, 1) - 23 * H),
        ):
            while start < stop:
                t = start + (24 - k) * H
                yield (
                    [split, str(k), stamp(t), stamp(start), stamp(start + 24 * H), ""],
                    split + "/" + str(k),
                )
                start += 3 * H


def bulletins(era, task):
    start, end = (
        (datetime(2023, 1, 1), datetime(2026, 1, 1))
        if era == "2023-25"
        else (datetime(2026, 1, 1), datetime(2026, 10, 1))
    )
    day = start
    while day < end:
        for h in range(0, 24, TARGETS[task][3]):
            for j in range(4):
                slot = day - timedelta(days=2 - j // 2) + timedelta(hours=12 * (j % 2), minutes=30)
                yield [stamp(slot), stamp(day + h * H), "", ""], str(j)
        day += 24 * H


def dispatch():
    d = datetime(2010, 1, 3)
    while d < datetime(2026, 10, 1):
        for days in [3, 2, 1]:
            yield [str((d - days * 24 * H).date()), str(d.date()), "", ""], str(days)
        d += 24 * H


def paired():
    t = datetime(2022, 12, 30, 0, 30)
    while t < datetime(2026, 9, 30):
        yield [stamp(t)] + [""] * 19, str(t.hour)
        t += 12 * H


def events():
    for task in ("D4", "D5"):
        for period, a, b in [
            ("2025", datetime(2025, 2, 3), datetime(2026, 1, 1)),
            ("2026", datetime(2026, 1, 1), datetime(2026, 10, 1)),
        ]:
            for clock, minutes in (("modified_5", 5), ("header", 0)):
                for j in range(4):
                    d = a
                    while d < b:
                        s = d - timedelta(hours=48 - 12 * j, minutes=-30)
                        for h in range(0, 24, TARGETS[task][3]):
                            yield (
                                [
                                    task,
                                    period,
                                    clock,
                                    str(j),
                                    stamp(s),
                                    stamp(s + timedelta(minutes=minutes)),
                                    stamp(d + h * H),
                                    "",
                                ],
                                task + "/" + period,
                            )
                        d += 24 * H


def evening():
    d = datetime(2013, 1, 1)
    while d < datetime(2026, 10, 1):
        for k in (72, 48, 24):
            cutoff = d + (24 - k) * H
            yield [stamp(cutoff), stamp(d), str(k), "", "", ""], str(k)
        d += 24 * H


def outlook():
    d = datetime(2023, 1, 1)
    while d < datetime(2026, 10, 1):
        for k in (72, 48, 24):
            yield [stamp(d - k * H), stamp(d), str(k), "", "", "", ""], str(k)
        d += 24 * H


def combine():
    for year, begin, end in (
        (2025, datetime(2025, 2, 1), datetime(2026, 1, 1)),
        (2026, datetime(2026, 1, 1), datetime(2026, 10, 1)),
    ):
        for h in LEADS:
            for i in range(0, (end - begin).days * 24 - h, 3):
                for clock in ("header", "modified", "wmo"):
                    yield (
                        [stamp(begin + i * H), stamp(begin + (i + h) * H), str(h), clock, ""],
                        f"{year}/{h}/{clock}",
                    )


def streams():
    for h in LEADS:
        for p, begin, stop in [
            ("test_a", datetime(2001, 6, 1), datetime(2004, 5, 1)),
            ("test_b", datetime(2011, 1, 1), datetime(2013, 6, 1)),
            ("test_c", datetime(2019, 6, 1), datetime(2020, 11, 1)),
        ]:
            t = begin + 27 * H
            while t + (h + 1) * H + timedelta(seconds=30) <= stop:
                yield [p, str(h), stamp(t), stamp(t + h * H), "", ""], p + "/" + str(h)
                t += 3 * H


def describe(key, out=None):
    parts = key.split("/")
    track, task = parts[0], parts[-1]
    ds, target, units, width, metric = TARGETS[task]
    item = dict(
        dataset=ds, task=task, target=target, units=units, target_width_h=width, metric=metric
    )
    if track == "registered":
        iterator = registered(task)
        header = ["issue_utc", "target_utc", "prediction"]
        item.update(
            protocol="experiments/revision/protocol.md",
            scorer="experiments/revision/submit.py",
            lead_to="target start",
        )
    elif track == "rolling":
        iterator = rolling(parts[1], task)
        header = ["issue_utc", "target_utc", "lead", "prediction"]
        item.update(
            protocol="experiments/epochs/protocol.md",
            scorer="experiments/epochs/submit.py",
            lead_to="target end (exclusive)" if task == "entry" else "target start",
        )
    elif track == "combine":
        iterator = combine()
        header = "issue_utc target_utc lead clock probability".split()
        item.update(
            protocol="experiments/replication/README.md",
            scorer="experiments/replication/task.py",
            lead_to="target start",
            leads_h=[24, 48, 72],
            abstention="complete ordered probabilities required",
            calibration_fitted_by_utc="2025-02-01T00:00:00Z",
        )
    elif track == "outlook":
        iterator = outlook()
        header = (
            "origin_utc target_utc start_h latest_input_utc posted_utc edition_id peak_kp".split()
        )
        item.update(
            protocol="experiments/outlook/protocol.md",
            scorer="experiments/outlook/submit.py",
            lead_to="target start",
            leads_h=[72, 48, 24],
            deadlines=["at or before origin UTC"],
            abstention="omit row. Eligible older prediction for the same date, else Kp 3",
        )
    elif track == "evening":
        iterator = evening()
        header = "origin_utc target_utc end_h latest_input_utc posted_utc probability".split()
        item.update(
            protocol="experiments/evening/design.md",
            scorer="experiments/evening/submit.py",
            lead_to="target end (exclusive)",
            leads_h=[72, 48, 24],
            deadlines=["strictly before origin UTC"],
            default_product="DAYPRE",
            abstention="omit row. Eligible older prediction for the same date, else 0.05",
        )
    elif track == "streams":
        iterator = streams()
        header = "segment lead issue_utc target_utc M45 O".split()
        item.update(
            protocol="experiments/streams/protocol.md",
            scorer="experiments/streams/submit.py",
            lead_to="Dst hour key (observations begin about 30 seconds later)",
            feeds={
                "M45": "MagNet RTSW with at least 45 jointly finite minutes per hour",
                "O": "OMNI2, complete four-field hours",
            },
            abstention="complete ordered numerical predictions for both feeds required, scorer imposes the gate",
            fitted_by_utc="2001-06-01T00:00:00Z",
        )
    elif track == "warnings":
        iterator = warnings(parts[1])
        header = "partition end_h issue_utc start_utc end_utc probability".split()
        item.update(
            protocol="experiments/entry/protocol.md",
            scorer="experiments/entry/alerts.py",
            lead_to="target end (exclusive)",
            metric=["window Brier", "fraction of entries warned >=6 h ahead", "false alarms"],
            abstention="complete ordered probabilities required",
            threshold="first year, validation negatives, strict exceedance, maximum 5% FPR",
            cooldown_h=[0, 24],
        )
    elif track == "dispatch":
        iterator = dispatch()
        header = ["nominal", "target", "issued_utc", "prediction"]
        item.update(
            protocol="experiments/dispatch/protocol.md",
            scorer="experiments/dispatch/submit.py",
            lead_to="target end at 00 UTC cut, 15 min longer at 23:45",
            deadlines=["<=23:45:00", "<00:00:00 next day"],
            leads_h=[72, 48, 24],
            key_dates="UTC dates",
        )
    elif task == "paired":
        iterator = paired()
        header = ["scheduled_utc", "issued_utc"] + [
            f"day{d}_{suffix}"
            for d in (1, 2)
            for suffix in [f"kp_h{h:02d}" for h in range(0, 24, 3)] + ["x1_probability"]
        ]
        item.update(
            protocol="experiments/kp/shared.md",
            scorer="reproduce/paired_bulletins.py",
            lead_to="first and second UTC day after scheduled date",
            default_clock="header",
            cells=49284,
            abstention="blank cells or omit file",
        )
    elif track == "learning":
        iterator = events()
        header = "task period clock cycle scheduled_utc decision_utc target_utc probability".split()
        item.update(
            protocol="experiments/learning/protocol.md",
            scorer="experiments/learning/offline.py",
            lead_to="target start, add within-day Kp bin offset",
            abstention="complete ordered probabilities required",
            fitted_by_utc="2025-02-01T00:00:00Z",
        )
    else:
        iterator = bulletins(parts[1], task)
        header = ["scheduled_utc", "target_utc", "issued_utc", "prediction"]
        item.update(
            protocol="experiments/" + ("kp" if task == "D4" else "flare") + "/protocol.md",
            scorer="reproduce/bulletins.py",
            cycles_to_utc_midnight_h=[47.5, 35.5, 23.5, 11.5],
            lead_to="target start, add within-day bin offset",
            default_clock="header" if task == "D4" else "wmo_5",
        )
    buf = io.StringIO(newline="")
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(header)
    counts = {}
    first = {}
    last = {}
    for row, k in iterator:
        counts[k] = counts.get(k, 0) + 1
        endpoints = (
            [row[4], row[6]]
            if track == "learning"
            else row[2:4]
            if track in ("warnings", "streams")
            else [row[0], None]
            if task == "paired"
            else row[:2]
        )
        first.setdefault(k, endpoints)
        last[k] = endpoints
        w.writerow(row)
    b = buf.getvalue().encode()
    item.update(
        columns=header,
        rows=sum(counts.values()),
        strata="segment/lead hours"
        if track == "streams"
        else "partition/end lead hours"
        if track == "warnings"
        else {
            "paired": "scheduled hour",
            "events": "task/period",
            "Kp5": "period/lead hours/clock",
            "Ap": "days to target end at midnight",
        }.get(task, "cycle" if track == "bulletins" else "lead hours"),
        counts=counts,
        first_issue_and_target=first,
        last_issue_and_target=last,
        template_sha256=sha256(b).hexdigest(),
    )
    if out:
        with out.open("xb") as f:
            f.write(b)
    return item


def catalog():
    return dict(
        version="updates-1",
        clock="UTC",
        target_utc="interval start",
        abstention="omit the row unless specified for this task",
        scope="Historical rosters. Dst calendars including the paired streams overlap. Warning templates add first-year validation and subset the rolling entries. Paired, evening, daily maximum, combined and learning views share D4 or D5 target days. Do not sum as independent observations.",
        tasks={k: describe(k) for k in IDS},
    )


def public():
    obj = json.loads(MANIFEST.read_bytes())
    require(list(obj["tasks"]) == IDS, "Unknown task catalog")
    return obj


def main(a):
    if a.export:
        with a.export.open("x", encoding="utf8", newline="\n") as f:
            json.dump(catalog(), f, indent=2)
            f.write("\n")
        return
    obj = public()
    if a.template:
        require(a.out is not None, "Supply a fresh --out file")
        row = describe(a.template)
        require(row == obj["tasks"][a.template], "Template changed")
        describe(a.template, a.out)
        print(row["rows"], "rows", row["template_sha256"])
    elif a.check:
        require(obj == catalog(), "Task catalog disagrees with reconstructed schedules")
        print("All", len(IDS), "templates match the release catalog")
    else:
        for name, item in obj["tasks"].items():
            print(f"{name:27} {item['rows']:>7,}  {item['units']:<13} {item['target']}")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    c = p.add_mutually_exclusive_group()
    c.add_argument("--list", action="store_true")
    c.add_argument("--template", choices=IDS)
    c.add_argument("--check", action="store_true")
    c.add_argument("--export", type=Path, help="Rebuild the machine-readable catalog in a new file")
    p.add_argument("--out", type=Path)
    try:
        main(p.parse_args())
    except (OSError, ValueError, csv.Error) as err:
        print(err, file=sys.stderr)
        sys.exit(2)
