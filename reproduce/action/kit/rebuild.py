"""Deterministic reconstruction from the published code and materials checkouts."""

from argparse import ArgumentParser
from hashlib import sha256
import json
from pathlib import Path
from zipfile import ZipInfo, ZipFile

HERE = Path(__file__).resolve().parent
EDITION = "action-20261215"
CURRENT = "SpaceWx-Bench-KDD.zip"
PRIOR = "Preceding-evidence.zip"
TABLES = "Action-tables.zip"
SMALL = "SpaceWx-Bench-Action.zip"
PDF = "SpaceWx-Bench-KDD-2027-preview.pdf"
SOURCE = "SpaceWx-Bench-KDD-2027-Overleaf.zip"
MANIFEST = "MANIFEST.json"
STUDIES = {
    PRIOR: "9f1167fa42f0baadab6b3b9636187688e405427719c56386731f41117d5f56ce",
    SMALL: "846429f87401ee426e7317f982f60a867740eff4cf53bad4551154e3f58176d0",
}
INPUTS = {
    "prior_main": "c5e5ed174986b172807bd60571cfe58f1da08859",
    "prior_materials": "26196786edba3564ddf8366a3183378a9ada89e0",
    "study_main": "201813e7206168364f378347103df1b48e67fda5",
    "study_materials": "425a7799814a8061468a4c4bcdcb82a35510a338",
}
CODE = {
    "README.md",
    "EVIDENCE.md",
    "SOURCES.md",
    "LICENSE",
    "requirements.txt",
    "check.py",
    "claims.py",
    "rebuild.py",
    "collect.py",
    "evidence.py",
    "selection.py",
    "quick.py",
    "matching.py",
    "verify_matching.py",
    "exercise.py",
    "check_entry.py",
    "forecast.awk",
    "two-reports.csv",
    "reader.py",
    "reader.html.in",
    "plots.py",
    "check_review_pdf.py",
}
PAPER = {PDF, SOURCE, TABLES, "Start-here.html"}
FILES = CODE | PAPER | set(STUDIES)


def need(ok, why):
    if not ok:
        raise ValueError(why)


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def inputs(root=HERE, materials=None):
    paths = {name: root / name for name in FILES}
    if materials is not None:
        base = materials / "companions"
        paths[PRIOR] = base / "audit/paper" / CURRENT
        paths[SMALL] = base / "action" / SMALL
        paths.update({name: base / "action/paper" / name for name in PAPER})
    return paths


def describe(paths):
    need(set(paths) == FILES, "Incorrect input inventory")
    files = {}
    for k, p in sorted(paths.items()):
        need(p.is_file() and not p.is_symlink(), f"Expected regular file {p}")
        files[k] = digest(p)
    need(files.items() >= STUDIES.items(), "Unexpected study archive")
    return dict(edition=EDITION, files=files, sources=INPUTS)


def verify(paths, manifest):
    need(manifest.is_file() and not manifest.is_symlink(), "Missing manifest")
    raw = manifest.read_bytes()
    expected = json.loads(raw)
    actual = describe(paths)
    changed = sorted(
        name for name in FILES if expected.get("files", {}).get(name) != actual["files"][name]
    )
    need(actual == expected, "Unexpected edition or different files " + str(changed))
    return sha256(raw).hexdigest()


def write(archive, data):
    with ZipFile(archive, "x") as z:
        for k, content in sorted(data.items()):
            entry = ZipInfo(k, (2026, 12, 15, 13, 0, 0))
            entry.create_system = 3
            entry.external_attr = 0o100644 << 16
            z.writestr(entry, content)


def rebuild(archive, paths, manifest):
    identity = verify(paths, manifest)
    data = {k: p.read_bytes() for k, p in paths.items()}
    data[MANIFEST] = manifest.read_bytes()
    need(sha256(data[MANIFEST]).hexdigest() == identity, "Changed manifest")
    need(
        {k: sha256(v).hexdigest() for k, v in data.items() if k != MANIFEST}
        == json.loads(data[MANIFEST])["files"],
        "Changed before writing",
    )
    write(archive, data)
    print("ZIP SHA-256", digest(archive))


if __name__ == "__main__":
    arg = ArgumentParser(description=__doc__)
    arg.add_argument("archive", type=Path, help="New output ZIP")
    arg.add_argument("--materials", type=Path, help="Root of the matching full-materials checkout")
    options = arg.parse_args()
    rebuild(options.archive, inputs(HERE, options.materials), HERE / MANIFEST)
