"""Offline checks for SpaceWx-Bench, What Must a Forecast Archive Keep?"""

import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import platform
import stat
import subprocess
import sys
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parent
SMALL = "SpaceWx-Bench-Records.zip"
PRIOR = "Six-tasks.zip"
SOURCE = "SpaceWx-Bench-KDD-2027-Overleaf.zip"
PDF = "SpaceWx-Bench-KDD-2027-preview.pdf"
PINS = {
    SMALL: "caae96368b06266abff10c6b421e4a7b508e170b20a700dbab0b82d39de03ecb",
    PRIOR: "746a70b1bce20f80b62b84c641da57ec2917f293c7d65a9de127915c9ca45ec4",
}
EARLIER = {
    "audit": "02bc83140d2f664a1620384556639f325698418843d10309b0638b49030f9d80",
    "replay": "155a865060ef1b55667eb1fb8cac46ccee5bae404c0fa50f8d926af717c906f5",
}
NUMERIC = "dd6d1a4d1f69bd616feb8112d529f61397f38296cd5d8ba2961d2d11c67052bb"
FAST = "6b4f424f5abf7ddd2b3bdafece54375a11e3ea097729923cf8c9ae1c8d9ae7bf"


def require(value, reason):
    if not value:
        raise ValueError(reason)


def digest(p):
    h = sha256()
    with p.open("rb") as f:
        for data in iter(lambda: f.read(1024 * 1024), b""):
            h.update(data)
    return h.hexdigest()


def write(p, v):
    data = (
        json.dumps(v, indent=2, ensure_ascii=False, sort_keys=True, allow_nan=False)
        + "\n"
    ).encode()
    with p.open("xb") as f:
        f.write(data)
    return sha256(data).hexdigest()


def inventory():
    q = ROOT / "MANIFEST.json"
    d = json.loads(q.read_bytes())
    require(d["schema"] == "spacewx-paper/records-1", "release edition")
    items = d["members"]
    require(all(items[k] == v for k, v in PINS.items()), "components")
    for name, h in items.items():
        f = ROOT / name
        require(
            f.name == name
            and f.resolve().parent == ROOT
            and not f.is_symlink()
            and digest(f) == h,
            "integrity " + name,
        )
    return digest(q)


def unpack(zipname, dest, size):
    path = ROOT / zipname
    require(digest(path) == PINS[zipname], "unexpected archive")
    with ZipFile(path) as z:
        members = z.infolist()
        require(
            len({i.filename.casefold() for i in members}) == len(members) == size,
            "component roster",
        )
        require(sum(i.file_size for i in members) < 125_000_000, "component size")
        for i in members:
            name = i.filename
            require(
                not stat.S_ISLNK(i.external_attr >> 16) and not i.is_dir(),
                "member type",
            )
            require(
                "\\" not in name
                and ":" not in name
                and all(
                    k not in ("", ".", "..") and not k.endswith((" ", "."))
                    for k in name.split("/")
                ),
                "member name",
            )
            require((dest / name).resolve().is_relative_to(dest), "member path")
        dest.mkdir(exist_ok=False)
        for i in members:
            f = dest / i.filename
            f.parent.mkdir(exist_ok=True, parents=True)
            with f.open("xb") as sink:
                sink.write(z.read(i))


def execute(p, *args, numeric=False, capture=False):
    cmd = [
        sys.executable,
        "-IB" if numeric else "-IBS",
        "-X",
        "utf8",
        str(p),
        *map(str, args),
    ]
    env = os.environ.copy()
    for k in (
        "OMP_NUM_THREADS",
        "OPENBLAS_NUM_THREADS",
        "MKL_NUM_THREADS",
        "NUMEXPR_NUM_THREADS",
        "BLIS_NUM_THREADS",
    ):
        env[k] = "1"
    result = subprocess.run(
        cmd,
        env=env,
        cwd=p.parent,
        check=True,
        stdout=subprocess.PIPE if capture else None,
    )
    return result.stdout


