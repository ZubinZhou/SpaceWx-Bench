"""Offline audit or numerical replay from the root of the SpaceWx-Bench transfer release."""

import argparse
import json
import os
import platform
import stat
import subprocess
import sys
from pathlib import Path
from zipfile import ZipFile

sys.path.insert(0, str(Path(__file__).resolve().parent))
import article
from rebuild import (
    EDITION,
    HERE,
    INPUTS,
    MANIFEST,
    NEW,
    PDF,
    PREVIOUS,
    SOURCE,
    TABLES,
    digest,
    inputs,
    need,
    verify,
)

PARENT = {
    "audit": "2beaf863b6d518e063b45bd7ed9f34c61681fdf358ca996900ffc801567beb01",
    "replay": "438f2640a57d727a9f5d83b0625c4c34c9dd79ecfa074b3f4069b178e43cf82d",
}


def save(path, data):
    with path.open("xb") as stream:
        stream.write(
            (
                json.dumps(
                    data, sort_keys=True, indent=2, ensure_ascii=True, allow_nan=False
                )
                + "\n"
            ).encode()
        )


def unpack(archive, root, count, prefix=""):
    # The outer manifest and study identities are checked before unpacking.
    with ZipFile(archive) as z:
        items = z.infolist()
        need(
            len({item.filename.casefold() for item in items}) == len(items) == count,
            "Archive roster",
        )
        for item in items:
            name = item.filename
            need(
                not stat.S_ISLNK(item.external_attr >> 16) and name.startswith(prefix),
                "Member type",
            )
            base = name.removeprefix(prefix)
            need(
                base
                and base not in (".", "..")
                and not base.endswith((" ", "."))
                and not any(x in base for x in ("/", "\\", ":", "\0")),
                "File path",
            )
            need(
                (root / base).resolve().parent == root and item.file_size < 85000000,
                "Member boundaries",
            )
        root.mkdir(exist_ok=False)
        for item in items:
            with (root / item.filename.removeprefix(prefix)).open("xb") as stream:
                stream.write(z.read(item))


def run(script, *argv, numerical=False, quiet=False):
    env = os.environ.copy()
    for k in (
        "OMP_NUM_THREADS",
        "MKL_NUM_THREADS",
        "BLIS_NUM_THREADS",
        "OPENBLAS_NUM_THREADS",
        "NUMEXPR_NUM_THREADS",
    ):
        env[k] = "1"
    cmd = [
        sys.executable,
        "-IB" if numerical else "-IBS",
        "-X",
        "utf8",
        str(script),
        *map(str, argv),
    ]
    subprocess.run(cmd, check=True, env=env, stdout=subprocess.PIPE if quiet else None)


def enter(model, folder, tables):
    results = {}
    folder.mkdir(exist_ok=False)
    for p in article.PANELS:
        roster, submission, out = (
            folder / (p + ".csv"),
            folder / (p + "-mid.csv"),
            folder / p,
        )
        run(model / "participate.py", "export", p, roster)
        run(HERE / "new_model.py", roster, submission)
        run(model / "participate.py", "score", p, submission, out, quiet=True)
        row = json.loads((out / "summary.json").read_bytes())
        sel = dict(panel=p, pair="mid", screen="base")
        m = article.one(tables["mae"], **sel, scope="calendar")
        a = article.one(tables["calendar"], **sel)
        b = article.one(tables["linked"], **sel)
        for observed, expected in [
            ("scheduled", m["scheduled"]),
            ("scored", m["scored"]),
            ("available", m["active"]),
            ("reference_mae", m["mae_ref"]),
            ("entrant_mae", m["mae_rule"]),
            ("gain", m["gain"]),
            ("lower", m["lower"]),
            ("upper", m["upper"]),
            ("calendar_files", a["files"]),
            ("calendar_first", a["file"]),
            ("complete_files", b["files"]),
            ("complete_first", b["file"]),
            ("complete_month", b["month"]),
            ("classification", b["result"]),
        ]:
            need(
                str(row[observed]) == expected,
                "Participant mismatch " + p + " " + observed,
            )
        results[p] = {
            "receipt": row,
            "submission": digest(submission),
            "curves": digest(out / "curve.csv"),
        }
    save(folder / "compared.json", results)
    return results


