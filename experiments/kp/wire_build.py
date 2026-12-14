"""Parse, date-check and freeze DAYTDF messages without reading any verifying values."""

from collections import Counter, defaultdict
from datetime import datetime, timezone, timedelta
from hashlib import sha256
from pathlib import Path
from zipfile import ZipFile
import argparse
import csv
import json
import re

from fetch import STOP
from build import require, digest, iso, slot, bulletin, MONTHS, day_label
from wire_fetch import DESIGN, DATES, roster

HERE = Path(__file__).resolve().parent
NOTES = "6b5899f979c7cceeb58122bb3cafa052a3086fe986014ebd384e37bec22181d2"
VALUES = [f"day{d}_h{j:02d}" for d in (1, 2) for j in range(0, 24, 3)]
FIELDS = ["member", "sha256", "wmo_utc", "issued_utc", "scheduled_utc", "state"] + VALUES


def parse(member, data):
    require(re.fullmatch(r"DAYTDF_\d{12}\.txt", member), "Message ID")
    wmo = slot(member[7:19])
    lines = [
        " ".join(x.split()) for x in data.decode("ascii").lstrip("\x01").splitlines() if x.strip()
    ]
    require(
        wmo < STOP
        and len(lines) > 15
        and lines[1:4]
        == ["FXXX10 KWNP " + wmo.strftime("%d%H%M"), "DAYTDF", ":Product: 3-Day Forecast"],
        "Invalid heading for " + member,
    )
    mark = lines[4].split()
    require(
        len(mark) == 6
        and mark[0] == ":Issued:"
        and mark[-1] == "UTC"
        and re.fullmatch(r"\d{4}", mark[4]),
        "Invalid issue",
    )
    head = datetime(
        int(mark[1]),
        MONTHS.index(mark[2]) + 1,
        int(mark[3]),
        int(mark[4][:2]),
        int(mark[4][2:]),
        tzinfo=timezone.utc,
    )
    require(head <= wmo < STOP, "Invalid time order")
    rec = dict(
        member=member, sha256=sha256(data).hexdigest(), wmo_utc=iso(wmo), issued_utc=iso(head)
    )
    possible = [head.replace(hour=h, minute=30) for h in (0, 12)]
    possible = [t for t in possible if abs(head - t) < timedelta(hours=6)]
    if len(possible) != 1:
        return dict(**rec, state="ambiguous_clock")
    t = possible[0]
    if wmo.date() != head.date() or not DATES[0][0] <= t.date().isoformat() <= DATES[-1][1]:
        return dict(**rec, state="ambiguous_date")
    labels = " ".join(day_label(head.date() + timedelta(days=j)) for j in range(3))
    rows = [i for i, x in enumerate(lines) if x.startswith("NOAA Kp index breakdown")]
    require(len(rows) == 1, "Missing breakdown")
    if lines[rows[0] + 1] != labels:
        return dict(**rec, state="matrix_date_conflict")
    issued, values = bulletin(t.strftime("%Y%m%d%H%M"), data)
    require(issued == head, "Header mismatch")
    fields = [v for day in sorted(values) for v in values[day]]
    return dict(**rec, scheduled_utc=iso(t), **dict(zip(VALUES, fields, strict=True)))


def choose(rows):
    buckets = defaultdict(list)
    for item in rows:
        if "state" not in item:
            buckets[item["scheduled_utc"]].append(item)
    key = lambda item: (item["issued_utc"],) + tuple(item[k] for k in VALUES)
    for group in buckets.values():
        group.sort(key=lambda v: (v["wmo_utc"], v["sha256"]))
        first = group[0]
        ambiguous = len({key(i) for i in group if i["wmo_utc"] == first["wmo_utc"]}) > 1
        for i, r in enumerate(group):
            if ambiguous:
                r["state"] = "simultaneous_conflict"
            elif i == 0:
                r["state"] = "chosen"
            else:
                r["state"] = "repeat" if key(r) == key(first) else "revision"


def run(source, out):
    require(
        digest(HERE / "wire.md") == DESIGN and digest(HERE / "wire_notes.md") == NOTES, "Design"
    )
    lock = json.loads((HERE / "wire_sources.json").read_bytes())
    result = []
    for a, b in DATES:
        name = a + "-" + b + ".zip"
        with ZipFile(source / name) as z:
            require(roster(z) == lock[name], "Product inventory")
            for member in z.infolist():
                rec = parse(member.filename, z.read(member))
                require(a <= rec["wmo_utc"][:10] <= b, "Out of range")
                result.append(rec)
    choose(result)
    result.sort(key=lambda v: (v["wmo_utc"], v["sha256"]))
    with out.open("x", encoding="utf8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=FIELDS, lineterminator="\n")
        writer.writeheader()
        writer.writerows(result)
    print(digest(out), len(result), Counter(x["state"] for x in result))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("source", type=Path)
    p.add_argument("out", type=Path)
    a = p.parse_args()
    run(a.source, a.out)
