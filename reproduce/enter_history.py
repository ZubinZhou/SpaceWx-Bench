"""A three-file D2 integration test that does not require the mutable 2026 prefix.

Use the parameter-free example only. A trainable factory needs the earlier
histories supplied by the original prediction API. Keep grading separate.
"""

import argparse
import hashlib
import json
from pathlib import Path
import sys

import numpy as np


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def run(root, cache, out):
    sys.path[:0] = [str(root / "experiments/refresh"), str(root / "reproduce")]
    import entrant
    from enter_refresh import check, check_entry, contestant, inspect
    from threadpoolctl import threadpool_limits

    # Use no hidden cache or scoring truth. Validate the pinned editions,
    # including the previous December required by the earliest forecast.
    years = (2024, 2025)
    hashes = {}
    for year in (2023, *years):
        hashes[str(year)] = hashlib.sha256(entrant.yearly(cache, year)).hexdigest()
    check(len(entrant.NAMES) == len(set(entrant.NAMES)) == 13, "Views")
    out.mkdir(parents=True, exist_ok=False)
    rows = []
    with threadpool_limits(limits=1):
        for year in years:
            for name in entrant.NAMES:
                # This rule uses no training examples. Supply a zero-row batch.
                one = contestant(year, name, entrant.VIEWS[name].copy(),
                                 np.empty((0, 5, 72)), np.empty((0, 4)))
                entrant.emit(cache, year, name, out / f"{year}_{name}.csv", one)
        # No call to the verifier until both complete forecast sets are on disk.
        for year in years:
            raw = inspect(cache, year)
            for name in entrant.NAMES:
                f = out / f"{year}_{name}.csv"
                path = f.with_suffix("")
                entrant.grade(cache, year, name, f, path)
                rows.append(check_entry(year, name, raw, f, path))
    result = dict(entrant=digest(root / "reproduce/enter_refresh.py"),
                  runner=digest(Path(__file__)), files=hashes, rows=sum(r["n"] for r in rows),
                  scored=len(rows) * 24, years=years, training_rows=0, tests=rows)
    with (out / "history.json").open("x", encoding="ascii", newline="\n") as f:
        f.write(json.dumps(result, indent=2, sort_keys=True, allow_nan=False) + "\n")
    print("Checked", result["rows"], "forecasts and", result["scored"], "scores")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("cache", type=Path)
    cli.add_argument("out", type=Path)
    cli.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    args = cli.parse_args()
    run(args.root, args.cache, args.out)
