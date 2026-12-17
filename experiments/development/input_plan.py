"""Plan or check D1–D3 editions together, with no downloads or file changes."""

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
    a = parser.parse_args()
    results = [plan(k.upper(), getattr(a, k)) for k in ("d1", "d2", "d3")]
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
