"""Recover the revision with two history rules without executing downloaded code.

Place the supplied recovery.json beside this file. For CPython 3.11.
Use --fetch to retrieve the fixed public components over HTTPS. Without it
only files already stored under the specified directory are used.
"""

import argparse
import hashlib
import json
import re
import time
import urllib.error
import urllib.request
from pathlib import Path
from zipfile import ZIP_STORED, ZipFile, ZipInfo

RECORD = "1f34f3924265911e8d113a3549fdbefaf474969fad49fbcba8c6a2c6d5caf7af"
BUNDLE = "746a70b1bce20f80b62b84c641da57ec2917f293c7d65a9de127915c9ca45ec4"
ORIGIN = "https://raw.githubusercontent.com/ZubinZhou/SpaceWx-Bench/"
OLD = "full-materials/companions/action/paper/SpaceWx-Bench-KDD.zip"


class Direct(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        raise ValueError("Unexpected redirect")


def require(test, message):
    if not test:
        raise ValueError(message)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def read_plan(file):
    data = file.read_bytes()
    require(sha(data) == RECORD, "Expected the exact bytes of recovery.json")
    plan = json.loads(data)
    require(len(plan["components"]) == 29 and plan["sha256"] == BUNDLE, "Wrong object")
    return plan


def retrieve(url, n):
    opener = urllib.request.build_opener(Direct)
    for i in range(3):
        try:
            with opener.open(url, timeout=75) as response:
                require(response.status == 200 and response.geturl() == url, "Unexpected response")
                return response.read(n + 1)
        except urllib.error.HTTPError as exc:
            if exc.code < 500 or i == 2:
                raise
        except (urllib.error.URLError, TimeoutError):
            if i == 2:
                raise
        time.sleep(2 * (i + 1))


def check(data, item):
    require(len(data) == item["bytes"] and sha(data) == item["sha256"], "Component hash mismatch")


def restore(plan, root, fetch):
    package = {}
    root = root.resolve()
    if fetch:
        root.mkdir(exist_ok=True, parents=True)
    for rel, item in plan["components"].items():
        url, n = item["url"], item["bytes"]
        require(
            re.fullmatch(re.escape(ORIGIN) + r"[0-9a-f]{40}/[a-zA-Z0-9._/-]+", url), "Public URL"
        )
        require(url.endswith("/" + rel.split("/", 1)[1]), "Unexpected path")
        file = root / rel
        require(file.resolve() == file and file.is_relative_to(root), "Unexpected destination")
        if fetch and not file.exists():
            data = retrieve(url, n)
            check(data, item)
            file.parent.mkdir(exist_ok=True, parents=True)
            with file.open("xb") as fp:
                fp.write(data)
        require(file.is_file() and file.stat().st_size == n, "Missing or incorrect file " + rel)
        check(file.read_bytes(), item)
        name = "US-and-six-task-evidence.zip" if rel == OLD else file.name
        require(name not in package, "Duplicate entry")
        package[name] = (file, item)
    return package


def build(items, dest):
    with ZipFile(dest, "x", compression=ZIP_STORED) as z:
        for name, (file, item) in sorted(items.items()):
            buf = file.read_bytes()
            check(buf, item)
            member = ZipInfo(name, (2026, 12, 16, 0, 0, 0))
            member.create_system = 3
            member.external_attr = 0o100644 << 16
            z.writestr(member, buf)
    require(sha(dest.read_bytes()) == BUNDLE, "Reconstruction mismatch")
    print("Verified", dest, BUNDLE)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("components", type=Path, help="New folder or existing input tree")
    parser.add_argument("out", type=Path, help="New output ZIP")
    parser.add_argument("--fetch", action="store_true", help="Retrieve missing public files")
    args = parser.parse_args()
    require(not args.out.exists(), "Choose a new output path")
    saved = read_plan(Path(__file__).with_name("recovery.json"))
    build(restore(saved, args.components, args.fetch), args.out)
