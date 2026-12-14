"""Rebuild the self-contained numerical D2 task, using only listed file bytes."""

from argparse import ArgumentParser
from hashlib import sha256
import json
from pathlib import Path
from zipfile import ZipFile, ZipInfo

ROOT = Path(__file__).resolve().parents[1]
PREFIX = "SpaceWx-Bench-Refresh/"
TASK = "experiments/refresh/"
SHARED = """
LICENSE
experiments/continuity/protocol.md
experiments/continuity/version.json
experiments/entry/protocol.md
experiments/streams/protocol.md
experiments/magnet/training-label-provenance.json
experiments/dst-history/lock.json
reproduce/package_refresh.py
""".split()
START = """# SpaceWx-Bench · D2 updates

Which input should a service update when the same decision must serve
Dst, Kp, a new disturbance and any disturbance? Try the example in an
empty output folder using Python 3.11, with no external packages.

~~~sh
python -IBS experiments/refresh/play.py example
~~~

Start with [the task](experiments/refresh/README.md), read [the results](experiments/refresh/evidence.md)
or [enter a predictor](experiments/refresh/entry.md). [The study guide](experiments/refresh/raw.md)
explains how to use the numeric models and reconstruct scores from provider archives.
Two packages are sufficient for the complete offline table replay.

~~~sh
python -m pip install --only-binary :all: --require-hashes --no-deps -r experiments/refresh/requirements.txt
python -B experiments/refresh/replay.py full --strict
~~~

**For historical research.** This experiment uses processed data and an
assumed delay. It cannot demonstrate real-time performance. Credit NASA
GSFC SPDF and the OMNI teams, WDC for Geomagnetism, Kyoto, contributing
observatories, GFZ, NOAA and the MagNet teams. Read the [source notices and
use limits](experiments/refresh/sources.md) before use. This package
does not include raw observations. Project code carries the MIT license.
"""
POINTER = """# Earlier MagNet study

The input transfer uses only historical wind, under the earlier version
restrictions. See the [prior project study and provenance](https://github.com/ZubinZhou/SpaceWx-Bench/tree/93ac0f83aabb0e553ccb3c028263e71ed3ab887e/experiments/magnet)
and the [related paired-feed design](../streams/protocol.md). This offline
pointer replaces the earlier study's own entry page in the standalone kit.
"""


def digest(b):
    return sha256(b).hexdigest()


def build(out):
    files = {}
    spec = json.loads((ROOT / TASK / "freeze.json").read_bytes())
    plan = {TASK + key: h for key, h in spec["files"].items()}
    for name in [*SHARED, TASK + "freeze.json", *plan]:
        src = ROOT / name
        if (
            src.is_symlink()
            or not src.is_file()
            or ".." in name
            or "\\" in name
            or name in files
            or src.resolve() != ROOT / name
            or not src.resolve().is_relative_to(ROOT)
            or (name in plan and not src.resolve().is_relative_to(ROOT / TASK))
        ):
            raise ValueError(name)
        raw = src.read_bytes()
        if name in plan and digest(raw) != plan[name]:
            raise ValueError("Unexpected input " + name)
        files[name] = raw
    files["README.md"] = START.encode()
    files["experiments/magnet/README.md"] = POINTER.encode()
    files["SHA256SUMS"] = "".join(
        digest(b) + "  " + key + "\n" for key, b in sorted(files.items())
    ).encode()
    with ZipFile(out, "x") as z:
        for key, b in sorted(files.items()):
            info = ZipInfo(PREFIX + key, (2026, 12, 14, 0, 0, 0))
            info.create_system = 3
            info.external_attr = 0o100644 << 16
            z.writestr(info, b)
    with ZipFile(out) as z:
        if (
            z.testzip()
            or len(z.namelist()) != len(files)
            or any(b != z.read(PREFIX + key) for key, b in files.items())
        ):
            raise ValueError("Archive checksum")
    print(len(files), out.stat().st_size, digest(out.read_bytes()))


if __name__ == "__main__":
    p = ArgumentParser(description=__doc__)
    p.add_argument("--out", type=Path, required=True)
    build(p.parse_args().out)
