"""Retrieve only the DAYTDF texts in the closed D4 issue periods from IEM."""

import argparse
from hashlib import sha256
import io
import json
from pathlib import Path
import time
from zipfile import ZipFile
import requests

from build import require, digest

URL = "https://mesonet.agron.iastate.edu/cgi-bin/afos/retrieve.py"
DATES = (
    ("2022-12-30", "2023-12-31"),
    ("2024-01-01", "2024-12-31"),
    ("2025-01-01", "2025-12-31"),
    ("2026-01-01", "2026-09-29"),
)
DESIGN = "039607c6abbd4b2cd06fad23aeedbb313f6642f998c7dd56cec6a3948ca8dc50"


def roster(z):
    require(0 <= len(z.infolist()) < 9999, "Check service limit")
    rows = []
    for f in z.infolist():
        require(f.file_size <= 50000 and f.filename.endswith(".txt"), "Unexpected member")
        rows.append([f.filename, sha256(z.read(f)).hexdigest()])
    return sorted(rows)


def get(session, a, b):
    args = dict(limit=9999, pil="DAYTDF", fmt="zip", sdate=a + "T00:00Z", edate=b + "T23:59Z")
    for i in range(3):
        try:
            time.sleep(1 + 3 * i)
            r = session.get(URL, params=args, timeout=(15, 60))
            r.raise_for_status()
            require(r.content[:2] == b"PK" and len(r.content) < 20000000, "Unexpected response")
            return r.content
        except requests.RequestException:
            if i == 2:
                raise


def run(out, lock):
    require(digest(Path(__file__).with_name("wire.md")) == DESIGN, "Changed design")
    expected = json.loads(lock.read_bytes()) if lock else {}
    out.mkdir(parents=True, exist_ok=True)
    ref = {}
    with requests.Session() as session:
        for a, b in DATES:
            name = a + "-" + b + ".zip"
            p = out / name
            raw = p.read_bytes() if p.exists() else get(session, a, b)
            with ZipFile(io.BytesIO(raw)) as z:
                items = roster(z)
                print(
                    a,
                    b,
                    len(items),
                    items[0][0] if items else None,
                    items[-1][0] if items else None,
                    flush=True,
                )
            if lock:
                require(items == expected[name], "Changed member contents " + name)
            ref[name] = items
            if not p.exists():
                p.write_bytes(raw)
    if lock:
        require(ref == expected, "Inventory changed")
    (out / "inventory.json").write_bytes(
        (json.dumps(ref, sort_keys=True, indent=1) + "\n").encode()
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("out", type=Path)
    p.add_argument("--lock", type=Path, default=Path(__file__).with_name("wire_sources.json"))
    p.add_argument(
        "--inventory-only",
        action="store_true",
        help="Record source identity without claiming a match",
    )
    a = p.parse_args()
    run(a.out, None if a.inventory_only else a.lock)
