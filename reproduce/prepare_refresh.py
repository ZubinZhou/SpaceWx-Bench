"""Prepare a separate parameter-study directory with the order-aware audit.
Keep the published source intact. Use the ordinary kit for offline replay.
"""

import argparse
import json
from pathlib import Path
import shutil
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from recheck_refresh import require, sha, stage


LOCKS = {
    "dst-history/lock.json": "df07e9446e62fad61617004a2942e798a4b71003700963a4b3ab7698389e7d73",
    "dst-history/decision/lock.json": "91a8d9b1e9e1a01b1c99a5d6360b12c4455e638d38d26ef651a945762a8933b4",
    "continuity/version.json": "68f722d4755cf7a6f1a3ee8d535640fd72ce99f276ca0eb349193b69f985cc56",
}


def prepare(src, dest):
    require(not dest.is_relative_to(src.parent), "Use a new directory outside experiments")
    meta = src / "freeze.json"
    require(sha(meta) == "151bb5d38315c61665f6e69645509e7c755869947b61f3f704adc573f5dd7b12",
            "Unexpected freeze")
    files = json.loads(meta.read_bytes())["files"]
    for root, entries in ((src, files), (src.parent, LOCKS)):
        for key, identity in entries.items():
            path = root / key
            require(path.resolve().is_relative_to(root) and sha(path) == identity, key)
    dest.mkdir(parents=True)
    for key in LOCKS:
        (dest / key).parent.mkdir(exist_ok=True, parents=True)
        shutil.copyfile(src.parent / key, dest / key)
    target = dest / "refresh"
    record = stage(src, target)
    for key, digest in files.items():
        new = target / key
        if key.startswith("data/") or key.endswith(".txt"):
            new.parent.mkdir(exist_ok=True, parents=True)
            shutil.copyfile(src / key, new)
        require(sha(new) == (record["recheck"] if key == "audit_tables.py" else digest), key)
    with (dest / "verifier.json").open("x", encoding="ascii", newline="\n") as f:
        f.write(json.dumps(record, indent=2, sort_keys=True) + "\n")
    print("Use the prepared research.py for the parameter study only.", record)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("source", type=Path)
    p.add_argument("dest", type=Path)
    a = p.parse_args()
    prepare(a.source.resolve(), a.dest.resolve())
