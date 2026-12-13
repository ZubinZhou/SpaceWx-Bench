"""Exercise the two growing 2026 files with in-memory changes and the original SHA-256 locks.

Use --cache RUN/inputs after a full CPU replay. No network or fresh measurements.
"""
import argparse
import hashlib
from importlib.util import module_from_spec, spec_from_file_location
from io import BytesIO
import json
from pathlib import Path
from zipfile import ZipFile


ROOT = Path(__file__).resolve().parents[1]


def module(name, file):
    spec = spec_from_file_location(name, ROOT / file)
    code = module_from_spec(spec)
    spec.loader.exec_module(code)
    return code


def require(ok, msg):
    if not ok:
        raise ValueError(msg)


def check_file(raw, record, read, growing, length=None):
    expected = record["sha256"]
    name = record.get("file", record.get("path"))
    require(hashlib.sha256(raw).hexdigest() == expected, "Wrong cache entry " + name)
    if growing:
        require(len(raw) == length, "Wrong length " + name)
    clean = BytesIO(raw)
    require(read(clean, record) == raw, "Exact file " + name)
    rejected = []
    variants = {"truncated": raw[:-1], "prepended": b"extra" + raw}
    for label, offset in [("first", 0), ("middle", len(raw) // 2), ("last", len(raw) - 1)]:
        changed = raw[:offset] + bytes([raw[offset] ^ 1]) + raw[offset + 1:]
        variants[label] = changed
        variants[label + "_with_suffix"] = changed + b"synthetic suffix"
    appended = 0
    for label, suffix in [("one_byte", b"x"), ("long", b"synthetic" * 12000)]:
        if growing:
            stream = BytesIO(raw + suffix)
            require(read(stream, record) == raw and stream.tell() == len(raw),
                    "Read outside the snapshot " + name)
            appended += 1
        else:
            variants[label] = raw + suffix
    for key, candidate in variants.items():
        try:
            read(BytesIO(candidate), record)
        except ValueError:
            rejected.append(key)
            continue
        raise ValueError("Accepted " + key + " in " + name)
    return dict(file=name, sha256=expected, bytes=len(raw), accepted_suffixes=appended,
                rejected=rejected)


def verify(cache, kit):
    wind = module("wind_grid", "benchmark/issue_grid/replay.py")
    transfer = module("transfer_data", "experiments/time-transfer/data.py")
    require(wind.digest(kit) == wind.KIT, "Expected the pinned core kit")
    with ZipFile(kit) as release, ZipFile(BytesIO(release.read("r2/public_manifest.zip"))) as inner:
        records = {s["path"]: s for s in json.loads(inner.read("wind_raw_file_manifest.json"))}
    obs = transfer.design()["inputs"]

    def read_transfer(stream, item):
        data = transfer.read_transfer(stream, item)
        transfer.validate(data, item)
        return data

    results = []
    for year, label in ((2025, "solo_annual_2025"), (2026, "solo_later")):
        name = f"wind_merged_hr{year}.txt"
        results.append(check_file((cache / "wind" / name).read_bytes(), records[name],
                                  wind.read_wind, year == 2026, 962856))
        item = obs[label]
        results.append(check_file((cache / "transfer" / item["file"]).read_bytes(),
                                  item, read_transfer, year == 2026, 686880))
    return dict(status="passed", exact=len(results),
                accepted_prefixes=sum(r["accepted_suffixes"] for r in results),
                rejected=sum(len(r["rejected"]) for r in results), files=results)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--cache", type=Path, required=True)
    p.add_argument("--kit", type=Path, help="Default CACHE/release.zip")
    p.add_argument("--out", type=Path, help="New JSON file")
    args = p.parse_args()
    report = verify(args.cache, args.kit or args.cache / "release.zip")
    if args.out:
        with args.out.open("x", encoding="utf-8", newline="\n") as stream:
            json.dump(report, stream, indent=2)
            stream.write("\n")
    print("Passed", report["exact"], "exact files,", report["accepted_prefixes"],
          "unchanged prefixes and", report["rejected"], "negative cases.")
