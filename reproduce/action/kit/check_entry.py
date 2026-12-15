"""Run an AWK participant on the exported D6 menu and check three frozen controls.
Use CPython 3.11. This optional integration check imports no benchmark modules.
"""

from argparse import ArgumentParser
from hashlib import sha256
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

AWK = Path(__file__).resolve().with_name("forecast.awk")
RECEIPT = "247a8826e35ddd6d35e5608904e28c7baaf35599dcade50d7a85fb2b6ac9b166"


def need(ok, message):
    if not ok:
        raise ValueError(message)


def sha(path):
    return sha256(path.read_bytes()).hexdigest()


def evaluate(study, out, awk):
    script = study / "action/participant.py"
    data = study / "data"
    receipt = study / "action/expected.json"
    need(sha(receipt) == RECEIPT, "Use this edition of SpaceWx-Bench-Action.zip")
    files = json.loads(receipt.read_bytes())["files"]
    out.mkdir(parents=True, exist_ok=False)
    sandbox = out / "participant"
    sandbox.mkdir()
    inp = sandbox / "issued.csv"
    cli = [sys.executable, "-IBS", script]
    subprocess.run([*cli, "export", data, inp], check=True)
    hashes = {}

    def confirm(path):
        key = path.relative_to(out).as_posix()
        hashes[key] = sha(path)
        need(hashes[key] == files[key], "Unexpected result for " + key)

    confirm(inp)
    header, *records = inp.read_bytes().splitlines()
    need(len(records) == 3012 and sum(b",,,," in x for x in records) == 63, "Schedule")
    env = dict(os.environ, LC_ALL="C", LANG="C")

    def submit(raw, name="capped", reject=False):
        p = subprocess.run(
            [awk, "-v", "method=" + name, "-f", AWK],
            env=env,
            input=raw,
            stdout=subprocess.PIPE,
            cwd=sandbox,
        )
        need(p.returncode == (2 if reject else 0), "Participant status")
        return p.stdout.replace(b"\r\n", b"\n")

    methods = ("reference", "midpoint", "capped")
    for name in methods:
        predictions = sandbox / (name + ".csv")
        buf = submit(inp.read_bytes(), name)
        predictions.write_bytes(buf)
        confirm(predictions)
        # The same rows must match when future inputs do not exist.
        for n in (1, 3, 1291, 3011):
            prefix = b"\n".join([header, *records[:n]]) + b"\n"
            need(
                submit(prefix, name) == b"\n".join(buf.splitlines()[: n + 1]) + b"\n",
                "Prefix mismatch",
            )
        # Give no outcomes to the entrant. Score only after all estimates are saved.
        scored = sandbox / name
        subprocess.run(
            [*cli, "score", data, predictions, scored, "-k", "10"],
            check=True,
            stdout=subprocess.PIPE,
        )
        for result in ("result.json", "gains.csv"):
            confirm(scored / result)
    row = records[0].split(b",")
    unavailable = next(x for x in records if b",,,," in x).split(b",")
    for malformed in (
        records[0] + b",unexpected",
        b",".join(row[:4] + [row[1]] + row[5:]),
        b",".join(unavailable[:6] + [b"0", b"0"]),
    ):
        submit(header + b"\n" + malformed + b"\n", reject=True)
    check = dict(
        controls=list(methods),
        keys=3012,
        fallback=63,
        prefix_tests=12,
        refused=3,
        files=hashes,
        source=sha(AWK),
    )
    (out / "complete.json").write_bytes(
        (json.dumps(check, sort_keys=True, indent=2) + "\n").encode()
    )
    print("Verified", len(hashes), "files. Receipt SHA-256", sha(out / "complete.json"))


if __name__ == "__main__":
    p = ArgumentParser(description=__doc__)
    p.add_argument("study", type=Path, help="Directory containing action and data")
    p.add_argument("out", type=Path, help="New directory")
    p.add_argument("--awk", default=shutil.which("awk"), help="AWK executable")
    a = p.parse_args()
    need(a.awk, "Specify an AWK executable")
    evaluate(a.study.resolve(), a.out.resolve(), a.awk)
