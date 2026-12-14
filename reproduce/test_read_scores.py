"""Check the one-file arithmetic reader, including faults below the ZIP checksum."""
import csv
from hashlib import sha256
import importlib.util
import io
import json
from pathlib import Path
import platform
import subprocess
import sys
from zipfile import ZipFile

READER = Path(__file__).resolve().with_name("read_scores.py")
spec = importlib.util.spec_from_file_location("reader", READER)
sc = importlib.util.module_from_spec(spec)
spec.loader.exec_module(sc)


def points(result):
    d2, d6 = result["d2"], result["d6"]
    for event, values in (("entry", [0.810, 1.708, -0.437]), ("occupancy", [-7.161, 0.008, -17.111])):
        actual = [round(d2[event][s]["difference"], 3) for s in ("all", "complete", "gap")]
        sc.check(actual == values, "D2 points")
    sc.check(round(d2["early_signed_percent"], 1) == 96.7, "D2 early years")
    sc.check(d6["conditions"] == 1476 and d6["coefficient_sets"] == 72, "Equations")
    expected = {
        "21": ([-1.225, -0.814, -0.600, -0.456], [-1.232, -1.458], (982, 657)),
        "45": ([-1.599, -1.080, -0.921, -0.614], [-1.179, -1.444], (976, 638)),
        "69": ([-1.627, -1.083], [], (0, 0)),
    }
    for lead, (add, fixed, support) in expected.items():
        row = d6["results"][lead]
        diff = row["delta"]
        sc.check([round(diff[k], 3) for k in sc.ARMS if k in diff] == add, "D6 points")
        sc.check([round(x, 3) for x in row["fixed"].values()] == fixed, "Replacement")
        sc.check((row["counts"]["common"], row["counts"]["changed"]) == support, "Dates")


class Edited:
    """Apply one in-memory CSV edit while keeping all the other fields intact."""
    def __init__(self, source, file, change):
        self.source = source
        self.file = file
        rows = list(sc.csv_rows(source, file))
        change(rows)
        buf = io.StringIO(newline="")
        writer = csv.DictWriter(buf, list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
        self.value = buf.getvalue().encode("utf8")
        sc.check(self.value != source.read(file), "No edit")

    def read(self, file):
        return self.value if file == self.file else self.source.read(file)


def check_faults(package, result):
    rejected = []

    def expect(test, reason):
        try:
            test()
        except ValueError as error:
            if reason not in str(error):
                raise
            rejected.append(reason)
        else:
            raise ValueError("Accepted " + reason)

    expect(lambda: sc.audit(READER), "Expected Evidence ZIP")
    data = package.read_bytes()
    sc.check(sha256(data).hexdigest() == sc.SHA, "Outer package")
    for file in ("companions/increment/revisions/SpaceWx-Bench-Review.zip",
                 "SpaceWx-Bench-Paired.zip", "SpaceWx-Bench-Conditional.zip",
                 "SpaceWx-Bench-Increments.zip"):
        with ZipFile(io.BytesIO(data)) as z:
            if file == "SpaceWx-Bench-Conditional.zip":
                def select(rows):
                    return next(r for r in rows if (r["period"], r["sample"], r["learner"],
                                r["task"], r["old"], r["new"]) ==
                                ("2025", "old1_new1", "tree", "occupancy", "48", "24"))

                missing = Edited(z, "strata.csv", lambda a: a.remove(select(a)))
                expect(lambda: sc.storm(missing), "yearly cells")
                changed = Edited(z, "strata.csv", lambda a: select(a).update(D="0.2"))
                expect(lambda: points(dict(result, d2=sc.storm(changed))), "D2 points")
            data = z.read(file)

    def on_day(rows):
        return next(r for r in rows if r["date"] == "2023-03-15")

    with ZipFile(io.BytesIO(data)) as z:
        daily = sc.RADIO + "daily.csv"
        late = Edited(z, daily, lambda a: on_day(a).update(eligible_utc="2023-03-15T19:59:59Z"))
        expect(lambda: sc.radio(late), "label clock")
        # The reference predictions and counts stay unchanged. Only the
        # stationarity check can detect this altered training response here.
        target = Edited(z, daily, lambda a: on_day(a).update(flux="137"))
        expect(lambda: sc.radio(target), "equations")
        # One training row becomes unavailable, consistent with a later release.
        stamp = "2023-12-05T00:00:00Z"
        retimed = Edited(z, daily, lambda a: on_day(a).update(eligible_utc=stamp, modified_utc=stamp))
        expect(lambda: sc.radio(retimed), "scaling")

        def delay(rows):
            r = next(t for t in rows if t["origin"] == "2023-12-31" and t["kind"] == "RSGA")
            r["archive_utc"] = "2024-01-01T00:00:00Z"

        clock = Edited(z, sc.RADIO + "documents.csv", delay)
        expect(lambda: sc.radio(clock), "copy clock")
        doubled = Edited(z, sc.FIT + "predictions.csv", lambda a: a.append(a[0]))
        expect(lambda: sc.radio(doubled), "duplicate")
        earlier = Edited(z, sc.FIT + "predictions.csv", lambda a: a[0].update(H_plus="0"))
        expect(lambda: sc.radio(earlier), "H_plus")
    return rejected


def run(package, out):
    raw = subprocess.check_output([sys.executable, "-IBS", READER, package])
    result = json.loads(raw)
    points(result)
    rejected = check_faults(package, result)
    receipt = dict(platform=platform.system(), python=platform.python_version(),
                   checker=sha256(READER.read_bytes()).hexdigest(),
                   test=sha256(Path(__file__).read_bytes()).hexdigest(),
                   rejected=rejected, scores=result)
    with out.open("x", encoding="ascii", newline="\n") as fp:
        fp.write(json.dumps(receipt, indent=2, sort_keys=True) + "\n")
    print("Checked", result["d6"]["conditions"], "conditions and rejected", len(rejected), "faults")


if __name__ == "__main__":
    run(Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve())
