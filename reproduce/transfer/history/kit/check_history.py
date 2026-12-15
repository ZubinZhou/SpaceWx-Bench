"""Check every output identity, transitions, and negative controls of the history study.

Use offline after running history.py. This is also the manuscript evidence check
for the supplement. It needs no raw provider messages and sends no requests.
"""

import sys
import json
from pathlib import Path
from argparse import ArgumentParser
from collections import Counter

sys.path.insert(0, str(Path(__file__).resolve().parent))
import history as h

RECEIPT = "bf32143eb621f75af9f69bdc8ee4b83d649c32492f604412385f3510c4ff943e"


def require(val, message):
    if not val:
        raise ValueError(message)


def transition(rows):
    results = {(r["panel"], r["cell"], r["rule"]): r["result"] for r in rows}
    require(len(results) == len(rows) == 96, "complete year ledger")
    keys = sorted(set((p, y) for p, y, _ in results))
    require(
        len(keys) == 48 and all((p, y, r) in results for p, y in keys for r in h.RULES),
        "year coverage",
    )
    pairs = [(results[p, y, "expire"], results[p, y, "asof"]) for p, y in keys]
    matrix = Counter(a + "_to_" + b for a, b in pairs)
    switches = [
        f"{p}-{y}" for (p, y), (a, b) in zip(keys, pairs, strict=True) if a != b
    ]
    return dict(transitions=dict(sorted(matrix.items())), switches=switches)


def verify(raw):
    require(h.sha(raw["verification.json"]) == RECEIPT, "receipt identity")
    receipt = json.loads(raw["verification.json"])
    require(
        {k: h.sha(v) for k, v in raw.items() if k != "verification.json"}
        == receipt["files"],
        "artifact identity",
    )
    require(
        receipt["sql_erasing_counts"] == 354 and receipt["rows"] == 122346,
        "calculation coverage",
    )
    years = transition(h.data(raw["years.csv"]))
    require(
        years["transitions"]
        == {
            "separated_to_separated": 27,
            "separated_to_tie": 4,
            "tie_to_separated": 2,
            "nonpositive_to_nonpositive": 10,
            "tie_to_tie": 5,
        },
        "transitions",
    )
    summary = h.data(raw["summary.csv"])
    shared = h.data(raw["shared.csv"])
    joined = {(r["panel"], r["rule"]): r for r in summary}
    require(len(summary) == len(joined) == 12 and len(shared) == 12, "samples")
    for row in summary + shared:
        if row["panel"] != "split":
            require(
                int(row["file"]) > int(row["month"]) > 0, "pooled or matched comparison"
            )
    seq = [receipt["full_years"][r]["separated"] for r in ("sealed", "expire", "asof")]
    require(seq == [30, 31, 29], "year thresholds")
    products = [r for r in h.data(raw["product.csv"]) if r["step"] == "0"]
    require(
        [int(r["change2"]) for r in products] == [-2299, -2323], "version sensitivity"
    )
    return dict(
        **years,
        full_years=receipt["full_years"],
        receipt=RECEIPT,
        rows=receipt["rows"],
        erasing_cells=receipt["sql_erasing_counts"],
        paired_comparisons=len(shared),
        changed_active={k: int(joined[k, "asof"]["changed_active"]) for k in h.SEALED},
        product_deltas={r["rule"]: r["change"] for r in products},
    )


def negatives(raw):
    tested = []

    def reject(label, fn):
        try:
            fn()
        except ValueError:
            tested.append(label)
        else:
            raise ValueError("missed corruption " + label)

    for name in sorted(raw):
        reject(name, lambda: verify({**raw, name: raw[name] + b"x"}))
    rows = h.data(raw["years.csv"])
    reject("duplicated year", lambda: transition(rows[:-1] + [rows[0]]))
    reject(
        "future issue",
        lambda: h.access({}, "N15", h.date(2015, 1, 2), "2015-01-01T23:00:00Z"),
    )
    item = dict(
        stamp="2015-03-02T23:30:59Z",
        second="",
        x="130",
        key="A",
        f1="140",
        f2="150",
        f3="155",
    )
    reject("unresolved tie", lambda: h.unique([item, {**item, "key": "B", "x": "129"}]))
    reject("input changed", lambda: h.run(b"not the frozen study", b""))
    day = h.date(2015, 3, 2)
    report = {("N15", str(day)): [item]}
    require(h.access(report, "N15", day, "2015-03-02T23:00:00Z") is None, "own cutoff")
    require(
        h.access(report, "N15", day, "2015-03-03T23:00:00Z") == item, "later cutoff"
    )
    timing = {
        ("N24", "2024-02-27"): [
            {**item, "stamp": "2024-02-27T22:00:59Z", "second": "2024-02-28T19:27:46Z"}
        ]
    }
    d = h.date(2024, 2, 27)
    require(
        h.access(timing, "N24", d, "2024-02-27T23:00:00Z") is None,
        "later archive timestamp",
    )
    require(
        h.access(timing, "N24", d, "2024-02-28T23:00:00Z") is not None,
        "archive now usable",
    )
    require(len(tested) == 10, "negative controls")
    return tested


def main():
    p = ArgumentParser(description=__doc__)
    p.add_argument("directory", type=Path)
    p.add_argument("out", type=Path)
    a = p.parse_args()
    raw = {f.name: f.read_bytes() for f in a.directory.iterdir() if f.is_file()}
    audit = verify(raw)
    audit["controls"] = negatives(raw)
    audit["credit"] = raw["CREDIT.txt"].decode().strip()
    b = h.encoded(audit)
    with a.out.open("xb") as f:
        f.write(b)
    print(
        "Verified",
        audit["rows"],
        "issued rows,",
        len(audit["controls"]),
        "negative controls",
        h.sha(b),
    )


if __name__ == "__main__":
    main()
