"""Shared identifiers, portable serialization and fail-closed input loading."""

import csv
import hashlib
import io
import json
import zipfile
from datetime import date, timedelta
from fractions import Fraction
from pathlib import Path

HERE = Path(__file__).resolve().parent
D = date.fromisoformat
DAY = timedelta(days=1)
RATES = (0, 1, 5, 10, 25, 100)
CLOCKS = ("earlier", "recent", "printed")
PANELS = ("N96", "B01", "B13", "N15", "N24")
SCOPES = ("triples", "calendar")
HOURS = (21, 45, 69)
FULL = tuple(range(2, 14))
US_NAMES = ("x", "f", "half", "trend", "direction", "H", "H_plus", "G", "G_plus")
GB_NAMES = ("0", "2", "4", "7", "10", "13", "50")
RIDGE = tuple(m + s for m in "HPGQ" for s in ("", "_plus"))
US_SCALE = 10**10
US_STEP = RIDGE[::2]
FIRST = D("2022-01-01")
STOP = D("2026-01-01")
F = Fraction


def require(ok, message):
    if not ok:
        raise ValueError(str(message))


def sha(b):
    return hashlib.sha256(b).hexdigest()


def locked():
    raw = (HERE / "lock.json").read_bytes()
    require(
        sha(raw) == "267aaf77d1a79b3696568ce7e76a681b2fe7b81f1ccb0652ac570e29a82b296b",
        "design lock",
    )
    record = json.loads(raw)
    require(sha((HERE / "DESIGN.md").read_bytes()) == record["design"], "design")
    return record


def dump(obj):
    return (
        json.dumps(obj, ensure_ascii=False, indent=2, sort_keys=True, allow_nan=False)
        + "\n"
    ).encode()


def write(path, b):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as f:
        f.write(b)
    return sha(b)


def number(x, d=1, places=9):
    return f"{float(x / d):.{places}f}"


def csv_in(b):
    return list(csv.DictReader(io.StringIO(b.decode("utf-8"), newline=""), strict=True))


def csv_out(rows):
    f = io.StringIO(newline="")
    keys = None
    for row in rows:
        if keys is None:
            keys = tuple(row)
            w = csv.DictWriter(f, keys, lineterminator="\n")
            w.writeheader()
        require(tuple(row) == keys, "inconsistent columns")
        w.writerow(row)
    require(keys is not None, "empty table")
    return f.getvalue().encode()


def pack(parts):
    stream = io.BytesIO()
    with zipfile.ZipFile(stream, "w") as z:
        for k, b in sorted(parts.items()):
            obj = zipfile.ZipInfo(k, (2026, 12, 16, 0, 0, 0))
            obj.create_system = 3
            obj.external_attr = 0o100644 << 16
            z.writestr(obj, b, compress_type=zipfile.ZIP_BZIP2, compresslevel=9)
    return stream.getvalue()


def archive(raw):
    return zipfile.ZipFile(io.BytesIO(raw))


def original():
    b = (HERE / "SpaceWx-Bench-Records.zip").read_bytes()
    require(sha(b) == locked()["study"], "fixed record study")
    return archive(b)


def observations(names):
    with original() as z:
        digest = json.loads(z.read("inputs.json"))
        with archive(z.read("inputs.zip")) as data:
            for name in names:
                b = data.read(name + ".csv")
                require(sha(b) == digest[name + ".csv"], name)
                yield csv_in(b)


def old_tables(names):
    with original() as z, archive(z.read("tables.zip")) as tab:
        for name in names:
            yield csv_in(tab.read(name + ".csv"))


def old_grid():
    b = (HERE / "decisions.csv").read_bytes()
    require(sha(b) == locked()["lead_grid"], "original grid")
    return csv_in(b)


def us_source():
    pin = json.loads((HERE / "sources.json").read_bytes())
    b = (HERE / "us.zip").read_bytes()
    require(sha(b) == pin["us_zip"], "US control forecasts")
    with archive(b) as z:
        require(sorted(z.namelist()) == sorted(pin["us_files"]), "US member names")
        files = {k: z.read(k) for k in z.namelist()}
    require({k: sha(v) for k, v in files.items()} == pin["us_files"], "US inputs")
    return {k[:-4]: csv_in(v) for k, v in files.items()}


def years(clock):
    return range(2015, 2023) if clock == "earlier" else range(2024, 2027)


def quarters():
    for y in range(2023, 2026):
        for i in range(4):
            start = date(y, 3 * i + 1, 1)
            end = date(y + int(i == 3), (3 * i + 3) % 12 + 1, 1)
            yield f"{y}Q{i + 1}", start, end
