"""Recreate the published bulletin and outcome panels from provider files.

This is a source audit, independent of model training. Private raw records never enter
the output inventory. The default requires completed caches. --download permits only
the published historical roster, subject to each provider's terms.
"""

from argparse import ArgumentParser
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import sys
from time import monotonic

HERE = Path(__file__).resolve().parent
EXP = HERE.parent / "experiments"
sys.path.insert(0, str(HERE))
from get_updates import inventory, INDEX

CACHES = "kp-early kp-later iem dgd flares old-iem old-flares history dispatch geomagnetic editions outlook".split()
SOURCES = {
    "kp/data": "updates.csv observations.csv",
    "kp/data-2026": "updates.csv observations.csv updates.json observations.json",
    "kp": "estimated.csv dgd_sources.json wire.csv",
    "flare": "forecasts.csv",
    "flare/data": "peaks.csv reports.csv xra.csv days.csv",
    "vintages": "messages.csv seal.json",
    "dispatch/data": "gfz.csv noaa.csv",
    "decade": "messages.csv",
    "decade/data": "observations.csv peaks.csv reports.csv xra.csv days.csv digests.json",
    "seven": "evening.csv",
    "evening": "editions.csv",
    "outlook": "weekly.csv",
}
CHECKS = ("lineage", "decade-source", "seven-source", "evening-source", "outlook-source")


def sha(path):
    return sha256(path.read_bytes()).hexdigest()


def need(ok, s):
    if not ok:
        raise ValueError(s)


