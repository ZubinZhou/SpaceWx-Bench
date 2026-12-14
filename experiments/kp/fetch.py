"""Fetch ONLY the specified closed historical panel. No forecasts are scored here."""

import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from hashlib import sha256
import json
from pathlib import Path
import threading
import time

import requests

NOAA = "https://www.ngdc.noaa.gov/stp/space-weather/swpc-products/daily_reports/3day_forecast/"
GFZ = "https://datapub.gfz.de/download/10.5880.Kp.0001/Kp_definitive/"
STOP = datetime(2026, 12, 13, 15, 9, 54, tzinfo=timezone.utc)
FIRST, END = date(2023, 1, 1), date(2026, 1, 1)
TLS = threading.local()
ALIAS = {"202301061230three_day_forecast.txt": "202301061203three_day_forecast.txt"}


def schedule():
    d = FIRST - timedelta(days=2)
    while d < END - timedelta(days=1):
        for clock in ("0030", "1230"):
            yield d.strftime("%Y%m%d") + clock + "three_day_forecast.txt"
        d += timedelta(days=1)


def url(name):
    if name.startswith("Kp_def"):
        return GFZ + name
    return NOAA + name[:4] + "/" + name[4:6] + "/" + name


def fetch(spec):
    name, out, want = spec
    path = out / name
    meta = out / (name + ".json")
    if path.is_file() and meta.is_file():
        record = json.loads(meta.read_bytes())
        if (
            sha256(path.read_bytes()).hexdigest() != record["sha256"]
            or (want and want != record["sha256"])
            or record["url"] != url(name)
        ):
            raise ValueError("Changed cache: " + name)
        return record
    if not hasattr(TLS, "session"):
        TLS.session = requests.Session()
    for tr in range(4):
        try:
            time.sleep(0.22)
            resp = TLS.session.get(url(name), timeout=(12, 30))
            if resp.status_code == 404:
                return dict(name=name, status=404, url=url(name))
            resp.raise_for_status()
            data = resp.content
            if len(data) > 100000 or (
                b"Issued:" not in data[:300]
                if name.endswith("txt")
                else b"10.5880/Kp.0001" not in data[:500]
            ):
                raise ValueError("unexpected content")
            mod = resp.headers.get("Last-Modified")
            digest = sha256(data).hexdigest()
            if want and digest != want:
                raise ValueError("changed bytes")
            if not want and (not mod or parsedate_to_datetime(mod) > STOP):
                raise ValueError("not demonstrably frozen: " + str(mod))
            record = dict(
                name=name, url=url(name), bytes=len(data), sha256=digest, modified=mod, status=200
            )
            path.write_bytes(data)
            meta.write_text(json.dumps(record), encoding="utf8")
            return record
        except (requests.RequestException, ValueError) as exc:
            reason = str(exc)
            if isinstance(exc, ValueError):
                break
            time.sleep(1 + tr * 3)
    return dict(name=name, status="error", url=url(name), reason=reason[:220])


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("directory", type=Path)
    p.add_argument("--lock", type=Path)
    args = p.parse_args()
    args.directory.mkdir(parents=True, exist_ok=True)
    names = [f"Kp_def{y}.wdc" for y in range(2023, 2026)] + [ALIAS.get(n, n) for n in schedule()]
    want = {}
    if args.lock:
        want = json.loads(args.lock.read_bytes())["files"]
        if set(want) != set(names):
            raise ValueError("different fixed roster")
        names = [n for n in names if want[n]]
    rows = []
    with ThreadPoolExecutor(3) as pool:
        for i, row in enumerate(
            pool.map(fetch, [(n, args.directory, want.get(n)) for n in names]), 1
        ):
            rows.append(row)
            if i % 100 == 0 or i < 6 or (i < 20 and row["status"] != 200):
                print(
                    i,
                    row["name"],
                    row["status"],
                    row.get("reason", row.get("modified")),
                    flush=True,
                )
            if i == 10 and not any(r["status"] == 200 for r in rows):
                raise RuntimeError("No historical access")
    (args.directory / "retrieval.json").write_text(json.dumps(rows, indent=2), encoding="utf8")
    failed = [r for r in rows if r["status"] != 200]
    print("Checked", len(rows), "unavailable", len(failed), failed[:3])
    if any(r["status"] != 404 or args.lock for r in failed):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
