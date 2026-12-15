"""Exercise the complete recovery and negative cases, with no article input."""
import argparse
from hashlib import sha256
import io
import json
from pathlib import Path
import subprocess
import sys
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import rebuild

EDITOR = "221d3e9b507fe04d13f6185e8a9a869f410570befadc21055430ada03ae7f4f8"
ARTICLE = "dbdbd61bb078fd168b47ad3ad26e0dde4341a5b68cf2a724460cb33b7cea6329"
PDF = "ab7c94389bde37ea61654627e03677aacaa172d681a3f6be4a1b3adfb9ecbdb9"


def check(ok, label):
    if not ok:
        raise RuntimeError(label)


def run(args):
    hashes = {}
    response = subprocess.check_output([sys.executable, "-IBS", str(HERE/"rebuild.py"), "--list"])
    for line in response.decode().splitlines():
        sig, key, url = line.split()
        check(key not in hashes and key.split("/", 1)[1] in url and url.startswith("https://"), "index")
        hashes[key] = sig
    check(len(hashes) == 40 and all("Article.zip" not in k for k in hashes), "disjoint files")
    blobs = {}
    for key, sig in hashes.items():
        if args.git:
            b = rebuild.from_git(args.git, rebuild.plan()["commits"], key)
        else:
            b = rebuild.from_mirror(args.mirror, key)
        check(sha256(b).hexdigest() == sig, key)
        blobs[key] = b
    result, summary = rebuild.rebuild(blobs.__getitem__)
    for name, h in ((rebuild.ARCHIVE, ARTICLE), (rebuild.EDITOR, EDITOR), (rebuild.PDF, PDF)):
        check(sha256(result[name]).hexdigest() == h, name)
    archive = result[rebuild.ARCHIVE]
    check(sha256(archive).hexdigest() == ARTICLE and archive not in blobs.values(), "known bytes")
    with ZipFile(io.BytesIO(archive)) as outer:
        check(len(outer.namelist()) == 45 and outer.testzip() is None, "article")
        old = outer.read(rebuild.OLD)
        check(outer.read(rebuild.PDF) == result[rebuild.PDF], "PDF")
    with ZipFile(io.BytesIO(old)) as original, ZipFile(io.BytesIO(result[rebuild.EDITOR])) as new:
        check(original.namelist() == new.namelist() and len(new.namelist()) == 35, "roster")
        check([k for k in original.namelist() if original.read(k) != new.read(k)] == ["README.md"], "guide only")
        guide = new.read("README.md").decode()
        check("](README.md)" not in guide and "GUIDE.md" in guide and ARTICLE in guide, "reader links")
        check(sum(k.endswith(".tex") for k in new.namelist()) == 25, "TeX")
        check(sum(k.endswith(".pdf") for k in new.namelist()) == 6, "vector figures")
    # Replace each blob in turn, then make it unavailable. Do not touch the originals.
    negative = []
    for name in sorted(blobs):
        def absent(key):
            if key == name:
                raise FileNotFoundError(key)
            return blobs[key]
        def changed(key):
            return blobs[key] + b"\x00" if key == name else blobs[key]
        for sample, error in ((absent, FileNotFoundError), (changed, ValueError)):
            try:
                rebuild.gather(sample)
            except error as e:
                check(name in str(e), str(e))
                negative.append([name, sample.__name__])
            else:
                raise RuntimeError("accepted " + name)
    check(len(negative) == 80, "tests")
    return dict(rebuilt=summary, rejected=len(negative), cases=negative)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    mode = cli.add_mutually_exclusive_group(required=True)
    mode.add_argument("--git", type=Path)
    mode.add_argument("--mirror", type=Path)
    cli.add_argument("report", type=Path)
    options = cli.parse_args()
    receipt = run(options)
    with options.report.open("x", encoding="utf8", newline="\n") as output:
        json.dump(receipt, output, sort_keys=True, indent=2)
        output.write("\n")
    print("Verified", receipt["rebuilt"]["members"], "members and",receipt["rejected"], "negative inputs")
