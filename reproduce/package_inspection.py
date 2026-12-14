"""Build the inspection kit using only tracked code and numerical archive tables."""

import argparse
from hashlib import sha256
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

ROOT = Path(__file__).resolve().parents[1]
PREFIX = "SpaceWx-Bench-Inspection"
FILES = """
LICENSE
reproduce/bulletins.py
reproduce/value_rules.py
reproduce/package_inspection.py
experiments/vintages/precision.md
experiments/vintages/precision.py
experiments/vintages/messages.csv
experiments/kp/panel.json
experiments/kp/later.json
experiments/kp/data/observations.csv
experiments/kp/data/updates.csv
experiments/kp/data-2026/observations.csv
experiments/kp/data-2026/updates.csv
experiments/flare/panel.json
experiments/flare/data/days.csv
experiments/flare/forecasts.csv
""".split()
CODE = """README.md protocol.md budgets.md audit.py bound.py budget.py cases.py check_budget.py
example.py followup.py proof.py reconstruct.py replay.py study.py submit.py test_inspection.py""".split()


def digest(b):
    return sha256(b).hexdigest()


def build(path):
    data = {}
    for k in FILES + ["experiments/inspection/" + f for f in CODE]:
        p = ROOT / k
        if not p.is_file() or p.is_symlink():
            raise ValueError(k)
        data[k] = p.read_bytes()
    data["README.md"] = b"""# SpaceWx-Bench inspection exercise

[Questions, tasks, results and credits](experiments/inspection/README.md)

From this directory, use Python 3.11 in a terminal.

~~~sh
python -IBS experiments/inspection/replay.py --out inspection-run
~~~

Inspect the initial intervals, signed differences and exact minima in
~~~text
inspection-run/primary/panels.csv
~~~

The bundle includes numerical derivatives from NOAA SWPC and NCEI, Iowa
Environmental Mesonet and [GFZ](https://doi.org/10.5880/Kp.0001). See the
[attribution and transformation notes](https://github.com/ZubinZhou/SpaceWx-Bench/blob/1926f5d66d9e1452328c0896b4782cc6d1bf1730/docs/UPDATE-SOURCES.md).
The MIT license covers code. Keep the credits with the data.
"""
    data["SHA256SUMS"] = "".join(
        digest(v) + "  " + k + "\n" for k, v in sorted(data.items())
    ).encode()
    with ZipFile(path, "x") as z:
        for k, v in sorted(data.items()):
            info = ZipInfo(PREFIX + "/" + k, (2026, 12, 14, 0, 0, 0))
            info.create_system = 3
            info.external_attr = 0o100644 << 16
            z.writestr(info, v, compress_type=ZIP_DEFLATED, compresslevel=9)
    with ZipFile(path) as z:
        if z.testzip() or any(z.read(PREFIX + "/" + k) != v for k, v in data.items()):
            raise ValueError("Contents")
    print("Inspection kit", len(data), path.stat().st_size, digest(path.read_bytes()))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out", required=True, type=Path)
    build(p.parse_args().out)
