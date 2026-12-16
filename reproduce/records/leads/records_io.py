"""Read a fixed archive. This comparison uses the retained integer predictions."""

from pathlib import Path
from hashlib import sha256
import csv
import io
import json
import zipfile

ROOT = Path(__file__).resolve().parent
NAME = "SpaceWx-Bench-Records.zip"
PIN = "caae96368b06266abff10c6b421e4a7b508e170b20a700dbab0b82d39de03ecb"
PANELS = ("N96", "B01", "B13", "N15", "N24")
SCOPES = ("triples", "calendar")
RATES = (0, 1, 5, 10, 25, 100)


def check(condition, message):
    if not condition:
        raise ValueError(message)


def csv_in(b):
    return list(csv.DictReader(io.StringIO(b.decode("utf8"), newline="")))


def csv_out(rows):
    f = io.StringIO(newline="")
    writer = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return f.getvalue().encode()


def text_json(v):
    return (json.dumps(v, indent=2, sort_keys=True, allow_nan=False) + "\n").encode()


def leads(panel):
    return ("pooled", 7, 31, 55) if panel.startswith("B") else ("pooled", 21, 45, 69)


def load(path):
    raw = path.read_bytes()
    check(sha256(raw).hexdigest() == PIN, "Please supply the fixed " + NAME)
    with zipfile.ZipFile(io.BytesIO(raw)) as old:
        expected = json.loads(old.read("inputs.json"))
        inputs = old.read("inputs.zip")
        archive = old.read("tables.zip")
    data = {}
    with zipfile.ZipFile(io.BytesIO(inputs)) as z:
        for panel in [*PANELS, "target"]:
            member = "target.csv" if panel == "target" else panel + "-base.csv"
            b = z.read(member)
            check(sha256(b).hexdigest() == expected[member], member)
            data[panel] = csv_in(b)
    with zipfile.ZipFile(io.BytesIO(archive)) as z:
        for key in [
            "mechanisms/solar_curves",
            "primary/stress",
            "primary/grid",
            "mechanisms/mechanisms",
            "years/same_loss",
        ]:
            data[key] = csv_in(z.read(key + ".csv"))
    return data


def fixed_data(data):
    # The published counts are for the original services, dates and outcome versions.
    groups = {}
    for r in data["mechanisms/solar_curves"]:
        key = r["panel"], r["scope"]
        line = groups.setdefault(key, [])
        check(int(r["k"]) == len(line), "published integer budget")
        line.append((int(r["T2"]), int(r["P2"]), int(r["singles2"])))
    check(
        set(groups) == {(p, s) for s in SCOPES for p in PANELS},
        "published panel roster",
    )
    return groups
