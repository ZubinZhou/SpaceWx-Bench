"""Recompute matched Surya image-age scoring from public squared errors."""

import argparse
import csv
from hashlib import sha256
import json
from pathlib import Path

import numpy as np


HOUR = 3_600_000_000_000
DAY = 24 * HOUR
SEED = 314159
ARMS = (
    "scalar",
    "shared_recent",
    "shared_old",
    "refit_recent",
    "refit_old",
    "date_only",
    "age_only_recent",
    "age_only_old",
    "date_age_recent",
    "date_age_old",
    "scalar_date",
    "scalar_date_age_recent",
    "scalar_date_age_old",
    "registered_reference",
)
COLUMNS = (
    "issue_utc",
    "target_utc",
    "recent_age_hours",
    "old_age_hours",
    *(f"sqerr_{name}" for name in ARMS),
)
PAIRS = {
    "primary_old_minus_recent": ("shared_old", "shared_recent"),
    "refit_old_minus_recent": ("refit_old", "refit_recent"),
    "shared_recent_minus_scalar": ("shared_recent", "scalar"),
    "shared_old_minus_scalar": ("shared_old", "scalar"),
    "refit_recent_minus_scalar": ("refit_recent", "scalar"),
    "refit_old_minus_scalar": ("refit_old", "scalar"),
    "age_only_old_minus_recent": ("age_only_old", "age_only_recent"),
    "date_age_old_minus_recent": ("date_age_old", "date_age_recent"),
    "scalar_date_age_old_minus_recent": ("scalar_date_age_old", "scalar_date_age_recent"),
    "shared_recent_minus_scalar_date_age": ("shared_recent", "scalar_date_age_recent"),
    "shared_old_minus_scalar_date_age": ("shared_old", "scalar_date_age_old"),
    "shared_recent_minus_registered_reference": ("shared_recent", "registered_reference"),
    "shared_old_minus_registered_reference": ("shared_old", "registered_reference"),
}


def time_ns(stamp):
    if len(stamp) != 20 or not stamp.endswith("Z"):
        raise ValueError("Issue and target timestamps must be UTC seconds")
    return int(np.datetime64(stamp[:-1], "ns").astype("int64"))


def start_of_year(year):
    return time_ns(f"{year}-01-01T00:00:00Z")


def read_seed(path, task, expected_digest, issue_digest):
    data = path.read_bytes()
    if sha256(data).hexdigest() != expected_digest:
        raise ValueError(f"The seed bytes differ from their frozen checksum: {path.name}")
    reader = csv.DictReader(data.decode("utf-8").splitlines(), strict=True)
    if tuple(reader.fieldnames or ()) != COLUMNS:
        raise ValueError(f"Unexpected public seed columns: {path.name}")
    rows = list(reader)
    if not rows:
        raise ValueError(f"No public replay rows: {path.name}")
    issues = np.asarray([time_ns(row["issue_utc"]) for row in rows], dtype="<i8")
    targets = np.asarray([time_ns(row["target_utc"]) for row in rows], dtype="<i8")
    years = np.asarray([int(row["issue_utc"][:4]) for row in rows])
    ages = np.asarray([[float(row[name]) for name in COLUMNS[2:4]] for row in rows])
    errors = np.asarray([[float(row[name]) for name in COLUMNS[4:]] for row in rows])
    if (
        np.any(np.diff(issues) <= 0)
        or not np.all(targets - issues == (72 if task == "c1" else 24) * HOUR)
        or not np.isin(years, [2023, 2024]).all()
        or sha256(issues.tobytes()).hexdigest() != issue_digest
    ):
        raise ValueError(f"Invalid issue/target identities: {path.name}")
    if not (
        np.isfinite(ages).all()
        and np.all((ages[:, 0] > 0) & (ages[:, 0] <= 72))
        and np.all((ages[:, 1] >= 21 * 24) & (ages[:, 1] <= 35 * 24))
        and np.isfinite(errors).all()
        and np.all(errors >= 0)
    ):
        raise ValueError(f"Invalid image age or squared error: {path.name}")
    return issues, years, ages[:, 0], errors


