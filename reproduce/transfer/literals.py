"""Compare literal fields in all retained DAYPRE messages, without verification values.

Run with CPython 3.11 and two paths, the transfer study's inputs.zip and the
raw source root from its optional recovery. Only the selected DAYPRE members
of the IEM archive are used. Preserve the source terms in kit/SOURCES.md.
"""

import csv
import hashlib
import io
import json
from argparse import ArgumentParser
from pathlib import Path
from zipfile import ZipFile

EVENTS = "94c07b5ea50e6827ca7e677a5524203828ecd2c5b74711b0a5473811929f607c"


def require(value):
    if not value:
        raise ValueError("Source roster, message or literal fields differ")


def check(inputs, raw):
    with ZipFile(inputs) as z:
        data = z.read("events.csv")
    require(hashlib.sha256(data).hexdigest() == EVENTS)
    selected = {
        r["key"]: r
        for r in csv.DictReader(io.StringIO(data.decode("utf8")))
        if r["group"] == "DAYPRE"
    }
    require(len(selected) == 978)
    compared = 0
    equal = {"A_Fredericksburg": [], "A_Planetary": []}
    for name in ("DAYPRE_2023-12-29.zip", "DAYPRE.zip"):
        with ZipFile(raw / "iem" / name) as z:
            for item in z.infolist():
                payload = z.read(item)
                key = hashlib.sha256(payload).hexdigest()
                if key not in selected:
                    continue
                row = selected.pop(key)
                text = payload.decode("latin1").splitlines()
                require(text.count(":10cm_flux:") == 1)
                flux = list(map(int, text[text.index(":10cm_flux:") + 1].split()))
                require(flux == [int(row[k]) for k in ("f1", "f2", "f3")])
                for field in equal:
                    lines = [line for line in text if line.startswith(field + " ")]
                    require(len(lines) == 1)
                    other = list(map(int, lines[0].split()[1:]))
                    require(len(other) == 3)
                    if flux == other:
                        equal[field].append(dict(date=row["day"], values=flux, key=key))
                compared += 1
    require(not selected)
    return dict(checked=compared, matched=equal)


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("inputs", type=Path)
    parser.add_argument("raw", type=Path)
    opt = parser.parse_args()
    print(json.dumps(check(opt.inputs, opt.raw), indent=2, sort_keys=True))
