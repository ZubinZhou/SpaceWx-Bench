"""Retrieve the fixed historical windows of NDFD and INDO. Optional provider check."""

import argparse
from datetime import date, timedelta
from hashlib import sha256
import http.client
import json
from pathlib import Path
import time
import urllib.request
import urllib.error

BASE = "https://data.elexon.co.uk/bmrs/api/v1/datasets/"
CREDIT = "Contains BMRS data © Elexon Limited copyright and database right 2026."
LICENCE = "https://www.elexon.co.uk/bsc/data/balancing-mechanism-reporting-agent/copyright-licence-bmrs-data/"
NOTICE = (
    CREDIT
    + "\n"
    + LICENCE
    + "\nRetain this attribution and require the same on further distribution. No endorsement.\n"
)


def sha(buf):
    return sha256(buf).hexdigest()


def save(p, b):
    if p.exists():
        if p.read_bytes() != b:
            raise ValueError("Changed local copy " + p.name)
        return
    with p.open("xb") as fp:
        fp.write(b)


def windows(kind, days):
    if kind not in ["NDFD", "INDO"] or not 1 <= days <= 90:
        raise ValueError("Invalid windows")
    start = date(2017, 12, 15) if kind == "NDFD" else date(2021, 3, 1)
    end = date(2026, 1, 1) if kind == "NDFD" else date(2026, 1, 17)
    while start < end:
        stop = min(start + timedelta(days=days), end)
        query = f"{kind}?publishDateTimeFrom={start}T00:00:00Z&publishDateTimeTo={stop}T00:00:00Z&format=json"
        yield str(start), str(stop), BASE + query
        start = stop


class Direct(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        raise ValueError("Unexpected redirect")


def get(url):
    op = urllib.request.build_opener(Direct)
    for i in range(4):
        try:
            req = urllib.request.Request(
                url,
                headers={
                    "Accept": "application/json",
                    "User-Agent": "SpaceWx-Bench academic reproducibility/1.0",
                },
            )
            with op.open(req, timeout=60) as res:
                if res.geturl() != url or res.status != 200:
                    raise ValueError("Source URL or status")
                data = res.read(12_000_001)
                if len(data) > 12_000_000:
                    raise ValueError("Unexpected file size")
                return data
        except urllib.error.HTTPError as e:
            if e.code < 500 or i == 3:
                raise
        except (
            urllib.error.URLError,
            TimeoutError,
            http.client.IncompleteRead,
            ConnectionError,
        ):
            if i == 3:
                raise
        time.sleep(1 + i * 2)
    raise ValueError("No response")


def fetch(root, kind, days):
    d = root / kind
    d.mkdir(exist_ok=True, parents=True)
    save(root / "CREDIT.txt", NOTICE.encode())
    entries = []
    for start, end, url in windows(kind, days):
        path = d / (start + ".json")
        if path.is_symlink() or not path.resolve().is_relative_to(d.resolve()):
            raise ValueError("Unsafe destination")
        data = path.read_bytes() if path.exists() else get(url)
        obj = json.loads(data)
        rows = obj["data"] if isinstance(obj, dict) else obj
        if not isinstance(rows, list) or not all(
            r["dataset"] == kind and start <= r["publishTime"] <= end + "T00:00:00Z"
            for r in rows
        ):
            raise ValueError("Outside publication window")
        save(path, data)
        entries.append(
            dict(
                start=start,
                end=end,
                url=url,
                bytes=len(data),
                rows=len(rows),
                sha256=sha(data),
            )
        )
        print(kind, start, len(rows), sha(data)[:10], flush=True)
        time.sleep(0.28)
    record = dict(credit=NOTICE, days=days, windows=entries)
    save(
        root / (kind + ".json"),
        (json.dumps(record, sort_keys=True, indent=2) + "\n").encode(),
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("folder", type=Path)
    p.add_argument("kind", choices=["NDFD", "INDO", "both"], default="both", nargs="?")
    p.add_argument("--days", type=int, default=90)
    o = p.parse_args()
    for k in ["NDFD", "INDO"] if o.kind == "both" else [o.kind]:
        fetch(o.folder, k, min(o.days, 27) if k == "INDO" else o.days)