def main(out, mode):
    need(
        __debug__ and sys.version_info[:2] == (3, 11),
        "Use CPython 3.11 with assertions enabled",
    )
    replay = mode == "replay"
    print(
        "1/5 Verify both studies, the current paper, code and result tables", flush=True
    )
    paths = inputs()
    locked = verify(paths, HERE / MANIFEST)
    out = out.resolve()
    out.mkdir(exist_ok=False, parents=True)
    current = out / "transfer"
    previous = out / "us-kit"
    unpack(HERE / NEW, current, 50, "transfer/")
    unpack(HERE / PREVIOUS, previous, 29)
    need(
        digest(current / "requirements.txt")
        == digest(previous / "requirements.txt")
        == digest(HERE / "requirements.txt"),
        "Different dependencies",
    )
    need(digest(current / "expected.json") == article.FROZEN, "Output commitments")
    print(
        "2/5 Reissue the fixed rules and calculate the principal erasing counts",
        flush=True,
    )
    run(current / "quick.py", out / "quick")
    run(HERE / "clock.py", current / "inputs.zip", out / "clocks")
    timing = out / "clocks/coverage.json"
    observed = digest(timing)
    need(
        observed == "934282a384577de40b80a629267d06be14e2aa8654fcf57e68625ee433120e91"
        and json.loads(timing.read_bytes())["sha256"]
        == digest(out / "clocks/clocks.csv"),
        "Belgian archive times",
    )
    run(HERE / "history.py", HERE / NEW, HERE / TABLES, out / "history", quiet=True)
    run(HERE / "check_history.py", out / "history", out / "checked-history.json")
    retained = digest(out / "checked-history.json")
    need(
        retained == "5b33e6d7f4a98dce9f3ca117a7f3472f1bdcb5f158b110ccfad65118d3223f07",
        "Late history",
    )
    window_test = None
    tables, witness, table_count = article.tables()
    need(
        json.loads((out / "quick/witness.json").read_bytes()) == witness,
        "Historical versions",
    )
    print("3/5 Try a separate midpoint participant in all five panels", flush=True)
    tested = enter(current, out / "entry", tables)
    result = None
    if replay:
        run(current / "run.py", out / "report", numerical=True)
        run(HERE / "asof.py", out, out / "asof.json")
        window_test = digest(out / "asof.json")
        need(
            window_test
            == "3831bbf5054a15ae15335b483b0961520197a769bbf00ff088464c07235e91f0",
            "Per-decision availability",
        )
        result = digest(out / "report/complete.json")
        need(result == article.FROZEN, "Transfer numerical replay")
        need(
            digest(out / "report/Explore.html") == digest(HERE / "Explore.html"),
            "Viewer",
        )
    print(
        "4/5 Run the original six-task and US model checks in their own directory",
        flush=True,
    )
    run(previous / "check.py", out / "action", "--mode", mode, numerical=replay)
    parent = digest(out / "action/complete.json")
    need(parent == PARENT[mode], "Historical component")
    print("5/5 Compare the manuscript with both sets of evidence", flush=True)
    claims = article.report(
        json.loads((out / "action/claims.json").read_bytes()), out / "history"
    )
    save(out / "claims.json", claims)
    need(locked == verify(paths, HERE / MANIFEST), "File changed during replay")
    record = dict(
        status="verified",
        edition=EDITION,
        mode=mode,
        inputs=INPUTS,
        selector="Direction versus latest reading on complete files",
        parent=parent,
        transfer=result,
        computed_transfer_identities=153 if replay else 0,
        stored_result_identities=table_count,
        previous_model_files_replayed=59 if replay else 0,
        quick={
            p.name: digest(p) for p in sorted((out / "quick").iterdir()) if p.is_file()
        },
        test_panels=sorted(tested),
        participant=digest(out / "entry/compared.json"),
        article_checks=claims["checks"],
        clock_coverage=observed,
        history=retained,
        decision_windows=window_test,
        negative_controls=len(claims["negative_controls"]),
        claims=digest(out / "claims.json"),
        paper=digest(HERE / PDF),
        source=digest(HERE / SOURCE),
        manifest=digest(HERE / MANIFEST),
    )
    save(
        out / "machine.json",
        dict(
            python=platform.python_version(),
            system=platform.system(),
            arch=platform.machine(),
        ),
    )
    save(out / "complete.json", record)
    print("Verified", mode, "SHA-256 of complete.json", digest(out / "complete.json"))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument(
        "out",
        type=Path,
        help="New writable output directory, preferably on a short path",
    )
    p.add_argument("--mode", choices=("audit", "replay"), default="audit")
    args = p.parse_args()
    main(args.out, args.mode)
