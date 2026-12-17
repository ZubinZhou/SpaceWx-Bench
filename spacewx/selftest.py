"""Run from the extracted root with python -B -m spacewx.selftest."""

import csv
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

from .core import baseline, check, export, load_dataset, read


def expect_error(call):
    try:
        call()
    except ValueError:
        return
    raise AssertionError("Invalid submission accepted")


def run(dst):
    sizes = {"D4": 38720, "D5": 4840, "D6": 3012, "KP": 9664}
    for name, n in sizes.items():
        d = load_dataset(name)
        data = read(name, "test")
        check(
            n == len(data)
            and all(not {"event", "flux", "gfz", "science"} & r.keys() for r in data),
            "Label leak",
        )
        export(d, dst / (name + "-data"))
        pred = d.predict(baseline, dst / (name + "-pred"))
        scores = d.evaluate(pred, dst / (name + "-scores"))
        out = list(csv.DictReader((scores / "scores.csv").open()))
        check(len(out) == dict(D4=32, D5=32, D6=3, KP=4)[name], "Panels")
        print(name, n, len(out), "score rows")
        from .models import alternative

        alt = d.predict(alternative, dst / (name + "-alt"))
        d.evaluate(alt, dst / (name + "-alt-scores"))
        if name == "D6":

            def flat(train):
                return lambda r: float(r["current"] or r["reserve"])

            issued = d.predict(flat, dst / "flat")
            rec = d.evaluate(issued, dst / "flat-score")
            check(
                all(float(r["gain"]) == 0 for r in csv.DictReader((rec / "scores.csv").open())),
                "Persistence",
            )
            raw = list(csv.DictReader((pred / "D6.csv").open()))
            ix = next(
                i
                for i, r in enumerate(data)
                if r["report"]
                and r["prior_id"] in {q["report"] for q in data}
                and float(raw[i]["prediction"]) != (float(r["current"]) + float(r["forecast"])) / 2
            )
            case = data[ix]
            bad = case["prior_id"]
            revised = d.predict(baseline, dst / "replay", lost=[bad])
            d.evaluate(revised, dst / "replay-score")
            v = list(csv.DictReader((revised / "D6.csv").open()))
            check(
                float(v[ix]["prediction"])
                == (float(case["current"]) + float(case["forecast"])) / 2,
                "Lost history",
            )
            check(
                all(
                    float(v[i]["prediction"]) == 100
                    for i, r in enumerate(data)
                    if r["report"] == bad
                ),
                "Shared version",
            )
            for r in data:
                check(not r["prior_id"] or r["prior_id"] != r["report"], "Self dependency")
        if name == "D5":
            p = pred / "D5.csv"
            rows = p.read_bytes().splitlines(keepends=True)
            p.write_bytes(b"".join(rows[:-1]))
            expect_error(lambda: d.evaluate(pred, dst / "bad"))
            bad = dst / "foreign"
            bad.mkdir()
            for lines in [
                rows[:-1],
                rows + [rows[-1]],
                [rows[0], rows[2], *rows[2:]],
                [*rows[:-1], rows[-1].rsplit(b",", 1)[0] + b",nan\n"],
            ]:
                (bad / p.name).write_bytes(b"".join(lines))
                expect_error(lambda: d.evaluate(bad, dst / "bad"))
            expect_error(lambda: d.predict(lambda t: lambda r: 1.1, dst / "invalid"))
    if "--stress" in sys.argv:
        from .robust import stress

        v = stress(load_dataset("D6"), dst / "d6-stress", cap=98, segments=2)
        check(v["versions"] == 981 and abs(v["minimum"] - 3825 / 5886) < 1e-10, "Radio minimum")
        q = stress(load_dataset("KP"), dst / "kp-stress")
        check(q["versions"] == 664 and sum(q["uses"].values()) == 5320, "Kp roster")
    print("Passed")


if __name__ == "__main__":
    with TemporaryDirectory() as d:
        run(Path(d))
