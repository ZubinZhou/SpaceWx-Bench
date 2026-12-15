"""Audit the released evidence or run the full public replay, using a new directory."""

from argparse import ArgumentParser
import os
import json
from pathlib import Path
import platform
import stat
import subprocess
import sys
from zipfile import ZipFile


HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import rebuild as kit  # noqa: E402 - explicit path for isolated Python

RECEIPTS = {
    "audit": "e8ceffbe4636fa164af9a67c4089d3ce621b2ae70f2f3e67825eab2fb5cdaa78",
    "replay": "7837cc64a3ef470c06c2b51709af72dd67d51553701fb977981b0e5f9d1a4303",
}


def save(path, data):
    with path.open("xb") as f:
        f.write(
            (json.dumps(data, indent=2, sort_keys=True, ensure_ascii=True) + "\n").encode("ascii")
        )


def members(path, count):
    with ZipFile(path) as z:
        files = z.infolist()
        names = {x.filename.casefold() for x in files}
        kit.need(len(files) == len(names) == count, "Unexpected members")
        out = {}
        for entry in files:
            bits = entry.filename.split("/")
            kit.need(
                not stat.S_ISLNK(entry.external_attr >> 16)
                and all(
                    k
                    and k not in (".", "..")
                    and not k.endswith((" ", "."))
                    and not any(c in k for c in (":", "\\", "\x00"))
                    for k in bits
                ),
                "Unsafe member",
            )
            out[entry.filename] = z.read(entry)
        return out


def unpack(key, to, count):
    src = HERE / key
    kit.need(kit.digest(src) == kit.STUDIES[key], "Changed input archive")
    to.mkdir()
    for name, buf in members(src, count).items():
        file = to / name
        file.parent.mkdir(parents=True, exist_ok=True)
        with file.open("xb") as f:
            f.write(buf)


def run(script, *args, numeric=False):
    env = os.environ.copy()
    for k in (
        "OPENBLAS_NUM_THREADS",
        "OMP_NUM_THREADS",
        "NUMEXPR_NUM_THREADS",
        "MKL_NUM_THREADS",
        "BLIS_NUM_THREADS",
    ):
        env[k] = "1"
    subprocess.run(
        [sys.executable, "-IB" if numeric else "-IBS", script, *args], check=True, env=env
    )


