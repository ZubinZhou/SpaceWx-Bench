"""Test both sides of the CSV boundary on another published, unfitted control."""

from datetime import date, timedelta, datetime
from fractions import Fraction as Q
from io import BytesIO, StringIO
from pathlib import Path
from zipfile import ZipFile
import argparse
import csv
import hashlib
import json
import subprocess
import sys

ROOT = Path(__file__).resolve().parent


def need(ok, msg):
    if not ok:
        raise ValueError(msg)


def pin(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def pack(rows, p):
    with p.open("x", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


def fixture(study, output):
    f = study / "SpaceWx-Bench-Records.zip"
    need(
        pin(f) == "caae96368b06266abff10c6b421e4a7b508e170b20a700dbab0b82d39de03ecb",
        "inputs",
    )
    with ZipFile(f) as z, ZipFile(BytesIO(z.read("inputs.zip"))) as data:
        # Select predictor fields before starting the participant.
        raw = data.read("N24-base.csv").decode()
    source = list(csv.DictReader(StringIO(raw)))
    ids = {r["observation"]: r["day"] for r in source if r["active"] == "1"}
    sample = []
    for r in source:
        if r["active"] != "1":
            continue
        h = 24 * int(r["step"]) - 3
        d = r["day"]
        prev = ""
        if r["history"]:
            prev = (date.fromisoformat(d) - timedelta(days=int(r["step"]))).isoformat()
            need(ids.get(r["history"], prev) == prev, "history")
        need(bool(r["prior"]) == bool(prev) and int(r["x"]) % 2 == 0, "input")
        sample.append(
            dict(
                release=d,
                hours=h,
                asof=r["deadline"],
                reading=int(r["x"]) // 2,
                previous=r["prior"],
                previous_day=prev,
            )
        )
    sample.sort(key=lambda r: (r["release"], r["hours"]))
    need(len(sample) == 2949, "active roster")
    pack(sample, output)


def run(study, out, full):
    need(
        pin(study / "examples/attach.py")
        == "f238527da5f71e4752ef8e1cfd6f8d8a3a8f0c2fb60338cdd4c244ad2a43cd07",
        "adapter",
    )
    need(
        pin(study / "weights.py")
        == "6db77c6b1548f643e0b9044aff3bb3586a7e67139483c284e4a068edac7f5c5e",
        "scorer",
    )
    out.mkdir(exist_ok=False, parents=True)

    def call(script, *args, numeric=False, failure=None):
        p = subprocess.run(
            [
                sys.executable,
                "-IB" if numeric else "-IBS",
                "-X",
                "utf8",
                str(script),
                *map(str, args),
            ],
            cwd=out,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
        )
        if failure:
            need(
                p.returncode != 0 and (b"ValueError: " + failure.encode()) in p.stdout,
                failure,
            )
        else:
            need(p.returncode == 0, p.stdout[-490:].decode("utf8", "replace"))
        return p.stdout

    fixture(study, out / "inputs.csv")
    call(ROOT / "submit.py", "inputs.csv", "issued.csv")
    signed = pin(out / "issued.csv")

    def join(src, dest, why=None):
        return call(
            study / "examples/attach.py", dest, "--from-forecast", src, failure=why
        )

    row = list(
        csv.DictReader(StringIO((out / "issued.csv").read_text(encoding="utf-8")))
    )
    later = (
        datetime.fromisoformat(row[0]["asof"][:-1]) + timedelta(seconds=1)
    ).isoformat() + "Z"
    bad = [
        ("late", [dict(row[0], asof=later)] + row[1:], "late prediction"),
        ("duplicate", row + [row[-1]], "duplicate prediction"),
        ("omitted", row[1:], "missing prediction"),
        ("extra", row + [dict(row[-1], hours="70")], "off-schedule prediction"),
    ]
    for label, mutated, msg in bad:
        pack(mutated, out / (label + ".csv"))
        join(label + ".csv", label + "-joined.csv", msg)
        need(not (out / (label + "-joined.csv")).exists(), "invalid accepted")
    need(pin(out / "issued.csv") == signed, "prediction mutation")
    result = join("issued.csv", "permanent.csv")
    need(b"--common 21,21,21" in result, "common fallbacks")
    perm = list(
        csv.DictReader(StringIO((out / "permanent.csv").read_text(encoding="utf-8")))
    )
    need(len(perm) == 3003, "linked rows")
    pack(
        [dict(r, gains=r["gains"].split("|")[0], history="") for r in perm],
        out / "return.csv",
    )
    checks = []
    if full:
        with ZipFile(ROOT / "tables.zip") as z:
            reference = [
                r
                for r in csv.DictReader(StringIO(z.read("solar/grid.csv").decode()))
                if r["panel"] == "N24"
                and r["rule"] == "trend"
                and r["reference"] == "x"
                and r["scope"] == "calendar"
            ]
        need(len(reference) == 12, "controls")
        for r in reference:
            c = r["contract"]
            csvfile = "return.csv" if c == "T" else "permanent.csv"
            key = c + r["k"] + ".json"
            call(
                study / "weights.py",
                "--csv",
                csvfile,
                "--contract",
                c,
                "--budget",
                r["k"],
                "--scale",
                "2",
                "--common",
                "21,21,21",
                "--out",
                key,
                numeric=True,
            )
            record = json.loads((out / key).read_bytes())
            need(
                record["verified"] == [1004] * 3 and record["reports"] == 1001,
                "calendar",
            )
            need(
                Q(record["center_worst"]["exact"]) == Q(int(r["total"]), 6024),
                "pooled gain",
            )
            for lead, gain in zip(
                ("21", "45", "69"), r["individual"].split("/"), strict=True
            ):
                need(
                    Q(record["individual"][lead]["worst"]["exact"])
                    == Q(int(gain), 2008),
                    "individual gain",
                )
            checks.append(
                dict(
                    contract=c,
                    budget=int(r["k"]),
                    minimum=record["center_worst"]["exact"],
                )
            )
    receipt = dict(
        active=len(row),
        linked=len(perm),
        negative_checks=4,
        pooled_and_lead_checks=4 * len(checks),
        controls=checks,
        issued=signed,
        inputs=pin(out / "inputs.csv"),
        calendar=pin(out / "permanent.csv"),
    )
    with (out / "receipt.json").open("xb") as f:
        f.write((json.dumps(receipt, sort_keys=True, indent=2) + "\n").encode())
    print("Verified another participant", pin(out / "receipt.json"))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("study", type=Path, help="path to extracted Horizons kit")
    p.add_argument("out", type=Path)
    p.add_argument("--full", action="store_true")
    a = p.parse_args()
    run(a.study.resolve(), a.out.resolve(), a.full)
