"""Stress issuance by physically omitting information beyond each historical deadline.

Run after the CPython 3.11 numerical replay. Give the output root containing
transfer/ and report/. Only archived events and the released forecast outputs
are used. This is a retrospective software invariant. It cannot establish when
an archived message reached a user.
"""

import argparse
import hashlib
import json
import sys
from collections import Counter, defaultdict
from datetime import date, timedelta
from itertools import product
from unittest.mock import patch
from pathlib import Path
from zipfile import ZipFile

DAY = timedelta(days=1)
ISSUED = "5a714eaa34943c39c9ac93e7fe942e2b9e6008fb021483b2c64507633bedf69e"


def need(test, msg):
    if not test:
        raise ValueError(msg)


def load(path):
    return json.loads(path.read_bytes())


def time_for(source, screen, d):
    hhmm = {"early": "12:30", "late": "14:00"}.get(screen, "13:00") if source == "B" else "23:00"
    return str(d) + "T" + hhmm + ":00Z"


def run(root):
    model = root / "transfer"
    issued = root / "report/predictions"
    need(
        hashlib.sha256((model / "issued.json").read_bytes()).hexdigest() == ISSUED, "Wrong baseline"
    )
    for k, h in {
        "forecast.py": "b8cdaae11b7b853c01326465ad76d0a355e3a6e7f971f636c9e8c7e8ae86c1b4",
        "wxio.py": "d1a1f4c53b8fb2e456b91bb017e65a4d6c08e953ffdd92d68ef3d2727ae47fee",
        "editions.json": "1871dc1e3182a5ec55e8bd4b6b27e96d76ed1be323ab0df8e60f3cc65299cd7b",
        "inputs.json": "aa4ac0f3dccb4f8c7563340c4cfd3ad379c15e93b54b85c0a711cf0d47cef76a",
    }.items():
        need(hashlib.sha256((model / k).read_bytes()).hexdigest() == h, k)
    sys.path.insert(0, str(model.resolve()))
    import forecast as f

    both = defaultdict(dict)
    members = load(model / "issued.json")
    variants = set(members) - {"CREDIT.txt", "selection.csv"}
    need(len(variants) == 29, "Missing scenario")
    forbidden = ZipFile.open

    def guard(z, name, *args, **kwargs):
        need(getattr(name, "filename", name) != "target.csv", "Labels must remain unavailable")
        return forbidden(z, name, *args, **kwargs)

    with patch.object(ZipFile, "open", guard):
        for row in f.inputs():
            if row["status"] != "ready":
                continue
            d = date.fromisoformat(row["day"])
            both[row["group"]].setdefault(d, []).append(row)
        evidence = {}
        controls = {}
        choices = []
        with ZipFile(issued / "issued.zip") as z:
            for name in sorted(variants):
                first, setting = name[:-4].split("-", 1)
                alt = first in ("first", "last", "nonzero", "floor40")
                panel = "N24" if alt else first
                source = "B" if panel in ("B01", "B13") else panel
                screen = "floor40" if alt and first == "floor40" else "base" if alt else setting
                start, end = map(date.fromisoformat, f.PANELS[panel])
                shift = int(source == "B")
                lo = start - (3 - shift) * DAY
                hi = end - (1 - shift) * DAY
                rows = []
                omitted = 0
                for j in range((hi - lo).days + 1):
                    d = lo + j * DAY
                    when = time_for(source, screen, d)
                    subset = []
                    for k in range(8):
                        for row in both[source].get(d - k * DAY, ()):
                            if max(row["stamp"], row["second"]) > when:
                                omitted += 1
                                continue
                            if screen == "table":
                                if row["table_issue"] > when:
                                    continue
                                subset.append(row)
                            else:
                                subset.append(dict(row, table_check="", table_issue=""))
                    if alt:
                        for field in ["3HRCON", "DAYPRE"]:
                            subset.extend(
                                x
                                for x in both[field].get(d, ())
                                if max(x["stamp"], x["second"]) <= when
                            )
                    # Reverse row order to test that ties do not depend on iteration order.
                    groups = f.by_origin(reversed(subset))
                    ledger, _ = f.pool(groups, panel, screen)
                    chans = f.evidence(groups, first) if alt else None
                    a = max(start, d + (1 - shift) * DAY)
                    b = min(end, d + (3 - shift) * DAY)
                    only = [a + i * DAY for i in range((b - a).days + 1)]
                    # Narrow the generator only to targets scheduled on this decision day.
                    # No source data outside the allowed eight-day window reach its inputs.
                    with patch.object(f, "days", lambda *_: only):
                        daily = [
                            r
                            for r in f.schedule(
                                panel,
                                "base" if alt else screen,
                                ledger,
                                chans,
                                setting if alt else "original",
                            )
                            if r["day"] == str(d)
                        ]
                    need(
                        len(daily) == len(only) and all(row["deadline"] == when for row in daily),
                        "Decision calendar",
                    )
                    if name not in controls and any(r["active"] for r in daily):
                        # Check that removing available current inputs actually matters.
                        missing = f.by_origin(q for q in subset if q["day"] != str(d))
                        earlier, _ = f.pool(missing, panel, screen)
                        absent = f.evidence(missing, first) if alt else None
                        with patch.object(f, "days", lambda *_: only):
                            backup = [
                                v
                                for v in f.schedule(
                                    panel,
                                    "base" if alt else screen,
                                    earlier,
                                    absent,
                                    setting if alt else "original",
                                )
                                if v["day"] == str(d)
                            ]
                        need(
                            len(backup) == len(daily)
                            and backup != daily
                            and not any(v["active"] for v in backup),
                            "Withholding test",
                        )
                        need(
                            all(
                                v["direction"] == v["raw"] == v["x"] == 2 * v["backup"]
                                for v in backup
                            ),
                            "Unexpected fallback",
                        )
                        controls[name] = str(d)
                    rows.extend(daily)
                    if name == "N24-base.csv":
                        inputs = [
                            sorted(
                                [
                                    item
                                    for item in both[ch].get(d, [])
                                    if max(item["stamp"], item["second"]) <= when
                                ],
                                key=lambda row: row["key"],
                            )
                            for ch in ("3HRCON", "DAYPRE")
                        ]
                        for x, p in product(*inputs):
                            fields = list(map(int, [x["x"], p["f1"], p["f2"], p["f3"]]))
                            for row in daily:
                                out = f.make(
                                    fields[0],
                                    fields[row["step"]],
                                    row["prior"] or None,
                                    row["backup"],
                                )
                                choices.append(
                                    dict(
                                        day=str(d),
                                        target=row["target"],
                                        step=row["step"],
                                        obs=x["key"],
                                        pred=p["key"],
                                        minimum=min(fields),
                                        **out,
                                    )
                                )
                rows.sort(key=lambda r: (r["target"], r["step"]))
                data = f.table(rows)
                need(data == z.read(name) and f.sha(data) == members[name], name)
                evidence[name] = dict(
                    rows=len(rows),
                    decisions=(hi - lo).days + 1,
                    post_deadline_occurrences_removed=omitted,
                )
        with ZipFile(issued / "editions.zip") as z:
            raw = z.read("choices.csv")
            need(f.sha(raw) == load(model / "editions.json")["choices.csv"], "Version seal")
            lines = Counter(tuple(sorted(r.items())) for r in f.data_rows(raw))
            reproduced = Counter(tuple(sorted(r.items())) for r in f.data_rows(f.table(choices)))
            need(lines == reproduced and len(choices) == 2672, "Version candidates")
    n = sum(v["rows"] for v in evidence.values())
    removed = sum(v["post_deadline_occurrences_removed"] for v in evidence.values())
    windows = sum(v["decisions"] for v in evidence.values())
    need(
        n == 254373 and removed == 10194 and set(controls) == variants and windows == 84849,
        "Totals",
    )
    return dict(
        scenarios=evidence,
        withheld_current=controls,
        decision_windows=windows,
        scheduled=n,
        version_candidates=len(choices),
        excluded_in_windows=removed,
        inputs="Only ready rows through each decision. Current and seven earlier dates, plus current split products. The table screen is an archive diagnostic. Counts across windows overlap. The target member is never opened.",
        status="all forecasts and keys match",
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("replay", type=Path)
    p.add_argument("out", type=Path)
    args = p.parse_args()
    result = run(args.replay)
    with args.out.open("xb") as fp:
        fp.write((json.dumps(result, indent=2, sort_keys=True) + "\n").encode())
    print(
        "Checked", result["scheduled"], result["version_candidates"], result["excluded_in_windows"]
    )
