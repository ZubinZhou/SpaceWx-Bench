"""Pure standard library example of a forecast adapter, in two distinct stages.

At issue time the fixture model sees public predictors but not the target
ledger. The second step checks the exact roster and makes integer gains.
"""

import argparse
from pathlib import Path
import zipfile
import hashlib
import csv
import io
from datetime import datetime

ROOT = Path(__file__).resolve().parent.parent
PIN = "caae96368b06266abff10c6b421e4a7b508e170b20a700dbab0b82d39de03ecb"
KEYS = ("release", "hours", "asof", "point2", "no_prior2")


def check(x, msg):
    if not x:
        raise ValueError(msg)


def records(names):
    source = (ROOT / "SpaceWx-Bench-Records.zip").read_bytes()
    check(hashlib.sha256(source).hexdigest() == PIN, "expected original edition")
    with zipfile.ZipFile(io.BytesIO(source)) as kit:
        with zipfile.ZipFile(io.BytesIO(kit.read("inputs.zip"))) as f:
            for name in names:
                yield list(csv.DictReader(io.StringIO(f.read(name + ".csv").decode())))


def schedule(rows):
    # No outcome-dependent filtering. All targets for this fixed calendar
    # have verification in this particular frozen edition.
    for r in rows:
        day = r["day"]
        h = 24 * int(r["step"]) - 3
        if r["active"] == "1":
            yield (day, str(h)), r


def generate():
    """Replace this function to emit other time-valid point forecasts."""
    (rows,) = records(["N24-base"])
    for (d, h), r in schedule(rows):
        x, f = int(r["x"]), int(r["raw"])
        midpoint = (x + f) // 2
        recent = 2 * int(r["prior"]) if r["prior"] else x
        gate = (x - recent) * (f - x)
        pred = f if gate > 0 else x if gate < 0 else midpoint
        yield dict(
            release=d, hours=h, asof=r["deadline"], point2=pred, no_prior2=midpoint
        )


def adapt(submission):
    rows, records_y = records(["N24-base", "target"])
    y = {r["day"]: 2 * int(r["flux"]) for r in records_y if r["flux"]}
    available = {}
    for r in submission:
        check(tuple(r) == KEYS, "column order")
        key = r["release"], r["hours"]
        check(key not in available, "duplicate prediction")
        available[key] = r
    dated = {}
    chosen = {}
    for key, r in schedule(rows):
        check(key in available, "missing prediction")
        p = available.pop(key)
        stamp = datetime.strptime(p["asof"], "%Y-%m-%dT%H:%M:%SZ")
        check(
            stamp.strftime("%Y-%m-%dT%H:%M:%SZ") == p["asof"] <= r["deadline"],
            "late prediction",
        )
        check(r["target"] in y, "verification")
        for name, days in (("forecast", 0), ("history", int(r["step"]))):
            if r[name]:
                issue = datetime.fromisoformat(r["day"]).toordinal() - days
                text = datetime.fromordinal(issue).date().isoformat()
                check(dated.setdefault(r[name], text) == text, "release linkage")
        ref = abs(int(r["x"]) - y[r["target"]])
        signed = [
            str(ref - abs(int(p[k]) - y[r["target"]])) for k in ("point2", "no_prior2")
        ]
        if not r["history"]:
            check(
                signed[0] == signed[1] and p["point2"] == p["no_prior2"],
                "no prior at issue",
            )
        chosen[key] = (signed, r["history"])
    check(
        not available and len(set(dated.values())) == len(dated),
        "off-schedule prediction or ID conflict",
    )
    out = []
    common = []
    for h in ("21", "45", "69"):
        used = 0
        for d in sorted(dated.values()):
            hit = (d, h) in chosen
            gains, old = chosen.get((d, h), (["0"], ""))
            used += int(hit)
            out.append(
                dict(
                    release=d,
                    lead=h,
                    verified=int(hit),
                    gains="|".join(gains if old else gains[:1]),
                    history=dated[old] if old else "",
                )
            )
        common.append(len(rows) // 3 - used)
    return sorted(out, key=lambda r: (r["release"], int(r["lead"]))), common


def save(rows, path):
    with path.open("x", encoding="utf8", newline="") as f:
        w = csv.DictWriter(f, tuple(rows[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("new", type=Path)
    p.add_argument("--from-forecast", type=Path)
    args = p.parse_args()
    if args.from_forecast is None:
        save(list(generate()), args.new)
        print(
            "Wrote issued points. Use this file as --from-forecast on the second call."
        )
    else:
        with args.from_forecast.open(encoding="utf8", newline="") as f:
            rows, extra = adapt(csv.DictReader(f, strict=True))
        save(rows, args.new)
        print(
            "weights.py --csv",
            args.new,
            "--contract P --budget 100 --scale 2 --common",
            ",".join(map(str, extra)),
        )