def run(a):
    t = monotonic()
    directory = {n: (a.cache / n).resolve() for n in CACHES}
    seen = set()
    for item in a.source:
        key, sep, value = item.partition("=")
        need(
            sep and key in directory and value and key not in seen,
            "Use NAME=DIR once per known source",
        )
        seen.add(key)
        directory[key] = Path(value).resolve()
    if not a.download:
        for name, folder in directory.items():
            need(folder.is_dir(), "Missing cache " + name + " at " + str(folder))
    ref = a.reference.resolve()
    out = a.out.resolve()
    need(
        not any(out.is_relative_to(s) for s in [ref, EXP, *directory.values()]),
        "Use a separate destination",
    )
    inv = inventory()
    listing = ref / "checks/seven-list.json"
    need(sha(listing) == inv["checks/seven-list.json"]["sha256"], "Wrong listing")
    wanted = {
        group + "/" + n: sha(EXP / group / n)
        for group, items in SOURCES.items()
        for n in items.split()
    }
    root = out / "panels"
    audit = out / "checks"
    logs = out / "logs"
    out.mkdir(exist_ok=False, parents=True)
    logs.mkdir()
    audit.mkdir()
    for f in ("kp", "flare", "dispatch", "decade", "seven", "evening", "outlook"):
        (root / f).mkdir(parents=True)
    env = dict(
        os.environ,
        PYTHONUTF8="1",
        PYTHONDONTWRITEBYTECODE="1",
        OPENBLAS_NUM_THREADS="1",
        MKL_NUM_THREADS="1",
        OMP_NUM_THREADS="1",
    )
    runs = []

    def execute(script, *args):
        start = monotonic()
        log = logs / (str(len(runs) + 1).zfill(2) + "-" + script.replace("/", "-") + ".txt")
        print(log.name, flush=True)
        with log.open("xb") as f:
            code = subprocess.call(
                [sys.executable, "-B", str(EXP / (script + ".py")), *map(str, args)],
                stdout=f,
                stderr=subprocess.STDOUT,
                env=env,
            )
        if code:
            print(log.read_bytes()[-1800:].decode("utf8", "replace"), file=sys.stderr)
            raise RuntimeError("See " + str(log))
        runs.append(dict(script=script, seconds=round(monotonic() - start, 2)))

    (
        first,
        later,
        wire,
        dgd,
        flares,
        old_wire,
        old_sun,
        history,
        dispatch,
        geo,
        editions,
        outlook,
    ) = [directory[n] for n in CACHES]
    if a.download:
        execute("kp/fetch", first, "--lock", EXP / "kp/sources.json")
        execute("kp/wire_fetch", wire)
        execute("kp/dgd", dgd, "--download")
        execute("flare/fetch_sources", flares)
        execute("dispatch/history", history)
        execute("dispatch/fetch", dispatch)
        execute("decade/fetch_history", old_sun)
        execute("seven/collect", geo)
        execute("evening/retrieve", editions)
    execute("kp/build", first, root / "kp/data")
    for stage in ("updates", "observations"):
        execute(
            "kp/later",
            stage,
            later,
            root / "kp/data-2026",
            "--lock",
            EXP / "kp/data-2026",
            *([] if a.download else ["--offline"]),
        )
    execute("kp/dgd", dgd, "--out", out / "dgd")
    for k in ("estimated.csv", "dgd_sources.json"):
        (out / "dgd" / k).rename(root / "kp" / k)
    execute("kp/wire_build", wire, root / "kp/wire.csv")
    execute(
        "flare/read_bulletins",
        "--first",
        first,
        "--later",
        later,
        "--wire",
        wire,
        "--out",
        root / "flare/forecasts.csv",
    )
    execute("flare/make_labels", flares, root / "flare/data")
    execute("vintages/extract", first, later, wire, root / "vintages")
    execute("vintages/lineage", first, later, wire, audit / "lineage.json")
    execute("dispatch/export", history, dispatch, root / "dispatch/data")
    execute(
        "decade/messages",
        old_wire,
        root / "decade/messages.csv",
        *(["--fetch"] if a.download else []),
    )
    execute("decade/outcomes", old_sun, history, root / "decade/data")
    execute("decade/check_sources", old_wire, old_sun, history, audit / "decade-source.json")
    execute("seven/decode", geo, root / "seven/evening.csv")
    execute("seven/source_audit", geo, listing, audit / "seven-source.json")
    execute("evening/extract", editions, root / "evening/editions.csv", "--check")
    execute("evening/source_audit", editions, audit / "evening-source.json")

    execute(
        "outlook/weekly",
        outlook,
        root / "outlook/weekly.csv",
        *(["--download"] if a.download else []),
    )
    execute(
        "outlook/source_audit", outlook, root / "outlook/weekly.csv", audit / "outlook-source.json"
    )

    files = {p.relative_to(root).as_posix(): sha(p) for p in sorted(root.rglob("*")) if p.is_file()}
    need(files.keys() == wanted.keys(), "Unexpected panel set")
    for n, d in files.items():
        need(d == wanted[n] == sha(EXP / n), "Field mismatch " + n)
    checks = {}
    for k in CHECKS:
        key = "checks/" + k + ".json"
        checks[key] = sha(out / key)
        need(inv[key]["sha256"] == checks[key], "Audit mismatch " + key)
    report = dict(
        status="passed",
        inventory=sha(INDEX),
        downloads_allowed=a.download,
        panels=files,
        checks=checks,
        steps=runs,
        seconds=round(monotonic() - t, 2),
    )
    with (out / "report.json").open("x", encoding="utf8", newline="\n") as stream:
        json.dump(report, stream, indent=2)
        stream.write("\n")
    print("Matched", len(files), "files and", len(checks), "audit receipts", report["seconds"], "s")


if __name__ == "__main__":
    p = ArgumentParser(description=__doc__)
    p.add_argument("--cache", required=True, type=Path, help="Parent of " + ", ".join(CACHES))
    p.add_argument("--source", action="append", default=[], help="Override one cache with NAME=DIR")
    p.add_argument(
        "--reference", required=True, type=Path, help="Reference folder with checks/seven-list.json"
    )
    p.add_argument("--out", required=True, type=Path)
    p.add_argument(
        "--download", action="store_true", help="Allow the roster-based retrieval programs"
    )
    run(p.parse_args())
