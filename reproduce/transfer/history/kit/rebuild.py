"""Rebuild the transfer edition from public files without installing dependencies."""

import json
from argparse import ArgumentParser
from hashlib import sha256
from pathlib import Path
from zipfile import ZIP_STORED, ZipFile, ZipInfo

HERE = Path(__file__).resolve().parent
EDITION = "history-20261216"
CURRENT = "SpaceWx-Bench-KDD.zip"
PREVIOUS = "US-and-six-task-evidence.zip"
NEW = "SpaceWx-Bench-Transfer.zip"
TABLES = "Transfer-tables.zip"
PDF = "SpaceWx-Bench-KDD-2027-preview.pdf"
SOURCE = "SpaceWx-Bench-KDD-2027-Overleaf.zip"
WEB = "Explore.html"
MANIFEST = "MANIFEST.json"
STUDY_FILES = {NEW, TABLES, WEB}
PAPER = {PDF, SOURCE}
CODE = {
    "ASOF.md",
    "HISTORY.md",
    "PLAN.md",
    "asof.py",
    "check_history.py",
    "history.py",
    "issue.sql",
    "recorded.json",
    "score.sql",
    "README.md",
    "EVIDENCE.md",
    "SOURCES.md",
    "LICENSE",
    "requirements.txt",
    "rebuild.py",
    "check.py",
    "article.py",
    "new_model.py",
    "clock.py",
    "check_clock.py",
    "CLOCKS.md",
    "check_review_pdf.py",
}
FILES = CODE | PAPER | STUDY_FILES | {PREVIOUS}
INPUTS = {
    "first_transfer_kit": "61c3e7a784af399d6dea45f68a8ff3e337cea11d",
    "first_transfer_paper": "7471f9eae5f5f4f5cbaca84cea12bf6dca3b030c",
    "study": "11a6eea98f69436742c511d6562056a049e52842",
    "records": "63e1e03b4765c14c0ad3e0ba12220c9cc70fb1a4",
    "previous_code": "8d108f01b985c4949d6e6893e41e4f21548d6e35",
    "previous_materials": "7743bdc45186a72309051e489be3d9dbb82b9132",
}
LOCKS = {
    PREVIOUS: "8a6f4a88fb8db52d344452f394e09d9145ea6f7d98471cc808bc7b109bc8fa76",
    NEW: "7bf9ef6263d9b26c83a1bbad9423673c5539b22b2e1849d261b309790db2c5d0",
    TABLES: "0a4ceb6ed23f88101f349389311463c3ac569cdd1ca2afbae322675d63ef2e0a",
    WEB: "a349ab03b9e7436d10924d389277da2883bd163248f1460dbd1dce8af8f4025d",
}


def need(ok, message):
    if not ok:
        raise ValueError(message)


def digest(f):
    h = sha256()
    with f.open("rb") as fp:
        for block in iter(lambda: fp.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def inputs(root=HERE, materials=None):
    paths = {k: root / k for k in FILES}
    if materials is not None:
        base = materials / "companions"
        for k in PAPER:
            paths[k] = base / "transfer" / "history" / "paper" / k
        for k in STUDY_FILES:
            paths[k] = base / "transfer" / k
        paths[PREVIOUS] = base / "action" / "paper" / CURRENT
    return paths


def inventory(paths):
    need(set(paths) == FILES, "File roster")
    files = {k: digest(p) for k, p in paths.items()}
    need(all(files[k] == v for k, v in LOCKS.items()), "Wrong study or predecessor")
    return {"edition": EDITION, "parents": INPUTS, "files": files}


def verify(paths, manifest):
    observed = inventory(paths)
    ref = json.loads(manifest.read_bytes())
    need(
        set(ref) == {"edition", "parents", "files"} and observed == ref,
        "Files differ from manifest",
    )
    return ref


def rebuild(target, paths, manifest):
    reference = verify(paths, manifest)
    with ZipFile(target, "x") as z:
        for k, src in sorted({**paths, MANIFEST: manifest}.items()):
            payload = src.read_bytes()
            if k != MANIFEST:
                need(
                    sha256(payload).hexdigest() == reference["files"][k],
                    "Changed while rebuilding",
                )
            else:
                need(json.loads(payload) == reference, "Changed manifest")
            info = ZipInfo(k, (2026, 12, 16, 0, 0, 0))
            info.create_system = 3
            info.external_attr = 0o100644 << 16
            z.writestr(info, payload, compress_type=ZIP_STORED)
    with ZipFile(target) as z:
        need(
            len(z.infolist()) == len(FILES) + 1 and z.testzip() is None,
            "Incomplete file",
        )
    return digest(target)


if __name__ == "__main__":
    p = ArgumentParser(description=__doc__)
    p.add_argument("output", type=Path)
    p.add_argument(
        "--materials",
        type=Path,
        help="Base directory of full-materials for a separate checkout",
    )
    args = p.parse_args()
    print(rebuild(args.output, inputs(materials=args.materials), HERE / MANIFEST))