def main(out, mode):
    active = mode == "replay"
    kit.need(
        sys.implementation.name == "cpython" and sys.version_info[:2] == (3, 11) and __debug__,
        "Use CPython 3.11 without optimizations",
    )
    kit.need(
        sys.flags.isolated and sys.dont_write_bytecode and (not active or not sys.flags.no_site),
        "Use python -IBS check.py out or python -IB check.py rerun --mode replay",
    )
    paths = kit.inputs()
    lock = kit.verify(paths, HERE / kit.MANIFEST)
    import claims
    import collect
    import evidence
    import exercise
    import reader

    out = out.resolve()
    out.mkdir(parents=True, exist_ok=False)
    previous, study, base = out / "previous", out / "study", out / "base"
    print("1/6  Reading the two historical archives and the result map", flush=True)
    unpack(kit.PRIOR, previous, 20)
    unpack(kit.SMALL, study, 56)
    kit.need(
        kit.digest(HERE / "requirements.txt")
        == kit.digest(previous / "requirements.txt")
        == kit.digest(study / "action/requirements.txt"),
        "Version locks differ",
    )
    tables = collect.read(HERE / kit.TABLES)
    roster = json.loads(tables["complete.json"])["files"]
    print("2/6  Independent paired losses, validation choices and report matching", flush=True)
    info, scores = evidence.audit(tables, HERE / kit.SMALL)
    save(out / "audit.json", info)
    demo = exercise.examples(scores, out / "matching")
    save(out / "examples.json", demo)
    print("3/6  Exporting a schedule, running a separate entrant and scoring it", flush=True)
    adapter, data = out / "participant", study / "data"
    adapter.mkdir()
    issued, mine = adapter / "issued.csv", adapter / "capped.csv"
    entrant = study / "action/participant.py"
    run(entrant, "export", data, issued)
    run(study / "action/my_rule.py", issued, mine)
    run(entrant, "score", data, mine, adapter / "capped", "-k", "10")
    receipts = [p.relative_to(out).as_posix() for p in adapter.rglob("*") if p.is_file()]
    kit.need(
        len(receipts) == 4 and all(kit.digest(out / p) == roster[p] for p in receipts),
        "Participant round trip",
    )
    print("4/6  Verifying the preceding evidence in the requested mode", flush=True)
    run(previous / "check.py", base, "--mode", mode, numeric=active)
    prior = kit.digest(base / "complete.json")
    kit.need(prior == RECEIPTS[mode], "Unexpected receipt for the preceding edition")
    kit.need(
        kit.digest(base / "study/data/inputs.zip") == kit.digest(data / "inputs.zip"),
        "Source predictions differ between studies",
    )
    if active:
        print("5/6  Refitting historical rules and comparing all 59 released outputs", flush=True)
        trace = base / "legacy/earlier/core/paired/run"
        kit.need(
            (trace / "replay/base/scores/menu/menu.csv").is_file()
            and (trace / "revisions/breakdown.csv").is_file(),
            "Reader trace in appendix H",
        )
        result = out / "action"
        run(study / "action/run.py", data, result, numeric=True)
        kit.need(
            kit.digest(result / "complete.json") == collect.PIN
            and all(kit.digest(result / k) == v for k, v in roster.items())
            and all((result / k).read_bytes() == v for k, v in tables.items()),
            "Study replay",
        )
        receipts.extend(["action/complete.json", "action/checks.json"])
    else:
        print(
            "5/6  Using hash-verified study tables for fits and uncertainty (no refits)", flush=True
        )
    print(
        "6/6  Rebuilding the offline guide and checking the manuscript against the tables",
        flush=True,
    )
    guide = reader.render(tables, info)
    (out / "Start-here.html").write_bytes(guide)
    kit.need(guide == (HERE / "Start-here.html").read_bytes(), "Offline guide")
    args = (
        members(HERE / kit.SOURCE, 51),
        members(previous / kit.SOURCE, 47),
        base,
        tables,
        info,
        demo,
        mode,
    )
    doc = claims.compare(*args)
    negative = claims.probe(*args)
    save(out / "claims.json", doc)
    save(out / "rejections.json", negative)
    kit.need(kit.verify(paths, HERE / kit.MANIFEST) == lock, "Input changed while working")
    save(
        out / "machine.json",
        dict(
            python=platform.python_version(),
            system=platform.system(),
            architecture=platform.machine(),
            mode=mode,
        ),
    )
    receipts.extend(
        [
            "audit.json",
            "examples.json",
            "Start-here.html",
            "claims.json",
            "rejections.json",
            "base/claims.json",
            "base/complete.json",
        ]
    )
    receipts.extend(
        p.relative_to(out).as_posix()
        for p in (out / "matching").rglob("*")
        if p.is_file() and "negative-tests" not in p.parts
    )
    save(
        out / "complete.json",
        dict(
            edition=kit.EDITION,
            status="verified",
            manifest=lock,
            mode=mode,
            prior=prior,
            study=collect.PIN,
            replayed_action_files=len(roster) if active else 0,
            paper=kit.digest(HERE / kit.PDF),
            source=kit.digest(HERE / kit.SOURCE),
            paper_tests=len(doc["tests"]),
            negative_cases=len(negative),
            records={k: kit.digest(out / k) for k in receipts},
        ),
    )
    print("Verified", mode, "Receipt SHA-256", kit.digest(out / "complete.json"))


if __name__ == "__main__":
    ap = ArgumentParser(description=__doc__)
    ap.add_argument("out", type=Path, help="New directory, preferably in a short writable path")
    ap.add_argument("--mode", choices=("audit", "replay"), default="audit")
    opts = ap.parse_args()
    main(opts.out, opts.mode)
