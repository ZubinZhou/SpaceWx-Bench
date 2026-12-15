"""Deterministic reconstruction from the published code and materials checkouts."""
from argparse import ArgumentParser
from hashlib import sha256
import json
from pathlib import Path
from zipfile import ZipInfo, ZipFile

HERE = Path(__file__).resolve().parent
EDITION = "audit-20261215"
CURRENT = "SpaceWx-Bench-KDD.zip"
SIX = "SpaceWx-Bench-Six.zip"
SMALL = "SpaceWx-Bench-Audit.zip"
PDF = "SpaceWx-Bench-KDD-2027-preview.pdf"
SOURCE = "SpaceWx-Bench-KDD-2027-Overleaf.zip"
MANIFEST = "MANIFEST.json"
STUDIES = {
    SIX: "e21fe303ba9137c90dc187a2eb490052756dad178fec0e779e08cd3ad7d736a3",
    SMALL: "fe48359b13d89e877380c4015979d52176781596c5c037c59862a0ccce434970",
}
INPUTS = {
    "prior_main": "4ab4717843a124944a882cea962a1a03dfbf809d",
    "prior_materials": "3f13861f95c139ca384033ead21cf374f8fb8119",
    "study_main": "60614884e08838d7b5464dcede03fc1e8ec22a2f",
    "study_materials": "92b30fea804bae668522ddcf06ad92cacf47aa97",
}
CODE = {"README.md", "EVIDENCE.md", "SOURCES.md", "LICENSE", "requirements.txt",
        "check.py", "quick.py", "claims.py", "rebuild.py", "reader.py", "displays.py",
        "explore.py", "reader-template.txt", "check_review_pdf.py"}
PAPER = {PDF, SOURCE, "Start-here.html"}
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
        paths[SIX] = base / "fractions/paper" / SIX
        paths[SMALL] = base / "audit" / SMALL
        paths.update({name: base / "audit/paper" / name for name in PAPER})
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
    changed = sorted(name for name in FILES if expected.get("files", {}).get(name) != actual["files"][name])
    need(actual == expected, "Unexpected edition or different files " + str(changed))
    return sha256(raw).hexdigest()


def write(archive, data):
    with ZipFile(archive, "x") as z:
        for k, content in sorted(data.items()):
            entry = ZipInfo(k, (2026, 12, 15, 10, 0, 0))
            entry.create_system = 3
            entry.external_attr = 0o100644 << 16
            z.writestr(entry, content)


def rebuild(archive, paths, manifest):
    identity = verify(paths, manifest)
    data = {k: p.read_bytes() for k, p in paths.items()}
    data[MANIFEST] = manifest.read_bytes()
    need(sha256(data[MANIFEST]).hexdigest() == identity, "Changed manifest")
    need({k: sha256(v).hexdigest() for k, v in data.items() if k != MANIFEST} ==
         json.loads(data[MANIFEST])["files"], "Changed before writing")
    write(archive, data)
    print("ZIP SHA-256", digest(archive))


if __name__ == "__main__":
    arg = ArgumentParser(description=__doc__)
    arg.add_argument("archive", type=Path, help="New output ZIP")
    arg.add_argument("--materials", type=Path, help="Root of the matching full-materials checkout")
    options = arg.parse_args()
    rebuild(options.archive, inputs(HERE, options.materials), HERE / MANIFEST)
