"""Rebuild the auxiliary D6 development sample from the fixed records kit."""

import csv, hashlib, io, zipfile, json, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def digest(data):
    return hashlib.sha256(data).hexdigest()


def build(out):
    src = ROOT / "kits/SpaceWx-Bench-Records.zip"
    assert (
        digest(src.read_bytes())
        == "caae96368b06266abff10c6b421e4a7b508e170b20a700dbab0b82d39de03ecb"
    )
    with zipfile.ZipFile(src) as source:
        manifest = json.loads(source.read("inputs.json"))
        data = source.read("inputs.zip")
    with zipfile.ZipFile(io.BytesIO(data)) as z:

        def load(name):
            b = z.read(name + ".csv")
            assert digest(b) == manifest[name + ".csv"]
            return list(csv.DictReader(io.StringIO(b.decode())))

        truth = {r["day"]: r for r in load("target")}
        rows = []
        for r in load("N15-base"):
            y = truth[r["target"]]
            assert (
                "2015" <= r["target"] < "2023"
                and y["version"].endswith("Z")
                and y["version"] < "2023-12-31"
            )
            active = r["active"] == "1"
            rows.append(
                dict(
                    issue_utc=r["deadline"],
                    target_utc=r["target"] + "T20:00:00Z",
                    lead_h=21 + 24 * (int(r["step"]) - 1),
                    current=int(r["x"]) / 2 if active else "",
                    forecast=int(r["raw"]) / 2 if active else "",
                    prior=r["prior"],
                    reserve="" if active else r["backup"],
                    flux=y["flux"],
                    label_copy_utc=y["version"],
                )
            )
    s = io.StringIO()
    w = csv.DictWriter(s, fieldnames=list(rows[0]), lineterminator="\n")
    w.writeheader()
    w.writerows(rows)
    b = s.getvalue().encode()
    with zipfile.ZipFile(out, "x") as z:
        z.writestr(
            zipfile.ZipInfo("history.csv", (2026, 12, 13, 0, 0, 0)),
            b,
            compress_type=8,
            compresslevel=9,
        )
    print(len(rows), digest(b))
    dest = ROOT / "spacewx/data/history.zip"
    if dest.is_file():
        with zipfile.ZipFile(dest) as z:
            assert z.read("history.csv") == b


if __name__ == "__main__":
    build(Path(sys.argv[1]))
