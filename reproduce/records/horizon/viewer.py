"""Compile the offline reviewer page from verified cells and boundary certificates."""

import base64
import hashlib
import json
import re
from protocol import HERE, RATES, csv_in, require


def body(data):
    weights = json.loads(data["guide/regions.json"])
    witnesses = csv_in(data["solar/witnesses.csv"])
    lookup = {
        (r["panel"], r["scope"], r["contract"], r["percent"]): r
        for r in witnesses
        if r["critical"] == "1" and r["rule"] == "direction" and r["reference"] == "x"
    }
    require(len(lookup) == 16, "mixed cells")
    doc = {}
    for series in weights:
        p, s, c = series["panel"], series["scope"], series["contract"]
        ledger = doc.setdefault(p, {}).setdefault(
            s, dict(days=series["dates"], hours=series["leads"], n=series["uses"])
        )
        require(ledger["days"] == series["dates"], "same exposure")
        compact = []
        for pct in RATES:
            raw = series["cells"][str(pct)]
            v = lookup.pop((p, s, c, str(pct)), None)
            constraints = [
                [
                    r["totals"],
                    r["lost"] if len(r["lost"]) < len(ledger["days"]) else "all",
                ]
                for r in raw["cuts"]
            ]
            mode = "mixed" if v else "all" if raw["polygon"] else "none"
            require((mode == "all") == (not constraints), "simplex")
            compact.append(
                dict(
                    k=raw["k"],
                    vertices=raw["polygon"],
                    cuts=constraints,
                    state=mode,
                    boundary=v["final_exact"] if v else None,
                    critical=int(v["lead"]) if v else None,
                )
            )
        ledger[c] = compact
    require(not lookup, "all boundaries")
    return doc


def render(data):
    payload = json.dumps(body(data), separators=(",", ":"), sort_keys=True)
    require("<" not in payload, "viewer payload")
    template = (HERE / "preferences.html.in").read_text(encoding="utf8")
    page = template.replace("@@PAYLOAD@@", payload)
    for tag in ("style", "script"):
        (raw,) = re.findall("<" + tag + ">(.*?)</" + tag + ">", page, re.S)
        key = base64.b64encode(hashlib.sha256(raw.encode()).digest()).decode()
        page = page.replace("@@" + tag.upper() + "@@", key)
    return page.encode()
