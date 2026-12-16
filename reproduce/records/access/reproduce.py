"""One offline workflow for the paper and all three numerical packages."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
from zipfile import ZipFile

HOME = Path(__file__).resolve().parent
sys.path.insert(0, str(HOME))
from get_studies import check  # noqa: E402

OLD = {
    "quick": "012a2438b2781f85a1e02169b4f06768499ad7b5697272a9136f5e731c103b9e",
    "replay": "774c10ac2727c208479752ffd0d77a96f7eaa9c432ab93a5bb967d7f95f31e0c",
}
LIMITS = {
    "OPENBLAS_NUM_THREADS": "1",
    "OMP_NUM_THREADS": "1",
    "MKL_NUM_THREADS": "1",
    "BLIS_NUM_THREADS": "1",
    "CUDA_VISIBLE_DEVICES": "",
    "HIP_VISIBLE_DEVICES": "",
}


def need(test, item):
    if not test:
        raise ValueError(str(item))


def sha(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def output(folder):
    return {
        p.relative_to(folder).as_posix(): sha(p)
        for p in sorted(folder.rglob("*"))
        if p.is_file()
    }


def unpack(archive, folder):
    # Only called on local files whose full hashes have already been checked.
    folder.mkdir()
    with ZipFile(archive) as z:
        need(
            len(z.namelist()) == len(set(z.namelist())) and z.testzip() is None,
            "archive",
        )
        for name in z.namelist():
            p = folder / name
            need(
                not p.is_symlink() and p.resolve() == p and p.is_relative_to(folder),
                "member path",
            )
            p.parent.mkdir(exist_ok=True, parents=True)
            with p.open("xb") as f:
                f.write(z.read(name))


def run(src, out, mode):
    need(
        sys.version_info[:2] == (3, 11) and sys.implementation.name == "cpython",
        "use CPython 3.11",
    )
    src, out = src.resolve(), out.resolve()
    need(not out.exists(), "choose an unused output folder")
    full = mode == "replay"
    if full:
        import numpy
        import threadpoolctl

        need(
            (numpy.__version__, threadpoolctl.__version__) == ("2.2.6", "3.6.0"),
            "use the pinned packages",
        )
    components = check(src)

    def validate():
        for line in (HOME / "SHA256SUMS").read_text(encoding="utf8").splitlines():
            pin, name = line.split("  ", 1)
            target = (HOME / name).resolve()
            need(target.is_relative_to(HOME) and sha(target) == pin, name)

    validate()
    out.mkdir(parents=True)
    roots = [out / k for k in "abc"]
    for folder, name in zip(roots, components, strict=True):
        unpack(src / name, folder)
    a, b, c = roots
    logs = out / "logs"
    logs.mkdir()

    def invoke(tag, wd, *args, numeric=False):
        print("Running", tag, flush=True)
        cmd = [
            sys.executable,
            "-IB" if numeric else "-IBS",
            "-X",
            "utf8",
            *map(str, args),
        ]
        f = logs / (tag + ".txt")
        with f.open("xb") as stream:
            proc = subprocess.run(
                cmd,
                cwd=wd,
                env={**os.environ, **LIMITS},
                stdout=stream,
                stderr=subprocess.STDOUT,
            )
        if proc.returncode:
            print(
                f.read_text(encoding="utf8", errors="replace")[-960:], file=sys.stderr
            )
            raise RuntimeError("check " + str(f))

    old = out / "base"
    sources = out / "tables"
    invoke("earlier", a, "check.py", old, "--mode", mode, numeric=full)
    need(sha(old / "complete.json") == OLD[mode], "original receipt")
    invoke("leads", b, "check.py", *(["--full"] if full else []), numeric=full)
    invoke(
        "priorities",
        c,
        "check.py",
        "--replay" if full else "--extract",
        sources,
        numeric=full,
    )
    tables = json.loads((c / "expected.json").read_bytes())
    verify = output(sources)
    if full:
        need(
            verify.pop("verified.json") == sha(c / "expected.json")
            and verify.pop("audit.json") == tables["audit"],
            "weight replay",
        )
    need(verify == tables["tables"], "table inventory")
    kit = src / "SpaceWx-Bench-Horizons.zip"
    joined = out / "joined"
    if full:
        invoke("rejoin", HOME, "join/rejoin.py", kit, joined)
        invoke(
            "certificate", HOME, "join/attest.py", kit, joined, out / "attested.json"
        )
        need(
            sha(out / "attested.json") == sha(HOME / "join/attested.json"),
            "independent join check",
        )
    else:
        unpack(HOME / "join/results.zip", joined)
    need(
        output(joined) == json.loads((HOME / "join/expected.json").read_bytes()),
        "join tables",
    )
    invoke(
        "external",
        HOME,
        "participant_check.py",
        c,
        out / "external",
        *(["--full"] if full else []),
        numeric=full,
    )
    test = [
        "check_article.py",
        "--packages",
        src,
        "--tables",
        sources,
        "--joins",
        joined,
    ]
    if full:
        test += ["--claims", old / "claims.json"]
    invoke("article", HOME, *test)
    claim = json.loads((logs / "article.txt").read_bytes())
    need(claim["result"] == "verified", "cross-check")
    validate()
    need(check(src) == components, "input change")
    manifest = dict(
        mode=mode,
        packages=components,
        article=claim,
        earlier=sha(old / "complete.json"),
        leads=sha(b / "checks" / ("full.json" if full else "quick.json")),
        weights=sha(c / "expected.json"),
        tables=verify,
        joins=output(joined),
        participant=sha(out / "external/receipt.json"),
        attestation=sha(out / "attested.json") if full else None,
    )
    receipt = out / "receipt.json"
    with receipt.open("xb") as f:
        f.write((json.dumps(manifest, indent=2, sort_keys=True) + "\n").encode())
    print("Verified", mode, "SHA-256 of receipt.json", sha(receipt))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument(
        "packages", type=Path, help="directory of three unchanged numerical ZIPs"
    )
    p.add_argument(
        "output",
        type=Path,
        help="new short directory, preferably under a short parent path",
    )
    p.add_argument("--mode", choices=["quick", "replay"], default="quick")
    args = p.parse_args()
    run(args.packages, args.output, args.mode)
