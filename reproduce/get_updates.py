"""Fetch or verify the update companion using the source checkout's hashes.

All files are public. No Git client, API key or Python packages required.
Existing files are verified in place. The program refuses any mismatch.
"""

import argparse
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import json
from pathlib import Path, PurePosixPath
import re
import sys
from time import sleep
from urllib.error import HTTPError
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
INDEX = ROOT / "benchmark/update-results.json"
BASE = "https://raw.githubusercontent.com/ZubinZhou/SpaceWx-Bench/"
REVISION = "full-materials"


def inventory():
    data = json.loads(INDEX.read_bytes())
    files = data["files"]
    for name, m in files.items():
        if (
            not re.fullmatch(r"(checks|forecasts|outputs)/[A-Za-z0-9_./-]+", name)
            or ".." in name
            or PurePosixPath(name).as_posix() != name
            or not re.fullmatch("[0-9a-f]{64}", m["sha256"])
            or not 0 < m["bytes"] < 64 * 1024**2
        ):
            raise ValueError("Invalid manifest record")
    return files


def read(url, n):
    req = Request(url, headers={"User-Agent": "SpaceWx-Bench/updates-1"})
    for k in range(3):
        try:
            with urlopen(req, timeout=90) as stream:
                if not stream.url.startswith(BASE):
                    raise ValueError("Unexpected source")
                return stream.read(n + 1)
        except OSError as err:
            if k == 2 or isinstance(err, HTTPError) and err.code in (401, 403, 404):
                raise
            sleep(1 + k)


BULLETIN_PREDICTIONS = (
    "forecasts/replication/",
    "forecasts/exceedance/",
    "forecasts/continuity/extension.json",
    "forecasts/aggregate/",
    "forecasts/calibration/",
    "forecasts/transfer/",
    "forecasts/learning/",
    "forecasts/rolling/recent.csv.gz",
)


def in_bulletin_package(name):
    return name.startswith(("outputs/", "checks/", *BULLETIN_PREDICTIONS))


def download(folder, revision, sections, check, bulletins=False):
    if revision != REVISION and not re.fullmatch("[0-9a-f]{40}", revision):
        raise ValueError("Use full-materials or a full lowercase commit SHA")
    root = folder.resolve()
    files = {k: m for k, m in inventory().items() if k.split("/")[0] in sections}
    if bulletins:
        files = {k: m for k, m in files.items() if in_bulletin_package(k)}
    if not files:
        raise ValueError("No files selected")

    def one(name):
        m = files[name]
        p = root / name
        if not p.resolve().is_relative_to(root) or p.is_symlink():
            raise ValueError("Unsafe destination " + name)
        exists = p.exists()
        if exists:
            if p.stat().st_size != m["bytes"]:
                raise ValueError("Size changed " + name)
            data = p.read_bytes()
        elif check:
            raise ValueError("Missing " + name)
        else:
            data = read(BASE + revision + "/companions/updates/" + name, m["bytes"])
        if len(data) != m["bytes"] or sha256(data).hexdigest() != m["sha256"]:
            raise ValueError("Unexpected bytes " + name)
        if not exists:
            p.parent.mkdir(parents=True, exist_ok=True)
            with p.open("xb") as f:
                f.write(data)
        return len(data)

    with ThreadPoolExecutor(max_workers=4) as pool:
        size = sum(pool.map(one, files))
    print("Verified", len(files), "files,", size, "bytes")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("folder", type=Path)
    p.add_argument("--revision", default=REVISION)
    p.add_argument(
        "--bulletins",
        action="store_true",
        help="Include D4 and D5 predictions, recent D2 predictions, annual aggregates, all outputs and checks",
    )
    p.add_argument("--check", action="store_true", help="Offline verification only")
    p.add_argument(
        "--section",
        choices=["outputs", "forecasts", "checks"],
        action="append",
        help="Repeat to select several sections",
    )
    a = p.parse_args()
    try:
        download(
            a.folder,
            a.revision,
            a.section or ["outputs", "forecasts", "checks"],
            a.check,
            a.bulletins,
        )
    except (OSError, ValueError) as err:
        print(err, file=sys.stderr)
        sys.exit(2)
