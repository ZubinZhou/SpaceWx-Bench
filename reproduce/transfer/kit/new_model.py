"""A row-local participant. Run away from the labels with the exported CSV as its only input."""

import csv
import sys
from decimal import Decimal
from pathlib import Path


def predict(row):
    if row["available"] == "0":
        return row["backup"]
    # Both components are in sfu. Omit even the history input.
    return format((Decimal(row["reading"]) + Decimal(row["forecast"])) / 2, "f")


def run(source, dest):
    credit = source.with_name(source.name + ".credit.txt")
    with credit.open("rb") as f, dest.with_name(dest.name + ".credit.txt").open("xb") as side:
        side.write(f.read())
    with (
        source.open(encoding="utf8", newline="") as f,
        dest.open("x", encoding="utf8", newline="") as g,
    ):
        records = csv.DictReader(f)
        writer = csv.DictWriter(
            g, fieldnames=[*records.fieldnames, "estimate"], lineterminator="\n"
        )
        writer.writeheader()
        for row in records:
            writer.writerow(dict(row, estimate=predict(row)))


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:]))
