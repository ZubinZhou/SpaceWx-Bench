"""Plan D1–D3 offline. The optional --prepare command runs the task builders."""

import argparse
import json
import shlex
import subprocess
import sys
from pathlib import Path

from check_inputs import report


def plan(task, source):
    data = report(task, source)
    matched = data["matched"]
    problems = [
        dict(
            file=x["file"],
            status=x.get("status", "not checked"),
            sha256=x["sha256"],
            provider=x["provider"],
            receipt=x.get("receipt"),
        )
        for x in data["items"]
        if x.get("status") != "ok"
    ]
    cmd = ["python", "-m", "spacewx", "prepare", task, "--out", "local/" + task]
    if matched:
        cmd += ["--source", str(source)]
    return dict(
        task=task,
        total=len(data["items"]),
        counts=data["counts"],
        errors=data["errors"],
        matched=matched,
        unresolved=problems,
        command=None if matched is False else cmd,
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for task in ["d1", "d2", "d3"]:
        parser.add_argument("--" + task, metavar="FOLDER", type=Path)
    parser.add_argument(
        "--json", action="store_true", help="Include unresolved items and required SHA-256 values"
    )
    parser.add_argument(
        "--tasks", choices=["D1", "D2", "D3"], nargs="+", default=["D1", "D2", "D3"]
    )
    parser.add_argument(
        "--prepare",
        type=Path,
        metavar="NEW_FOLDER",
        help="Run existing version checks and builders. Supply local folders or allow provider downloads.",
    )
    parser.add_argument(
        "--local-only",
        action="store_true",
        help="Require verified local originals for all selected tasks",
    )
    a = parser.parse_args()
    if len(set(a.tasks)) != len(a.tasks):
        parser.error("Choose each task once")
    if a.prepare and a.json:
        parser.error("Use --json for inspection or --prepare for building")
    results = [plan(k, getattr(a, k.lower())) for k in a.tasks]
    if a.local_only and not all(r["matched"] for r in results):
        parser.error("All selected tasks need matching originals in local-only mode")
    if a.prepare:
        if any(r["matched"] is False for r in results):
            parser.error("Resolve edition mismatches first. Inspect with --json.")
        root = Path(__file__).resolve().parents[2]
        home = a.prepare.resolve()
        home.mkdir(parents=True)
        for r in results:
            cmd = [
                sys.executable,
                "-B",
                "-m",
                "spacewx",
                "prepare",
                r["task"],
                "--out",
                str(home / r["task"]),
            ]
            source = getattr(a, r["task"].lower())
            if source is not None:
                cmd.extend(["--source", str(source.resolve())])
            print(
                "Preparing",
                r["task"],
                "from verified originals" if source else "using the provider workflow",
                flush=True,
            )
            done = subprocess.run(cmd, cwd=root)
            if done.returncode:
                return done.returncode
        return 0
    if a.json:
        print(json.dumps(results, indent=2))
    else:
        for r in results:
            print(r["task"], r["total"], r["counts"])
            if r["command"]:
                print(
                    "  Local copy verified."
                    if r["matched"]
                    else "  Inventory only. This command may access providers."
                )
                print(
                    " ",
                    (subprocess.list2cmdline if sys.platform == "win32" else shlex.join)(
                        r["command"]
                    ),
                )
            else:
                print(
                    "  Resolve the listed edition problems with --json before local use.",
                    *r["errors"]
                )
        print("Use fresh outputs. Keep raw data and reports with local paths private.")
    return 2 if any(r["matched"] is False for r in results) else 0


if __name__ == "__main__":
    raise SystemExit(main())
