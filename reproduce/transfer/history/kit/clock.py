"""Which Belgian issues pass a deadline if an archive gives a different time?

Use CPython 3.11. Give the extracted transfer/inputs.zip and a fresh output directory.
This tool reads no labels, makes no forecasts and evaluates no models.
"""

import argparse
import csv
import io
import json
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta
from hashlib import sha256
from pathlib import Path
from zipfile import ZipFile

EVENTS = "94c07b5ea50e6827ca7e677a5524203828ecd2c5b74711b0a5473811929f607c"
PERIODS = {"B01": ("2001-06-01", "2012-12-31"), "B13": ("2013-01-01", "2026-09-30")}
DEADLINES = ("12:30:00", "12:30:59", "13:00:00", "14:00:00")
CREDIT = (
    "SpaceWx-Bench. Scientific use. SIDC, RWC Belgium, Royal Observatory of Belgium, "
    "https://www.sidc.be/spaceweatherservices/managed/services/applications/archive/ "
    "and https://vo-tap.oma.be/tableinfo/sidc_f107_forecast.epn_core . "
    "Keep the notices in SOURCES.md."
)


def require(test, msg):
    if not test:
        raise ValueError(msg)


def read(path):
    with ZipFile(path) as source:
        require(
            source.namelist().count("events.csv") == 1
            and source.getinfo("events.csv").file_size < 8_000_000,
            "Member",
        )
        data = source.read("events.csv")
    require(sha256(data).hexdigest() == EVENTS, "Expected transfer events")
    return [r for r in csv.DictReader(io.StringIO(data.decode("utf-8"))) if r["group"] == "B"]


def summarize(rows, first, last):
    records = [r for r in rows if first <= r["day"] <= last]
    n = (date.fromisoformat(last) - date.fromisoformat(first)).days + 1
    comparable = defaultdict(list)
    for r in records:
        if r["status"] == "ready" and r["table_check"] == "aligned":
            d = r["day"]
            a, b, tab = [datetime.fromisoformat(r[x]) for x in ("stamp", "second", "table_issue")]
            require(
                a.date() == b.date() == date.fromisoformat(d) and a.second == b.second == 59,
                "Printed date",
            )
            require(all(int(r[x]) > 0 for x in ("x", "f1", "f2", "f3")), "Missing value")
            comparable[d].append((max(a, b), tab))
    pairs = {}
    for d, values in comparable.items():
        table = {v for _, v in values}
        require(len(table) == 1, "Multiple table timestamps")
        pairs[d] = (min(x for x, _ in values), next(iter(table)))
    seen = {r["day"] for r in records}
    ready = {r["day"] for r in records if r["status"] == "ready"}
    summary = {
        "from": first,
        "through": last,
        "days": n,
        "records": len(records),
        "all_multiplicity": dict(
            sorted(Counter(Counter(r["day"] for r in records).values()).items())
        ),
        "by_status": dict(Counter(r["status"] for r in records)),
        "table_among_ready": dict(
            Counter(r["table_check"] for r in records if r["status"] == "ready")
        ),
        "missing_text_days": n - len(seen),
        "no_ready_days": len(seen - ready),
        "no_match_days": len(ready - pairs.keys()),
        "matched_days": len(pairs),
        "matched_multiplicity": dict(sorted(Counter(map(len, comparable.values())).items())),
        "table_different_day": sum(v.date() != x.date() for x, v in pairs.values()),
        "table_exact_1230": sum(
            v.date() == x.date() and v.strftime("%H:%M:%S") == "12:30:00" for x, v in pairs.values()
        ),
        "same_minute": sum(v.replace(second=59) == x for x, v in pairs.values()),
        "table_earlier_minute": sum(v.replace(second=59) < x for x, v in pairs.values()),
        "table_later_minute": sum(v.replace(second=59) > x for x, v in pairs.values()),
    }
    require(
        sum(
            summary[key]
            for key in ("missing_text_days", "no_ready_days", "no_match_days", "matched_days")
        )
        == n,
        "Day accounting",
    )
    comparisons = []
    for ts in DEADLINES:
        for field in ("as_recorded", "minute_end"):
            cell = Counter()
            for d, (a, tab) in pairs.items():
                b = tab if field == "as_recorded" else tab.replace(second=59)
                limit = datetime.fromisoformat(d + "T" + ts + "Z")
                cell[a <= limit, b.date() == a.date() and b <= limit] += 1
            body = dict(
                deadline=ts,
                table=field,
                both=cell[1, 1],
                text_only=cell[1, 0],
                table_only=cell[0, 1],
                neither=cell[0, 0],
            )
            require(sum(cell.values()) == len(pairs), "Clock accounting")
            comparisons.append(body)
    return summary, comparisons


def compute(rows):
    require(len(rows) == 9212, "Unexpected record count")
    windows, results = {}, []
    for p, (a, b) in PERIODS.items():
        end = str(date.fromisoformat(b) - timedelta(days=2))
        for setting, last in [("calendar", b), ("interior", end)]:
            summary, cells = summarize(rows, a, last)
            windows[p + "_" + setting] = summary
            results.extend(dict(panel=p, window=setting, **r) for r in cells)
    require(
        sum(w["records"] for k, w in windows.items() if k.endswith("calendar")) == len(rows),
        "Period accounting",
    )
    return windows, results


def main(src, out):
    counts, items = compute(read(src))
    out.mkdir(parents=True, exist_ok=False)
    with (out / "clocks.csv").open("x", encoding="utf8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(items[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(items)
    receipt = dict(
        credit=CREDIT,
        events=EVENTS,
        windows=counts,
        sha256=sha256((out / "clocks.csv").read_bytes()).hexdigest(),
    )
    payload = (json.dumps(receipt, indent=2, sort_keys=True) + "\n").encode()
    (out / "coverage.json").write_bytes(payload)
    (out / "CREDIT.txt").write_bytes((CREDIT + "\n").encode())
    print("coverage.json", sha256(payload).hexdigest())


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("events", type=Path)
    p.add_argument("out", type=Path)
    args = p.parse_args()
    main(args.events, args.out)
