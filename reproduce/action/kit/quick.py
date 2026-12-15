"""Follow the 981 files in the paper without importing code from the archives.

CPython 3.11, standard library. Inputs are six ledgers from the small study.
All sorting, matching and worst-case decisions use integer units of 1e-10 sfu.
The score of a scheduled miss still counts towards the denominator.
"""

from collections import defaultdict, Counter
from datetime import timedelta, datetime
from decimal import Decimal
from hashlib import sha256
from itertools import accumulate
from pathlib import Path
from zipfile import ZipFile
import csv
import io
import json

ZIP = "SpaceWx-Bench-Action.zip"
PIN = "846429f87401ee426e7317f982f60a867740eff4cf53bad4551154e3f58176d0"
UNIT = 10**10
LEADS = (21, 45, 69)
PAIRS = (
    "H-to-H_plus",
    "G-to-G_plus",
    "x-to-f",
    "x-to-half",
    "x-to-H_plus",
    "x-to-G_plus",
    "x-to-direction",
)
PRIMARY = PAIRS[0]
parse_time = datetime.fromisoformat


def need(valid, message):
    if not valid:
        raise ValueError(message)


def units(text):
    y = Decimal(text) * UNIT
    need(int(y) == y and y.is_finite(), "Precision")
    return int(y)


def toy():
    tables = [((3, -1), (-1, 3)), ((3, 3), (-1, -1))]
    need([sorted(c) for c in zip(*tables[0])] == [sorted(c) for c in zip(*tables[1])], "Columns")
    return [
        min(sum(sum(row) for j, row in enumerate(grid) if j != i) / 4 for i in (-1, 0, 1))
        for grid in tables
    ]


def inputs(archive):
    raw = archive.read_bytes()
    need(sha256(raw).hexdigest() == PIN, "Wrong study edition")
    with ZipFile(io.BytesIO(raw)) as dist:
        bio = io.BytesIO(dist.read("data/inputs.zip"))
    with ZipFile(bio) as study:

        def read(key):
            with io.TextIOWrapper(study.open(key + ".csv"), encoding="utf8", newline="") as f:
                return list(csv.DictReader(f))

        return tuple(
            read(x) for x in ("documents", "report", "values", "predictions", "translated", "daily")
        )


def ledger(archive):
    docs, status, fields, issued, offset, verify = inputs(archive)
    inventory = {
        row["doc"]: row for row in docs if row["kind"] == "RSGA" and row["status"] == "ready"
    }
    issues = {}
    for r in status:
        if r["status"] != "ready" or r["doc"] not in inventory:
            continue
        meta = inventory[r["doc"]]
        # End of the whole printed minute, then require the retained archive stamp too.
        release = max(
            parse_time(meta["issued_utc"]).replace(second=59), parse_time(meta["archive_utc"])
        )
        day = meta["origin"]
        need(release == parse_time(meta["eligible_utc"]) == parse_time(r["release"]), "Clock")
        need(day == r["date"] and day not in issues and int(r["flux"]) > 0, "Observation")
        issues[day] = (release, units(r["flux"]), r["doc"])
    need(len(issues) == 1363, "Report inventory")
    by_issue = {}
    for r in fields:
        if r["doc"] in inventory and int(r["flux"] or 0) > 0:
            key = (r["doc"], r["date"])
            need(key not in by_issue, "Forecast version")
            by_issue[key] = units(r["flux"])

    def key(r):
        return r["decision_utc"], int(r["lead"]), r["target_utc"]

    more = {key(r): r for r in offset}
    prepared = {}
    for r in issued:
        cut, lead, target = key(r)
        query = parse_time(cut)
        need(query.strftime("%H:%M:%S") == "23:00:00" and target.endswith("T20:00:00Z"), "Grid")
        need(lead in LEADS and query + timedelta(hours=lead) == parse_time(target), "Lead")
        day = cut[:10]
        past = {}
        for lag in range(8):
            date = (query - timedelta(days=lag)).date().isoformat()
            item = issues.get(date)
            if item and item[0] <= query:
                past[lag] = item
        fallback = next((past[i][1] for i in range(1, 8) if i in past), 100 * UNIT)
        current = past.get(0)
        adopted = current and by_issue.get((current[2], target[:10]))
        doc, slack = "", None
        if adopted:
            stamp, reading, doc = current
            slack = int((query - stamp).total_seconds())
            need(0 <= slack < 3542, "Current exposure")
        else:
            reading = adopted = fallback
        rec = r | more.pop(key(r))
        preds = {k: units(rec[k]) for k in ("x", "f", "H", "H_plus", "G", "G_plus", "half")}
        need((reading, adopted) == (preds["x"], preds["f"]), "Unexpected issue or fallback")
        need(reading + adopted == 2 * preds["half"], "Midpoint")
        lag = (lead + 3) // 24
        delta = reading - past[lag][1] if lag in past else 0
        sign = (adopted - reading) * delta
        preds["direction"] = reading if sign < 0 else adopted if sign > 0 else preds["half"]
        need(doc or set(preds.values()) == {fallback}, "No common fallback")
        need(key(r) not in prepared, "Repeated key")
        prepared[key(r)] = doc, slack, preds, fallback
    need(not more and len(prepared) == 3012, "Scheduled panel")
    # Only now join the later verifying observations.
    y = {
        r["date"]: units(r["flux"])
        for r in verify
        if r["primary"] == "1" and "2024-01-01" <= r["date"] <= "2026-09-30"
    }
    need(len(y) == 1004, "Verification calendar")
    need(
        Counter((dt[:10], h) for cut, h, dt in prepared)
        == Counter((day, h) for day in y for h in LEADS),
        "Target by lead coverage",
    )
    scores = {name: defaultdict(dict) for name in PAIRS}
    example, errors, schedule, exposed = {}, defaultdict(int), {}, {}
    for (cut, h, t), (doc, slack, p, fallback) in sorted(prepared.items()):
        label, d = y[t[:10]], cut[:10]
        need(schedule.setdefault(d, doc) == doc, "Mixed versions")
        if doc:
            exposed[doc] = slack
        for method, val in p.items():
            errors[method, h] += abs(val - label)
        for name in PAIRS:
            a, b = name.split("-to-")
            diff = abs(p[a] - label) - abs(p[b] - label)
            need(doc or not diff, "Failure is consequential without a document")
            if doc:
                scores[name][d][h] = diff
        if d == "2024-01-01":
            example[str(h)] = [
                x / UNIT
                for x in (
                    p["x"],
                    p["f"],
                    p["H"],
                    p["H_plus"],
                    label,
                    scores[PRIMARY][d][h],
                    fallback,
                )
            ]
    need(len(exposed) == 985 and len(schedule) == 1006, "Roster")
    need(sum(v < 3541 for v in exposed.values()) == 9, "Boundary")
    return (
        scores,
        example,
        {k: [round(errors[k, h] / (UNIT * len(y)), 9) for h in LEADS] for k in p},
    )


