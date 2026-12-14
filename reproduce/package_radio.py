"""Rebuild the independent SpaceWx-Bench radio flux kit from source."""

from argparse import ArgumentParser
from hashlib import sha256
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

ROOT = Path(__file__).resolve().parents[1]
PREFIX = "SpaceWx-Bench-Radio"
SHARED = """LICENSE experiments/dispatch/history.json experiments/flare/data/peaks.csv
reproduce/package_radio.py""".split()
STUDY = """
archive.py audit_inputs.py audit_scores.py audit_window.py before.py curate.py decisions.py
earlier.py fit_models.py fit_opening.py grid.py information.py intervals.py online.py
opening.py panel.py profiles.py raw_review.py read_report.py reference.py replay.py score.py
source.py starter.py stream.py submit.py test_submit.py timing.py views.py
README.md accounting.md curation.md evidence.md identity.md information.md protocol.md rsga.md
sources.md timing.md window.md requirements.txt archive.json freeze.json
data/documents.csv data/values.csv data/report.csv data/daily.csv data/context.csv
sealed/models.json.gz sealed/predictions.csv sealed/seal.json
shifted/models.json.gz shifted/predictions.csv shifted/seal.json
""".split()


def digest(buf):
    return sha256(buf).hexdigest()


def build(out):
    payload = {}
    for tag in SHARED + ["experiments/radio/" + p for p in STUDY]:
        path = ROOT / tag
        if (
            not path.is_file()
            or not path.resolve().is_relative_to(ROOT)
            or path.is_symlink()
            or tag in payload
        ):
            raise ValueError(tag)
        payload[tag] = path.read_bytes()
    payload["README.md"] = b"""# SpaceWx-Bench D6

Forecast observed 10.7 cm solar radio flux at 24, 48 and 72 hours.
See [the task](experiments/radio/README.md) for the one-row-at-a-time entry
interface, scoring rules and important limitations.

Use Python 3.11 and NumPy 2.2.6 in the extracted directory.

~~~sh
python -B experiments/radio/replay.py --out run
~~~

The offline replay verifies 202 files. The reference model parameters and
the 19:30 UTC sensitivity fits are included. See [results](experiments/radio/evidence.md)
and the [data credits and optional reconstruction](experiments/radio/sources.md).

This kit contains numerical derivatives and archive metadata. Credit NOAA
NWS SWPC, NOAA NCEI, the US Air Force, the Canadian solar radio flux program,
Iowa State University IEM and [Camporeale (2025)](https://doi.org/10.5281/zenodo.16620803)
([CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)). Retain the data
credits. The MIT license covers project code.
"""
    payload["SHA256SUMS"] = "".join(
        digest(b) + "  " + name + "\n" for name, b in sorted(payload.items())
    ).encode()
    with ZipFile(out, "x") as archive:
        for path, buf in sorted(payload.items()):
            spec = ZipInfo(PREFIX + "/" + path, (2026, 12, 14, 0, 0, 0))
            spec.create_system = 3
            spec.external_attr = 0o100644 << 16
            archive.writestr(spec, buf, compress_type=ZIP_DEFLATED, compresslevel=9)
    with ZipFile(out) as check:
        if (
            check.testzip()
            or len(check.namelist()) != len(payload)
            or any(check.read(PREFIX + "/" + k) != b for k, b in payload.items())
        ):
            raise ValueError("Archive integrity")
    print("Radio kit", len(payload), out.stat().st_size, digest(out.read_bytes()))


if __name__ == "__main__":
    p = ArgumentParser(description=__doc__)
    p.add_argument("--out", type=Path, required=True)
    build(p.parse_args().out)
