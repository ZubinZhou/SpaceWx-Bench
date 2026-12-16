"""Validate and align historical provider windows or the solar study's sealed CSVs."""

from collections import Counter
from pathlib import Path
from get_bmrs import windows
from records import (
    GB,
    HERE,
    CREDIT,
    PANELS,
    check,
    check_lock,
    load,
    sha,
    table,
    pack,
    canonical,
    save,
    unpack,
)

FIELDS = {
    "NDFD": ("publishTime", "forecastDate", "demand"),
    "INDO": (
        "settlementDate",
        "settlementPeriod",
        "startTime",
        "publishTime",
        "demand",
    ),
}


def normalize(folder, kind, exact=False):
    m = load(folder / (kind + ".json"))
    if exact:
        check(m == load(HERE / "origins" / (kind + ".json")), "retrieval identity")
    expected = list(windows(kind, m["days"]))
    check(len(m["windows"]) == len(expected), "window count")
    values = {}
    counts = Counter()
    for item, (start, end, url) in zip(m["windows"], expected, strict=True):
        check((item["start"], item["end"], item["url"]) == (start, end, url), "window")
        f = folder / kind / (start + ".json")
        check(
            sha(f.read_bytes()) == item["sha256"] and item["bytes"] == f.stat().st_size,
            "provider bytes",
        )
        data = load(f)["data"]
        check(len(data) == item["rows"], "row count")
        for r in data:
            check(
                set(r) == {"dataset", *FIELDS[kind]} and r["dataset"] == kind, "schema"
            )
            check(
                start + "T00:00:00Z" <= r["publishTime"] <= end + "T00:00:00Z",
                "date bound",
            )
            check(
                type(r["demand"]) is int and 0 < r["demand"] < 1_000_000, "demand in MW"
            )
            key = tuple(r[c] for c in FIELDS[kind][:2])
            check(
                key not in values or values[key] == r,
                "conflicting duplicate publication",
            )
            if key in values:
                check(r["publishTime"] == start + "T00:00:00Z", "not a boundary")
            values[key] = r
            counts[key] += 1
    check(max(counts.values()) <= 2, "repeated event")
    return table({k: values[key][k] for k in FIELDS[kind]} for key in sorted(values))


def compile_inputs(folder, study, issued, out):
    check_lock()
    fields = {k + ".csv": normalize(folder, k, True) for k in GB}
    for name, part, members in [
        ("inputs", study / "inputs.zip", ["target.csv"]),
        ("issued", issued, [p + "-base.csv" for p in PANELS]),
    ]:
        index = load(HERE / "solar" / (name + ".json"))
        fields.update(unpack(part, index, members))
    fields[CREDIT] = (HERE / CREDIT).read_bytes()
    out.mkdir(exist_ok=False, parents=True)
    meta = pack(out / "inputs.zip", fields)
    save(out / "inputs.json", canonical(meta))
    return meta


if __name__ == "__main__":
    import argparse

    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("provider", type=Path)
    p.add_argument("--solar-study", type=Path)
    p.add_argument("--solar-issued", type=Path)
    p.add_argument("--destination", type=Path)
    opt = p.parse_args()
    if opt.destination:
        check(opt.solar_study and opt.solar_issued, "specify solar paths")
        print(
            compile_inputs(
                opt.provider, opt.solar_study, opt.solar_issued, opt.destination
            )
        )
    else:
        check_lock()
        for kind in GB:
            b = normalize(opt.provider, kind)
            check(
                sha(b) == load(HERE / "inputs.json")[kind + ".csv"], "changed " + kind
            )
            print(kind, sha(b))