def bootstrap(task, clocks, years, errors):
    generator = np.random.default_rng(SEED)
    totals = {}
    for year in np.unique(years):
        current = years == year
        elapsed = clocks[current] - start_of_year(year)
        values = np.column_stack((errors[current], np.ones(current.sum())))
        if task == "c1":
            block = elapsed // (27 * DAY)
            block_sums = np.array([values[block == key].sum(axis=0) for key in np.unique(block)])
            sample = generator.integers(len(block_sums), size=(2000, len(block_sums)))
            totals[int(year)] = block_sums[sample].sum(axis=1)
        else:
            grid = 3 * HOUR
            if np.any(elapsed % grid):
                raise ValueError("D2 issues must be on the registered three-hour grid")
            slots = (start_of_year(year + 1) - start_of_year(year)) // grid
            table = np.zeros((slots, values.shape[1]))
            table[elapsed // grid] = values
            lengths = np.minimum(28 * 8, slots - np.arange(0, slots, 28 * 8))
            cumulative = np.vstack(
                (np.zeros((1, table.shape[1])), np.tile(table, (2, 1)).cumsum(axis=0))
            )
            starts = generator.integers(0, slots, size=(4000, len(lengths)))
            totals[int(year)] = (cumulative[starts + lengths] - cumulative[starts]).sum(axis=1)
    return totals


def summarize(task, clocks, years, recent_age, errors):
    day_span = 27 if task == "c1" else 28
    observed_years = tuple(map(int, np.unique(years)))
    offsets = np.asarray([time - start_of_year(year) for time, year in zip(clocks, years)])
    blocks = offsets // (day_span * DAY)
    totals = bootstrap(task, clocks, years, errors)

    def occupied(mask, selected_years):
        return sum(len(np.unique(blocks[mask & (years == y)])) for y in selected_years)

    result = {}
    for scope, selected in {
        "pooled": observed_years,
        **{str(y): (y,) for y in observed_years},
    }.items():
        mask = np.isin(years, selected)
        block_count = occupied(mask, selected)
        rmse = dict(zip(ARMS, np.sqrt(errors[mask].mean(axis=0)).tolist()))
        intervals = {}
        if block_count >= 2:
            draws = sum(totals[y] for y in selected)
            draws = draws[draws[:, -1] > 0]
            draw_rmse = np.sqrt(draws[:, :-1] / draws[:, -1, None])
            intervals = {
                contrast: np.quantile(
                    draw_rmse[:, ARMS.index(left)] - draw_rmse[:, ARMS.index(right)], [0.025, 0.975]
                ).tolist()
                for contrast, (left, right) in PAIRS.items()
            }
        contrast_points = {
            label: {"delta_rmse_nt": rmse[left] - rmse[right], "paired_ci95_nt": intervals.get(label)}
            for label, (left, right) in PAIRS.items()
        }
        age_windows = {}
        for ceiling in (6, 24):
            keep = mask & (recent_age <= ceiling)
            detail = (
                dict(zip(ARMS, np.sqrt(errors[keep].mean(axis=0)).tolist())) if keep.any() else None
            )
            age_windows[str(ceiling)] = {
                "origins": int(keep.sum()),
                "occupied_calendar_blocks": occupied(keep, selected),
                "rmse_nt": detail,
                "primary_old_minus_recent_nt": detail["shared_old"] - detail["shared_recent"]
                if detail
                else None,
            }
        result[scope] = {
            "origins": int(mask.sum()),
            "occupied_calendar_blocks": block_count,
            "rmse_nt": rmse,
            "contrasts": contrast_points,
            "descriptive_recent_age_windows_hours": age_windows,
        }
    return result


def compare(actual, expected, path, numeric):
    if isinstance(expected, (dict, list)):
        if type(actual) is not type(expected) or len(actual) != len(expected):
            raise ValueError(f"Replay structure differs: {path}")
        if isinstance(expected, dict) and actual.keys() != expected.keys():
            raise ValueError(f"Replay fields differ: {path}")
        iterator = expected.items() if isinstance(expected, dict) else enumerate(expected)
        for key, recorded in iterator:
            compare(actual[key], recorded, f"{path}/{key}", numeric)
    elif isinstance(expected, float):
        difference = abs(actual - expected)
        if not np.isfinite(difference) or difference > 1e-10:
            raise ValueError(f"Replay value differs: {path}")
        numeric.append(difference)
    elif actual != expected:
        raise ValueError(f"Replay value differs: {path}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--out", type=Path, help="Save scorer outputs as JSON instead of printing all results"
    )
    parser.add_argument("--study", type=Path, required=True, help="Verified public study directory")
    args = parser.parse_args()
    records = json.loads((args.study / "expected.json").read_text(encoding="utf-8"))
    result = {}
    differences = []
    for name, record in records.items():
        task = record["task"]
        if task not in ("c1", "c2") or record["bootstrap_seed"] != SEED:
            raise ValueError(f"Unexpected replay task or random seed: {name}")
        data = read_seed(
            args.study / "data" / f"{name}.csv",
            task,
            record["seed_sha256"],
            record["paired_issue_sha256"],
        )
        result[name] = summarize(task, *data)
        compare(result[name], record["results"], name, differences)
    verification = {
        "status": "passed",
        "panels": len(result),
        "numeric_score_checks": len(differences),
        "maximum_absolute_difference_nt": max(differences),
    }
    payload = (
        json.dumps({"verification": verification, "results": result}, indent=2, allow_nan=False)
        + "\n"
    )
    if args.out:
        with args.out.open("x", encoding="utf-8", newline="\n") as stream:
            stream.write(payload)
        print(json.dumps(verification))
    else:
        print(payload, end="")


if __name__ == "__main__":
    main()