def prefixes(values):
    return list(accumulate(sorted((max(0, x) for x in values), reverse=True), initial=0))


def limits(v):
    return next((i for i, x in enumerate(v) if x <= 0), None)


def curves(rows, full=True):
    if not full:
        rows = {d: r for d, r in rows.items() if set(r) == set(LEADS)}
    total = sum(sum(v.values()) for v in rows.values())
    actual = prefixes([sum(v.values()) for v in rows.values()])
    if full:
        alternative = prefixes(sum(max(0, x) for x in v.values()) for v in rows.values())
    else:
        groups = defaultdict(list)
        for d, v in rows.items():
            groups[d[:7]].append(v)
        # A common rank within a month loses exactly one member from each lead.
        ranked = (
            sum(line)
            for g in groups.values()
            for line in zip(*(sorted(r[h] for r in g) for h in LEADS), strict=True)
        )
        alternative = prefixes(ranked)
    separate = [
        sum(amounts)
        for amounts in zip(
            *(prefixes(r.get(h, 0) for r in rows.values()) for h in LEADS), strict=True
        )
    ]
    need(
        all(a <= b <= c for a, b, c in zip(actual, alternative, separate, strict=True)), "Ordering"
    )
    return [[total - x for x in values] for values in [actual, alternative, separate]]


def report(scores):
    result = {}
    for name in PAIRS:
        rows = scores[name]
        need((len(rows), sum(len(r) == 3 for r in rows.values())) == (985, 981), "Edges")
        total, month = curves(rows), curves(rows, False)
        k = 120 if name == "x-to-direction" else 200
        result[name] = {
            "scheduled_erase": list(map(limits, total)),
            "complete_erase": list(map(limits, month)),
            "gain": round(total[0][0] / (3012 * UNIT), 9),
            "monthly_k": k,
            "complete_means": [round(v[k] / (2943 * UNIT), 9) for v in month],
        }
    return result


def main(archive):
    scores, jan, mae = ledger(archive)
    data = dict(toy=toy(), actual=jan, mae=mae, services=report(scores))
    return data, scores


if __name__ == "__main__":
    here = Path(__file__).resolve().parent
    result, _ = main(here / ZIP)
    print("Figure 1, worst mean with one miss:", *result["toy"])
    print("1 January 2024: reading, forecast, history, updated, verified, gain, backup")
    for h, v in result["actual"].items():
        print(h, v)
    print("3,012 uses: whole, selective, separate. 2,943 uses: linked, anonymous, separate.")
    print("Monthly means apply to the 981 complete files only.")
    print(json.dumps(result["services"], indent=2))
