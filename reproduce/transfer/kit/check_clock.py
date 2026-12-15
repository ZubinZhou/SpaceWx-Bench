"""Optional check against the archived SIDC texts and the first TAP response.

Run after the transfer raw-source reconstruction. It uses the source directory
and the output directory created by clock.py. Use CPython 3.11. Source hashes
are bound by the transfer study. No forecast score or verification series is used.
"""

import argparse
import csv
import json
import sqlite3
from collections import defaultdict
from datetime import datetime, timedelta
from decimal import Decimal
from hashlib import sha256
from pathlib import Path

TAP = "34b3ac60594d27b7696aeb26166651fb1c5eac9ea6d1215c98ef6d2198d76b18"
ONE = timedelta(days=1)


def need(v):
    if not v:
        raise ValueError("Unexpected archive or clock result")


def instant(jd):
    # Integer seconds, with a Julian reference independent of the main parser.
    ticks = round((Decimal(jd) - Decimal("2451544.5")) * 86400)
    return datetime(2000, 1, 1) + timedelta(seconds=ticks)


def convert(x):
    return x.hour * 3600 + x.minute * 60 + x.second


def table(file):
    need(sha256(file.read_bytes()).hexdigest() == TAP)
    groups = defaultdict(list)
    with file.open(encoding="utf-8", newline="") as fp:
        for r in csv.DictReader(fp):
            day = instant(r["forecast_date"]).date()
            target = instant(r["start_time"]).date()
            issue = instant(r["issue_time"])
            groups[day].append((target, int(Decimal(r["f107_flux"])), issue))
    need(len(groups) == 9208 and all(len(v) == 3 for v in groups.values()))
    return groups


def printed(data):
    lines = data.decode("latin1").splitlines()
    t = datetime.strptime(" ".join(lines[0].split()[:4]), "%Y %b %d %H%M")
    d = t.date()
    fields = []
    headers = []
    values = []
    day = None
    for row in lines:
        h = row.upper().strip()
        if h.startswith("SIDC SOLAR BULLETIN "):
            # strptime accepts "12UT" as 01:02, but the protocol needs HHMM.
            clock = h.split()[-1]
            if len(clock) != 6 or not clock[:4].isdigit() or not clock.endswith("UT"):
                return None
            try:
                headers.append(datetime.strptime(h[20:].strip(), "%d %b %Y, %H%MUT"))
            except ValueError:
                return None
        if h.startswith("PREDICTIONS FOR "):
            k, _, v = h[16:].partition("10CM FLUX:")
            fields.append((datetime.strptime(k.strip(), "%d %b %Y").date(), int(v.split("/")[0])))
        if h.startswith("SOLAR INDICES FOR "):
            try:
                day = datetime.strptime(h[18:].strip(), "%d %b %Y").date()
            except ValueError:
                day = None
        if h.startswith("10CM SOLAR FLUX") and day == d - ONE:
            s = h.split(":")[-1].strip()
            values.append(int(s) if s.isdecimal() else 0)
    if not headers or any(h.date() != d for h in headers):
        return None
    if len(fields) != 3 * len(headers) or len(set(fields)) != 3:
        return None
    if len(set(values)) != 1 or not 0 < values[0] < 999:
        return None
    if sorted(set(k for k, v in fields)) != [d, d + ONE, d + 2 * ONE]:
        return None
    return d, set(fields), convert(max(headers + [t]).replace(second=59))


def main(src, report):
    tap = table(src / "pre/sidc_202609.csv")
    con = sqlite3.connect(":memory:")
    con.execute("create table pairs(day text, text_sec integer, tab_sec integer)")
    seen = ready = match = 0
    for path in sorted((src / "sidc").glob("*.txt")):
        for data in path.read_bytes().split(b":Issued: ")[1:]:
            seen += 1
            rec = printed(data)
            if rec is None:
                continue
            ready += 1
            d, f, p = rec
            times = {v for k, x, v in tap[d]}
            if f != {(k, x) for k, x, v in tap[d]} or len(times) != 1:
                continue
            stamp = times.pop()
            need(stamp.date() == d)
            con.execute("insert into pairs values(?,?,?)", (str(d), p, convert(stamp)))
            match += 1
    need((seen, ready, match) == (9212, 8956, 8952))
    con.execute(
        "create view days as select day,min(text_sec) as a, min(tab_sec) as b from pairs group by day having min(tab_sec)=max(tab_sec)"
    )
    checks = json.loads((report / "coverage.json").read_bytes())
    out = report / "clocks.csv"
    need(sha256(out.read_bytes()).hexdigest() == checks["sha256"])
    matched = {}
    for tag, window in checks["windows"].items():
        limits = (window["from"], window["through"])
        got = con.execute(
            "select count(*), sum(b=45000), sum(b/60=a/60), sum(b/60<a/60), sum(b/60>a/60) from days where day between ? and ?",
            limits,
        ).fetchone()
        need(
            got
            == tuple(
                window[k]
                for k in (
                    "matched_days",
                    "table_exact_1230",
                    "same_minute",
                    "table_earlier_minute",
                    "table_later_minute",
                )
            )
        )
        matched[tag] = got[0]
    with out.open(encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    need(len(rows) == 32 and len(set(tuple(list(r.values())[:4]) for r in rows)) == 32)
    for row in rows:
        key = row["panel"] + "_" + row["window"]
        q = checks["windows"][key]
        cutoff = convert(datetime.strptime(row["deadline"], "%H:%M:%S"))
        rounded = int(row["table"] == "minute_end")
        got = con.execute(
            """select sum(t and w),sum(t and not w),sum(w and not t),sum(not t and not w)
        from (select a<=? as t, (case when ? then 60*(b/60)+59 else b end)<=? as w
        from days where day between ? and ?)""",
            (cutoff, rounded, cutoff, q["from"], q["through"]),
        ).fetchone()
        need(
            sum(got) == matched[key]
            and got == tuple(int(row[k]) for k in ("both", "text_only", "table_only", "neither"))
        )
    con.close()
    print(
        json.dumps(
            dict(
                records=seen,
                ready=ready,
                matched=match,
                days=matched,
                cells=4 * len(rows),
                status="verified",
            ),
            sort_keys=True,
        )
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("source", type=Path)
    p.add_argument("report", type=Path)
    args = p.parse_args()
    main(args.source, args.report)
