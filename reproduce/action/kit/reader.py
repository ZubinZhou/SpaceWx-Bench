"""Build the offline guide from the numerical study. No remote content or analytics."""

from hashlib import sha256
from pathlib import Path
from base64 import b64encode
from collections import defaultdict
from decimal import Decimal
import json
import re
from evidence import table, one
from quick import PAIRS, need

HERE = Path(__file__).resolve().parent
CLOCKS = ("recent", "earlier", "printed")
TARGETS = ("Dst", "Kp", "entry", "occupancy")
NAMES = (
    "History → history plus forecast",
    "Offset → offset plus forecast",
    "Reading → forecast",
    "Reading → midpoint",
    "Reading → history plus forecast",
    "Reading → offset plus forecast",
    "Reading → direction rule",
)


def tick(x):
    return int(Decimal(x).scaleb(9))


def content(data, info):
    pools = defaultdict(list)
    for r in table(data, "month"):
        group = pools[r["clock"], r["change"]]
        need(int(r["k"]) == len(group), "Budget sequence")
        group.append([tick(r[n]) for n in ("linked", "anonymous")])
    links = table(data, "links")
    charts = []
    for clock in CLOCKS:
        row = []
        for name in PAIRS:
            records = pools[clock, name]
            report = one(links, clock=clock, change=name, group="month")
            counts = [int(report[k]) for k in ("given_erase", "anonymous_erase")]
            need(len(records) == int(report["files"]) + 1, "Guide population")
            need(
                counts == [next(j for j, q in enumerate(records) if q[i] <= 0) for i in range(2)],
                "Rounding would change the sign",
            )
            row.append(dict(values=records, first=counts))
        charts.append(row)
    choices = table(data, "d2-years")
    costs = []
    for j, target in enumerate(TARGETS):
        entries = []
        for year in range(1981, 2026):
            r = one(choices, year=year, target=target, menu="all", old=48, new=24)
            record = {
                k: [r["pick_" + k], round(float(r[k]) * (1000 if j >= 2 else 1), 5)]
                for k in ("scheduled", "complete")
            }
            entries.append(record)
        costs.append(dict(years=entries, totals=info["selection"]["future"][target]))
    evidence = table(data, "third")
    sites = []
    for name in ("iem", "ncei", "matched_only", "also_modified"):
        a, b = (one(evidence, task=k, source=name) for k in ("D4", "D5"))
        sites.append(
            dict(
                adopt=int(a["newest"]),
                kp=float(a["gain"]),
                flare=float(b["gain"]),
                slots=int(a["different_slot"]),
                profile=int(a["different_prediction"]),
                probability=int(b["different_prediction"]),
            )
        )
    return dict(names=NAMES, charts=charts, costs=costs, sites=sites)


def render(data, info):
    template = (HERE / "reader.html.in").read_text(encoding="utf8")
    encoded = json.dumps(content(data, info), separators=(",", ":"), ensure_ascii=True)
    need("<" not in encoded and template.count("%%JSON%%") == 1, "Inline payload")
    text = template.replace("%%JSON%%", encoded)
    for tag, field in (("script", "%%SCRIPT%%"), ("style", "%%STYLE%%")):
        parts = re.findall("<" + tag + ">(.*?)</" + tag + ">", text, flags=re.S)
        need(len(parts) == 1 and text.count(field) == 1, "Inline policy")
        digest = b64encode(sha256(parts[0].encode()).digest()).decode()
        text = text.replace(field, "sha256-" + digest)
    return text.encode("utf8")
