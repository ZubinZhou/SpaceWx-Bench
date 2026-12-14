"""Deferred targets for the later Kp panel. No model fitting, score or live data feed."""

import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from hashlib import sha256
import json
from pathlib import Path

from build import iso, slot, bulletin, emit, require, digest
from fetch import STOP, fetch

HERE = Path(__file__).resolve().parent
LOCK = "fad43601fda3746e47f522a652502d2eaa5ea97b0684517759efd831b273618f"
BEGIN, END = date(2026, 1, 1), date(2026, 10, 1)
TRUTH = "Kp_def2026.wdc"


def schedule():
    d = BEGIN - timedelta(days=2)
    while d < END - timedelta(days=1):
        for clock in ("0030", "1230"):
            yield d.strftime("%Y%m%d") + clock + "three_day_forecast.txt"
        d += timedelta(days=1)


def fetch_files(folder, keys, frozen, offline=False):
    folder.mkdir(exist_ok=True, parents=True)
    names = [n for n in keys if n not in frozen or frozen[n]]
    if offline:
        require(
            all((folder / n).is_file() and (folder / (n + ".json")).is_file() for n in names),
            "Missing forecast bytes or receipts in offline cache",
        )
    with ThreadPoolExecutor(3) as pool:
        rows = list(pool.map(fetch, [(n, folder, frozen.get(n)) for n in names]))
    require(
        all(r["status"] == 200 or (not frozen and r["status"] == 404) for r in rows),
        "Source unavailable or identity changed. Inspect the pinned panel instead.",
    )
    return {r["name"]: r for r in rows if r["status"] == 200}


def updates(folder, out, locked=None, offline=False):
    keys = list(schedule())
    rows = fetch_files(folder, keys, locked["files"] if locked else {}, offline)
    before = json.loads((HERE / "sources.json").read_bytes())
    identity, times, values = {}, {}, []
    for key in keys:
        t = slot(key)
        identity[key] = None
        if key in rows:
            identity[key] = rows[key]["sha256"]
            dt, kp = bulletin(key, (folder / key).read_bytes())
            mod = locked["modified"][key] if locked else rows[key]["modified"]
            mt = parsedate_to_datetime(mod)
            require(mt <= STOP, "Outside the archival cutoff")
            times[key] = mod
        if key in before["files"]:
            require(identity[key] == before["files"][key], "Cross-panel conflict")
            if identity[key]:
                require(times[key] == before["modified"][key], "Cross-panel timestamp")
        for distance in (1, 2):
            target = t.date() + timedelta(days=distance)
            if not BEGIN <= target < END:
                continue
            cycle = 2 * (2 - distance) + int(t.hour == 12)
            for j in range(8):
                z = datetime.combine(target, datetime.min.time(), tzinfo=timezone.utc) + timedelta(
                    hours=3 * j
                )
                result = [iso(dt), iso(mt), kp[target][j]] if key in rows else ["", "", ""]
                values.append([iso(t), iso(z), cycle, key] + result)
    values.sort(key=lambda x: (x[1], x[2]))
    require(len(values) == len(set((x[0], x[1]) for x in values)) == 273 * 32, "Wrong schedule")
    out.mkdir(exist_ok=False, parents=True)
    emit(
        out,
        "updates.csv",
        ["scheduled_utc", "target_utc", "cycle", "file", "issued_utc", "modified_utc", "kp_thirds"],
        values,
    )
    lock = dict(protocol=LOCK, files=identity, modified=times, updates=digest(out / "updates.csv"))
    if locked:
        require(lock == locked, "Changed forecast roster")
    (out / "updates.json").write_bytes((json.dumps(lock, indent=1) + "\n").encode())
    print(
        len(rows),
        "available copies of",
        len(keys),
        "forecast slots,",
        len(values),
        "rows",
        lock["updates"],
    )


def prefix(data):
    # Freeze every date and every WDC field in the scoring period, independently of subsequent appends.
    records = []
    for line in data.splitlines():
        if line and not line.startswith(b"#"):
            day = date(2000 + int(line[:2]), int(line[2:4]), int(line[4:6]))
            if BEGIN <= day < END:
                records.append(line)
    require(len(records) == 273, "Missing or duplicated definitive dates")
    return b"\n".join(records) + b"\n"


def labels(folder, out, locked=None, offline=False):
    keep = False
    if locked:
        # A later annual file can append dates. Admit only a byte-exact frozen prefix.
        if not (folder / TRUTH).is_file():
            require(not offline, "Missing locked WDC file in offline cache")
            from fetch import url
            import requests

            r = requests.get(url(TRUTH), timeout=(10, 30))
            r.raise_for_status()
            raw = r.content
            keep = True
        else:
            raw = (folder / TRUTH).read_bytes()
        meta = locked
    else:
        src = fetch_files(folder, [TRUTH], {})[TRUTH]
        require(parsedate_to_datetime(src["modified"]) <= STOP, "Late annual file")
        raw = (folder / TRUTH).read_bytes()
        meta = dict(
            name=TRUTH,
            protocol=LOCK,
            original=src["sha256"],
            modified=src["modified"],
            retained=sha256(prefix(raw)).hexdigest(),
        )
    block = prefix(raw)
    require(
        meta["protocol"] == LOCK and meta["retained"] == sha256(block).hexdigest(),
        "Revised GFZ panel",
    )
    if keep:
        # Cache just the validated historical lines for a later offline audit.
        with (folder / TRUTH).open("xb") as f:
            f.write(block)
    code = {round(i * 10 / 3): i for i in range(28)}
    ap = [
        0,
        2,
        3,
        4,
        5,
        6,
        7,
        9,
        12,
        15,
        18,
        22,
        27,
        32,
        39,
        48,
        56,
        67,
        80,
        94,
        111,
        132,
        154,
        179,
        207,
        236,
        300,
        400,
    ]
    rows = []
    for i, line in enumerate(block.splitlines()):
        t = datetime(2026, 1, 1, tzinfo=timezone.utc) + timedelta(days=i)
        require(
            (int(line[:2]), int(line[2:4]), int(line[4:6])) == (26, t.month, t.day), "Invalid date"
        )
        for j in range(8):
            value = code[int(line[12 + 2 * j : 14 + 2 * j])]
            require(ap[value] == int(line[31 + 3 * j : 34 + 3 * j]), "ap inconsistency")
            rows.append([iso(t + timedelta(hours=3 * j)), value])
    emit(out, "observations.csv", ["target_utc", "kp_thirds"], rows)
    require(
        meta.get("observations", digest(out / "observations.csv"))
        == digest(out / "observations.csv"),
        "GFZ lock",
    )
    meta["observations"] = digest(out / "observations.csv")
    (out / "observations.json").write_bytes((json.dumps(meta, indent=1) + "\n").encode())
    print(len(rows), "verifications", meta["observations"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=["updates", "observations"])
    parser.add_argument("raw", type=Path)
    parser.add_argument("out", type=Path)
    parser.add_argument("--lock", type=Path, help="Folder containing published .json files")
    parser.add_argument(
        "--offline", action="store_true", help="Require local copies and the released lock"
    )
    args = parser.parse_args()
    require(not args.offline or args.lock, "Offline mode needs a source lock")
    require(digest(HERE / "holdout.md") == LOCK, "Changed plan")
    cfg = json.loads((args.lock / (args.stage + ".json")).read_bytes()) if args.lock else None
    (updates if args.stage == "updates" else labels)(args.raw, args.out, cfg, args.offline)
