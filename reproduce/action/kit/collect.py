"""Copy the public action tables, preserving the signature of the complete run."""

from hashlib import sha256
from pathlib import Path
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED
import argparse
import json

PIN = "247a8826e35ddd6d35e5608904e28c7baaf35599dcade50d7a85fb2b6ac9b166"
SIG = "fcf6b480e1230d29a69e15a911da2d097367e13f210aceb7995d1dc11d2507b8"


def check(ok, why):
    if not ok:
        raise ValueError(why)


def select(data):
    check(sha256(data).hexdigest() == PIN, "Unexpected result receipt")
    roster = json.loads(data)
    check(roster["signature"] == SIG and len(roster["files"]) == 59, "Study version")
    files = {
        k: v
        for k, v in roster["files"].items()
        if k.startswith(("results/", "choices/"))
        or k.endswith("/result.json")
        or k in {"checks.json", "forecasts/folds.csv", "forecasts/frozen.json"}
    }
    check(len(files) == 48, "Table inventory")
    return files | {"complete.json": PIN}


def read(path):
    with ZipFile(path) as archive:
        index = select(archive.read("complete.json"))
        check(
            len(index) == len(archive.infolist()) and set(index) == set(archive.namelist()),
            "Missing or duplicate table",
        )
        data = {k: archive.read(k) for k in index}
        check(all(sha256(data[k]).hexdigest() == s for k, s in index.items()), "Changed table")
        return data


def collect(root, out):
    index = select((root / "complete.json").read_bytes())
    with ZipFile(out, "x") as stream:
        for key, identity in sorted(index.items()):
            block = (root / key).read_bytes()
            check(sha256(block).hexdigest() == identity, "Stale table " + key)
            i = ZipInfo(key, (2026, 12, 15, 13, 0, 0))
            i.create_system = 3
            i.external_attr = 0o100644 << 16
            stream.writestr(i, block, compress_type=ZIP_DEFLATED, compresslevel=9)
    print(len(read(out)), "files. SHA-256", sha256(out.read_bytes()).hexdigest())


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("results", type=Path, help="Completed action replay or companions/action folder")
    p.add_argument("archive", type=Path, help="New ZIP file")
    args = p.parse_args()
    collect(args.results, args.archive)