def run(path, mode, zoneinfo):
    require(sys.version_info[:2] == (3, 11) and __debug__, "use Python 3.11 without -O")
    require(mode == "replay" or not zoneinfo, "--zoneinfo applies only to replay")
    print("Check the current paper and both component identities", flush=True)
    saved = inventory()
    require(not path.exists() and not path.is_symlink(), "use a new output path")
    path.mkdir(exist_ok=False, parents=True)
    out = path.resolve()
    sys.path.insert(0, str(ROOT))
    import claims
    import trace as example

    study = out / "records"
    unpack(SMALL, study, 70)
    require(
        digest(study / "Explore.html") == digest(ROOT / "Explore.html"),
        "interactive view",
    )
    require(
        digest(study / "requirements.txt") == digest(ROOT / "requirements.txt"),
        "environment",
    )
    print(
        "Recompute the common-loss scenario and check the solar boundary examples",
        flush=True,
    )
    fast = execute(study / "quick.py", capture=True).replace(b"\r\n", b"\n")
    require(sha256(fast).hexdigest() == FAST, "recorded rapid check")
    quick = json.loads(fast)
    write(out / "quick.json", quick)
    print(
        "GB same 146 dates, recovery and permanent, mean gains in MW",
        quick["GB"]["same_days_MW"],
        flush=True,
    )
    prev = oldout = parent = replayed = adapter = None
    if mode == "replay":
        print("Recompute all numerical tables in the new study", flush=True)
        target = out / "results"
        execute(
            study / "run.py",
            target,
            *(["--zoneinfo"] if zoneinfo else []),
            numeric=True,
        )
        replayed = digest(target / "verified.json")
        require(replayed == NUMERIC, "numerical study")
        adapter = target / "checks/adapter"
    example_result = example.run(study, out / "example", adapter)
    witness = example_result["april"]["two_losses"]["witness"]
    print(
        "7 April example, observed and alternate histories, gains in MW",
        witness["first_total_gain"],
        witness["second_total_gain"],
        flush=True,
    )
    if mode != "quick":
        print("Check the original six tasks on the frozen evidence", flush=True)
        prev = out / "six"
        oldout = out / "baseline"
        unpack(PRIOR, prev, 29)
        require(
            digest(prev / "requirements.txt") == digest(ROOT / "requirements.txt"),
            "earlier environment",
        )
        execute(prev / "check.py", oldout, "--mode", mode, numeric=(mode == "replay"))
        parent = digest(oldout / "complete.json")
        require(parent == EARLIER[mode], "six tasks")
    print(
        "Compare article tables, displays and selected claims with both components"
        if prev
        else "Check record displays and selected article claims",
        flush=True,
    )
    result = claims.run(ROOT / SOURCE, study, quick, example_result, prev, oldout)
    report = write(out / "claims.json", result)
    require(inventory() == saved, "inputs changed")
    with (out / "CREDIT.txt").open("xb") as f:
        f.write((ROOT / "CREDIT.txt").read_bytes())
    write(
        out / "machine.json",
        dict(
            platform=platform.system(),
            python=platform.python_version(),
            machine=platform.machine(),
            zoneinfo=zoneinfo,
        ),
    )
    answer = write(
        out / "complete.json",
        dict(
            mode=mode,
            edition="records-1",
            status="verified",
            components=PINS,
            manifest=saved,
            article=digest(ROOT / PDF),
            source=digest(ROOT / SOURCE),
            quick=FAST,
            claims=report,
            trace=digest(out / "example/trace.json"),
            claim_groups=result["groups"],
            omission_tests=result["omission_tests"],
            records_replay=replayed,
            earlier=parent,
        ),
    )
    print("Verified", mode, "SHA-256 of complete.json", answer, flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "out", type=Path, help="new directory, preferably at a short path"
    )
    parser.add_argument("--mode", choices=("quick", "audit", "replay"), default="audit")
    parser.add_argument(
        "--zoneinfo",
        action="store_true",
        help="in replay, additionally require IANA Europe/London",
    )
    args = parser.parse_args()
    try:
        run(args.out, args.mode, args.zoneinfo)
    except (ValueError, KeyError, OSError, subprocess.CalledProcessError) as e:
        parser.error(str(e))
