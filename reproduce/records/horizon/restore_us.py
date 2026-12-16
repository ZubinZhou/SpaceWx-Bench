"""Recreate the small US companion from the original Action study and its replay.

Read only the named, hash-matched CSV/ZIP members. Do not run any supplied code.
Pass the common parent of study/data, study/action and action/forecasts.
"""

import argparse
from pathlib import Path
import json
from protocol import (
    HERE,
    CLOCKS,
    require,
    locked,
    sha,
    csv_in,
    csv_out,
    archive,
    pack,
    write,
)


def rebuild(root):
    lock = locked()
    files = {k: (root / k).read_bytes() for k in lock["US_release"]}
    require(
        {k: sha(b) for k, b in files.items()} == lock["US_release"],
        "original inputs or forecasts changed",
    )
    issued = files["action/forecasts/issued.csv"]
    dates = {k: set() for k in CLOCKS}
    for r in csv_in(issued):
        dates[r["clock"]].add(r["target"])
    rows = {}

    def add(key, kind, day, v, stamp):
        if day in dates[key]:
            at = key, kind, day
            require(
                at not in rows
                and 0 < int(v) < 10000
                and day + "T20:00:00Z" < stamp <= lock["cutoff"],
                at,
            )
            rows[at] = dict(
                clock=key, source=kind, day=day, value=int(v), eligible=stamp
            )

    for r in csv_in(files["study/data/earlier.csv"]):
        if r["status"] == "ready":
            add("earlier", "RSGA", r["date"], r["x"], r["issue"][:17] + "59Z")
    with archive(files["study/data/inputs.zip"]) as z:
        for r in csv_in(z.read("daily.csv")):
            if r["primary"] == "1" and r["eligible_utc"] < lock["cutoff"]:
                when = max(r["issue_upper_utc"], r["modified_utc"])
                require(when == r["eligible_utc"], "daily eligibility")
                for key in CLOCKS:
                    add(key, "DSD", r["date"], r["flux"], when)
        meta = {
            r["doc"]: r for r in csv_in(z.read("documents.csv")) if r["kind"] == "RSGA"
        }
        for r in csv_in(z.read("report.csv")):
            m = meta[r["doc"]]
            if r["status"] == m["status"] == "ready":
                printed = m["issued_utc"][:17] + "59Z"
                when = max(printed, m["archive_utc"])
                require(
                    r["date"] == m["origin"]
                    and r["release"] == m["eligible_utc"] == when,
                    "report clock",
                )
                for key, gate in (("recent", when), ("printed", printed)):
                    add(key, "RSGA", r["date"], r["flux"], gate)
    return {
        "feedback.csv": csv_out(rows[k] for k in sorted(rows)),
        "issued.csv": issued,
        "folds.csv": files["action/forecasts/folds.csv"],
        "oldchoices.csv": files["action/choices/d6.csv"],
    }


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("root", type=Path)
    p.add_argument("destination", type=Path, nargs="?")
    a = p.parse_args()
    raw = pack(rebuild(a.root))
    require(
        sha(raw) == json.loads((HERE / "sources.json").read_bytes())["us_zip"],
        "US rebuild",
    )
    if a.destination is not None:
        write(a.destination, raw)
    print("Exact US companion", sha(raw))
