"""Rebuild SpaceWx-Bench from pinned Git blobs or a saved component set.

No HTTP requests, package imports, editing of input files or Git writes.
All inputs for recovery come from the prior public commits. In particular
the Article archive is never an input. Requires CPython 3.11 and zlib.
"""

import argparse
from hashlib import sha256
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import zipfile
import zlib

BASE = Path(__file__).resolve().parent
LIST = "7cc1642e071c38f535f2ed3454507244617330681fe42e38d84b92b8a0a3a50b"
EDITING = "de78d3beada5cd51753023b8ff9d9eb1a65483c734765f4a2d5f5156ac7093c7"
ARTICLE = "dbdbd61bb078fd168b47ad3ad26e0dde4341a5b68cf2a724460cb33b7cea6329"
LOCK = "8335a0f6f1af95d28627881a95921ad3a254f644af49eddccc081d99c4663a93"
ARCHIVE = "SpaceWx-Bench-Article.zip"
OLD = "SpaceWx-Bench-KDD-2027-Overleaf.zip"
EDITOR = "SpaceWx-Bench-KDD-2027-Editor.zip"
PDF = "SpaceWx-Bench-KDD-2027-preview.pdf"
SITE = "https://raw.githubusercontent.com/ZubinZhou/SpaceWx-Bench/"


def digest(b):
    return sha256(b).hexdigest()


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def sidecar(name, expected):
    # An autocrlf checkout may change the two small text files on disk.
    data = (BASE / name).read_bytes().replace(b"\r\n", b"\n")
    require(digest(data) == expected, "Changed " + name)
    return data


def plan():
    result = json.loads(sidecar("sources.json", LIST))
    members = result["members"]
    paths = [v["path"] for v in members.values()]
    require(len(members) == len(set(paths)) == 40, "Component list")
    require(all(ARCHIVE not in key for key in list(members) + paths), "Circular dependency")
    return result


def from_git(repo, commits, path):
    branch, name = path.split("/", 1)
    env = dict(os.environ, GIT_NO_LAZY_FETCH="1", GIT_TERMINAL_PROMPT="0",
               GIT_NO_REPLACE_OBJECTS="1", GIT_ALLOW_PROTOCOL="")
    args = ["git", "-C", str(repo), "cat-file", "blob", commits[branch] + ":" + name]
    proc = subprocess.run(args, env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    require(proc.returncode == 0, "Git needs the local blob for " + path)
    return proc.stdout


def from_mirror(folder, path):
    file = (folder / path).resolve()
    require(file.is_relative_to(folder.resolve()) and file.is_file(), "Missing " + path)
    require(file.stat().st_size < 32 * 1024 * 1024, "Oversize file " + path)
    return file.read_bytes()


def gather(fetch):
    p = plan()
    files = {}
    for name, item in sorted(p["members"].items()):
        data = fetch(item["path"])
        require(digest(data) == item["sha256"], "Changed " + item["path"])
        files[name] = data
    require(digest(files["MANIFEST.json"]) == LOCK, "Manifest")
    info = json.loads(files["MANIFEST.json"])
    with zipfile.ZipFile(io.BytesIO(files[info["prior"]])) as z:
        for key in p["from_evidence"]:
            require(key not in files, "Repeated " + key)
            files[key] = z.read(key)
    require(set(files) == {"MANIFEST.json"} | set(info["files"]), "Unexpected archive roster")
    for key, sig in info["files"].items():
        require(digest(files[key]) == sig, "Member mismatch " + key)
    return files


def pack(entries, *, retain_order=False):
    data = io.BytesIO()
    with zipfile.ZipFile(data, "w") as z:
        for key, b in (entries.items() if retain_order else sorted(entries.items())):
            info = zipfile.ZipInfo(key, (2026, 12, 15, 0, 0, 0))
            info.create_system = 3
            info.external_attr = 0o100644 << 16
            z.writestr(info, b, zipfile.ZIP_DEFLATED, 9)
    raw = data.getvalue()
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        require(z.testzip() is None and sorted(entries) == sorted(z.namelist()), "ZIP check")
        require(all(z.read(k) == b for k, b in entries.items()), "ZIP round trip")
    return raw


def original(source):
    with zipfile.ZipFile(io.BytesIO(source)) as z:
        require(len(set(z.namelist())) == len(z.namelist()) == 35, "Source roster")
        return {k: z.read(k) for k in z.namelist()}


def editor(source):
    parts = original(source)
    guide = sidecar("EDITING.md", EDITING)
    require(b"](README.md)" not in guide and ARTICLE.encode() in guide, "Editor guide")
    edited = pack({**parts, "README.md": guide}, retain_order=True)
    ready = original(edited)
    require([k for k in parts if parts[k] != ready[k]] == ["README.md"], "Source change")
    return edited


def rebuild(fetch):
    files = gather(fetch)
    article = pack(files)
    require(digest(article) == ARTICLE, "All members match but compressed archive bytes differ. "
            "Check CPython and zlib versions before using the published archive digest.")
    updated = editor(files[OLD])
    receipt = {
        "archive": digest(article), "source_inside_article": digest(files[OLD]),
        "editor": digest(updated), "pdf": digest(files[PDF]), "inputs": 40,
        "also_from_evidence": 5, "members": len(files), "reviewed": 34,
        "source_change": ["README.md"], "source_list": LIST,
    }
    return {ARCHIVE: article, EDITOR: updated, PDF: files[PDF]}, receipt


def write(out, result):
    # Nothing is written before the hashes and the manuscript comparison pass.
    data, receipt = result
    out.mkdir(parents=True)
    for k, v in data.items():
        with (out / k).open("xb") as dest:
            dest.write(v)
        require(digest((out / k).read_bytes()) == digest(v), "Output mismatch")
    with (out / "rebuilt.json").open("x", encoding="utf8", newline="\n") as dest:
        json.dump(receipt, dest, sort_keys=True, indent=2)
        dest.write("\n")
    return receipt


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--git", type=Path, help="Local checkout containing both pinned commits")
    mode.add_argument("--mirror", type=Path, help="Local folder with the listed files under main and full-materials")
    mode.add_argument("--list", action="store_true", help="Print the component paths, hashes and immutable URLs")
    parser.add_argument("out", nargs="?", type=Path)
    args = parser.parse_args()
    p = plan()
    if args.list:
        require(args.out is None, "No destination for --list")
        for entry in p["members"].values():
            branch, path = entry["path"].split("/", 1)
            print(entry["sha256"], entry["path"], SITE + p["commits"][branch] + "/" + path)
        return
    require(args.out is not None and not args.out.exists(), "Choose a new output folder")
    require(sys.version_info[:2] == (3, 11) and sys.implementation.name == "cpython", "CPython 3.11")
    if args.git:
        result = rebuild(lambda key: from_git(args.git, p["commits"], key))
    else:
        result = rebuild(lambda key: from_mirror(args.mirror, key))
    receipt = write(args.out, result)
    print("Checked with zlib", zlib.ZLIB_RUNTIME_VERSION)
    print(json.dumps(receipt, sort_keys=True, indent=2))


if __name__ == "__main__":
    main()
