"""Collect fixed quarterly SWPC DGD copies and key the planetary (rightmost) eight K indices."""

import argparse
import csv
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from email.utils import parsedate_to_datetime
from hashlib import sha256
import io
import json
from pathlib import Path
import time

HERE = Path(__file__).resolve().parent
DATA = "https://www.ngdc.noaa.gov/stp/space-weather/swpc-products/annual_reports/daily_solar_indices_summaries/daily_geomagnetic_data/"
CUTOFF = "2026-12-13T15:09:54+00:00"
SEAL = "a87b4d961cce3300053ba13319d76a3b31d3d577461cede613f266084a0d3e06"
LOCK = HERE / "dgd_sources.json"


def must(ok, message):
    if not ok:
        raise ValueError(message)


def sha(path):
    return sha256(path.read_bytes()).hexdigest()


def quarters():
    for year in range(2023, 2027):
        for q in range(1, 5 if year < 2026 else 4):
            yield (
                f"{year}Q{q}_DGD.txt",
                date(year, 3 * q - 2, 1),
                date(year + int(q == 4), (3 * q) % 12 + 1, 1),
            )


def collect(folder):
    import requests

    must(sha(HERE / "network.md") == SEAL, "Protocol changed")
    lock = json.loads(LOCK.read_bytes())["files"] if LOCK.exists() else {}
    folder.mkdir(parents=True, exist_ok=True)
    with requests.Session() as session:
        for name, first, end in quarters():
            path = folder / name
            info = folder / (name + ".json")
            expected = lock.get(name)
            if info.exists() and path.exists():
                d = json.loads(info.read_bytes())
                must(
                    d["name"] == name
                    and d["url"] == DATA + name
                    and d["sha256"] == sha(path)
                    and d["modified"] <= CUTOFF,
                    "Cache integrity",
                )
                if expected:
                    must(expected["sha256"] == d["sha256"], "Quarter revision")
                continue
            for j in range(4):
                try:
                    r = session.get(DATA + name, timeout=(12, 30))
                    r.raise_for_status()
                    break
                except requests.RequestException:
                    if j == 3:
                        raise
                    time.sleep(j + 2)
            h = sha256(r.content).hexdigest()
            must(
                len(r.content) < 40000 and b"Daily Geomagnetic Data" in r.content[:200],
                "Not a DGD quarter",
            )
            if expected:
                must(
                    h == expected["sha256"] and expected["url"] == DATA + name,
                    "Changed DGD " + name,
                )
                record = expected
            else:
                mod = (
                    parsedate_to_datetime(r.headers["Last-Modified"])
                    .astimezone(timezone.utc)
                    .isoformat()
                )
                must(end.isoformat() <= mod <= CUTOFF, "Archive clock")
                record = dict(
                    name=name, url=DATA + name, sha256=h, modified=mod, bytes=len(r.content)
                )
            path.write_bytes(r.content)
            info.write_bytes((json.dumps(record, indent=2) + "\n").encode())
            print(name, len(r.content), record["modified"], flush=True)
            time.sleep(0.28)


def assemble(folder, out):
    must(sha(HERE / "network.md") == SEAL, "Protocol changed")
    registry = {}
    text = io.StringIO(newline="")
    writer = csv.writer(text, lineterminator="\n")
    writer.writerow(["target_utc", "estimated_thirds", "quarter"])
    for name, first, end in quarters():
        path = folder / name
        info = json.loads((folder / (name + ".json")).read_bytes())
        registry[name] = info
        must(
            info["name"] == name
            and info["url"] == DATA + name
            and sha(path) == info["sha256"]
            and info["bytes"] == path.stat().st_size,
            "Cache identity",
        )
        lines = path.read_text(encoding="ascii").splitlines()
        must("Daily Geomagnetic Data" in lines[0] and lines[1].startswith(":Issued:"), "Header")
        # Avoid locale-dependent parsing of English month names.
        _, hm, zone, day, month, year = lines[1].split()
        m = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split().index(month.title()) + 1
        issued = datetime(int(year), m, int(day), int(hm[:2]), int(hm[2:]), tzinfo=timezone.utc)
        must(
            zone == "UT"
            and end <= issued.date() < end + timedelta(days=15)
            and issued.isoformat() <= info["modified"] <= CUTOFF,
            "Issue time",
        )
        must(
            "Estimated" in lines[9]
            and "Planetary" in lines[10]
            and lines[11].count("K-indices") == 3,
            "Wrong columns",
        )
        records = [s for s in lines[12:] if s.strip()]
        must(len(records) == (end - first).days, "Missing date")
        for i, s in enumerate(records):
            parts = s.split()
            current = first + timedelta(days=i)
            must(len(s) == 111 and date(*map(int, parts[:3])) == current, "Quarter grid " + s[:12])
            # Sentinel -1 can touch a preceding station K in the two local blocks.
            # The rightmost eight planetary fields are exactly six bytes apiece.
            for j in range(8):
                value = s[63 + 6 * j : 69 + 6 * j].strip()
                must(value == parts[-8 + j], "Planetary column offset")
                v = Decimal(value)
                code = round(3 * v)
                must(
                    0 <= code <= 27 and abs(3 * v - code) <= Decimal(".03"),
                    "Unresolved value " + s[:12],
                )
                writer.writerow([current.isoformat() + f"T{3 * j:02d}:00:00Z", code, name])
    forecast = {k: sha(HERE / k) for k in ["wire.csv", "data/updates.csv", "data-2026/updates.csv"]}
    raw = text.getvalue().encode()
    obj = dict(
        protocol=SEAL,
        cutoff=CUTOFF,
        forecasts=forecast,
        files=registry,
        estimated_sha256=sha256(raw).hexdigest(),
    )
    if LOCK.exists():
        must(obj == json.loads(LOCK.read_bytes()), "DGD normalized panel identity")
    out.mkdir(parents=True, exist_ok=False)
    (out / "estimated.csv").write_bytes(raw)
    (out / "dgd_sources.json").write_bytes((json.dumps(obj, indent=2) + "\n").encode())
    print(len(registry), "quarters", obj["estimated_sha256"])


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("folder", type=Path)
    p.add_argument("--download", action="store_true")
    p.add_argument("--out", type=Path)
    a = p.parse_args()
    must(a.out or a.download, "Specify --out or --download")
    if a.download:
        collect(a.folder)
    if a.out:
        assemble(a.folder, a.out)
