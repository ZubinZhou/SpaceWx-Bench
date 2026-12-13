"""Score retrospective, outcome-selected D2 forecasts against a *local* D2 replay.

Example from the source root after rebuilding the paper tables
    python experiments/storm-grid/score.py --run .replay/audit --study PATH --out .replay/storm
No downloaded Dst values, persistence series or per-issue loss files are written.
"""

import argparse
import csv
import hashlib
import json
from datetime import datetime, timedelta
from pathlib import Path

import numpy as np

ARMS = ("shared_old", "shared_recent", "scalar")
POLICIES = ("mean", "carry")
PANELS = (
    "grid",
    "complete_grid",
    "gap_grid",
    "grid_extreme",
    "grid_2023",
    "grid_2024",
    "grid_no_may",
    "minima_grid_events",
    "minima_all",
    "hourly",
    "hourly_complete",
    "hourly_gaps",
    "phase_1",
    "phase_2",
)
MAY = "2024-05-10T19:00:00Z"
FEB = "2023-02-26T22:00:00Z"
SEED, REPEATS = 314159, 10000


def require(ok, message):
    if not ok:
        raise ValueError(message)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read(path):
    return json.loads(path.read_bytes())


def records(path):
    with path.open(encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f, strict=True)
        require(
            reader.fieldnames and len(reader.fieldnames) == len(set(reader.fieldnames)),
            f"Bad header in {path.name}",
        )
        values = list(reader)
    require(
        all(None not in r and None not in r.values() for r in values), f"Ragged table {path.name}"
    )
    return values


def write(path, rows):
    with path.open("x", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def keyed(rows, key):
    x = {r[key]: r for r in rows}
    require(len(x) == len(rows) and "" not in x, "Missing or duplicate key")
    return x


def dt(t):
    parsed = datetime.fromisoformat(t.replace("Z", "+00:00"))
    require(parsed.tzinfo is not None and parsed.utcoffset() == timedelta(0), "Expected UTC")
    return parsed


def locked(study):
    proof = study / "prediction-check.json"
    require(
        sha(proof) == "ca3bea133d66e3c8ca91ac93add6202fc3cff8d1f890f9dd295a92fcc5530b7a",
        "Unknown forecast proof",
    )
    require(sha(study / "before.json") == read(proof)["inputs"], "Pre-forecast seal")
    for record in ("lock.json", "hour-lock.json"):
        require(sha(study / record) == read(study / "before.json")["hashes"][record], "Input lock")
        for path, expected in read(study / record).items():
            if not path.endswith(".py"):
                require(sha(study / path) == expected, "Screen identity " + path)
    return read(proof)


def panels(run, study):
    locked(study)
    base = ((run / "calendar") if (run / "calendar/dst-grid").is_dir() else run) / "dst-grid/inputs"
    before = read(study / "before.json")
    require(sha(base / "hourly.csv") == before["hourly_ledger"], "Local D2 hourly ledger differs")
    require(sha(base / "grid.csv") == read(study / "screen.json")["calendar"], "D2 grid differs")
    full = keyed(records(base / "hourly.csv"), "issue_utc")
    grid = keyed(records(base / "grid.csv"), "issue_utc")
    require(
        len(full) == 26280 and len(grid) == 8760 and all(full.get(t) == r for t, r in grid.items()),
        "Grid or hourly roster",
    )
    require(set(grid) == {t for t in full if dt(t).hour % 3 == 0}, "Off-grid issues")
    require(
        all(dt(r["target_utc"]) - dt(t) == timedelta(hours=24) for t, r in full.items()),
        "Bad D2 horizon",
    )
    strong = {t for t, r in full.items() if float(r["truth_nt"]) <= -100}
    hourly = {t for t in strong if t[:4] in ("2023", "2024")}
    kept = hourly & grid.keys()
    events = {t: full[t]["episode_id"] for t in strong}
    require("" not in events.values(), "Missing episode ID")
    peak = {
        e: min((t for t in hourly if events[t] == e), key=lambda t: (float(full[t]["truth_nt"]), t))
        for e in set(events[t] for t in hourly)
    }
    prior = {t for t in kept if full[t]["legacy_member"] == "1"}
    complete = {t for t in hourly if int(full[t]["missing_cells"]) == 0}
    require(prior == complete & kept, "Different complete cases")
    outside = strong - hourly
    out = dict(
        hourly=len(outside),
        grid=len(outside & grid.keys()),
        episodes=len({events[t] for t in outside}),
        grid_episodes=len({events[t] for t in outside & grid.keys()}),
    )
    require(tuple(out.values()) == (58, 19, 7, 6), "Wrong 2025 counts")
    groups = dict(
        grid=kept,
        complete_grid=prior,
        gap_grid=kept - prior,
        grid_extreme={t for t in kept if float(full[t]["truth_nt"]) <= -200},
        grid_2023={t for t in kept if t[:4] == "2023"},
        grid_2024={t for t in kept if t[:4] == "2024"},
        grid_no_may={t for t in kept if events[t] != MAY},
        minima_grid_events={peak[events[t]] for t in kept},
        minima_all=set(peak.values()),
        hourly=hourly,
        hourly_complete=complete,
        hourly_gaps=hourly - complete,
        phase_1={t for t in hourly if dt(t).hour % 3 == 1},
        phase_2={t for t in hourly if dt(t).hour % 3 == 2},
    )
    require(
        tuple(groups) == PANELS and set.union(kept, groups["phase_1"], groups["phase_2"]) == hourly,
        "Grid phases",
    )
    require(
        [
            len(groups[k])
            for k in (
                "grid",
                "complete_grid",
                "gap_grid",
                "grid_extreme",
                "minima_grid_events",
                "minima_all",
                "hourly",
                "hourly_complete",
            )
        ]
        == [69, 58, 11, 15, 17, 18, 210, 177],
        "Changed membership",
    )
    require(
        {events[t] for t in kept - prior} == {FEB, MAY} and len(groups["grid_extreme"] - prior) == 8,
        "New episodes",
    )
    return full, groups, out


def validate(study, full, groups):
    before = read(study / "before.json")
    for k in (
        "train.json",
        "native.json",
        "views.csv",
        "assignments.json",
        "selection.csv",
        "protocol.md",
        "hourly.md",
    ):
        require(sha(study / k) == before["hashes"][k], "Changed input " + k)
    proof = read(study / "prediction-check.json")
    require(
        sha(study / "before.json") == proof["inputs"]
        and sha(study / "forecasts.csv") == proof["forecasts"],
        "Broken forecast chain",
    )
    roster = read(study / "assignments.json")
    images = read(study / "native.json")
    views = keyed(records(study / "views.csv"), "anchor_utc")
    require(
        set(roster) == groups["hourly"] and set(views) == set(images), "Unexpected roster or view"
    )
    for k, v in views.items():
        require(
            v["feature_sha256"] == images[k]["feature_sha256"]
            and v["nonzero_quality"] == "0"
            and v["channels"] == "13"
            and v["frames"] == "2"
            and dt(v["archive_utc"]) <= dt("2026-12-12T15:28:13Z"),
            "Unqualified image",
        )
        expected = [(dt(k) - timedelta(hours=h)).strftime("%Y/%m/%Y%m%d_%H%M.nc") for h in (1, 0)]
        require([r["key"] for r in images[k]["data"]] == expected, "Invalid two-hour key")

    def ids(pair):
        return {r[n] for a in pair.values() for r in images[a]["data"] for n in ("key", "sha256")}

    train = read(study / "train.json")
    used = {y: set().union(*(ids(v) for v in group.values())) for y, group in train.items()}
    for year, group in train.items():
        require(
            len(group) == proof["train"][year]["train"]
            and all(dt(t) + timedelta(hours=26) < dt(proof["train"][year]["cutoff"]) for t in group),
            "Training cutoff",
        )
    for y, group in train.items():
        for t, v in group.items():
            ages = {
                k: (dt(t) - dt(views[a]["support_end_utc"])).total_seconds() / 3600
                for k, a in v.items()
            }
            require(
                0 < ages["recent"] <= 72 and 504 <= ages["old"] <= 840,
                "Training age outside protocol",
            )
    for t, v in roster.items():
        require(
            not ids(v) & used[t[:4]] and t not in train[t[:4]], "Frame or issue shared with training"
        )
        ages = {
            k: (dt(t) - dt(views[a]["support_end_utc"])).total_seconds() / 3600 for k, a in v.items()
        }
        require(0 < ages["recent"] <= 72 and 504 <= ages["old"] <= 840, "Image age outside protocol")
    data = records(study / "forecasts.csv")
    require({r["policy"] for r in data} == set(POLICIES), "Unexpected policy")
    predictions = {}
    for method in POLICIES:
        values = keyed([r for r in data if r["policy"] == method], "issue_utc")
        require(values.keys() == roster.keys(), "Incomplete forecast coverage")
        predictions[method] = {}
        for t, r in values.items():
            require(
                r["target_utc"] == full[t]["target_utc"]
                and r["missing_cells"] == full[t]["missing_cells"],
                "Alignment",
            )
            require(all(r[k + "_anchor"] == a for k, a in roster[t].items()), "Anchor mismatch")
            vector = np.asarray([float(r[a]) for a in ARMS])
            require(np.isfinite(vector).all(), "Nonfinite prediction")
            predictions[method][t] = vector
            if r["missing_cells"] == "0":
                require(
                    np.array_equal(vector, predictions["mean"][t]),
                    "Unexpected change to complete rows",
                )
    return predictions


def differences(rmse):
    return np.stack((rmse[..., 0] - rmse[..., 1], rmse[..., 1] - rmse[..., 2]), axis=-1)


def metrics(squared_sum, count, weights):
    if weights == "equal":
        return np.sqrt(np.mean(squared_sum / count[..., None], axis=-2))
    return np.sqrt(squared_sum.sum(axis=-2) / count.sum(axis=-1)[..., None])


def fields(v):
    return dict(
        zip(ARMS + ("old_minus_recent", "recent_minus_scalar"), map(float, [*v, *differences(v)]))
    )


def evaluate(full, groups, predictions):
    summary, individual, delete = [], [], []
    for method, given in predictions.items():
        for panel, issues in groups.items():
            events = sorted({full[t]["episode_id"] for t in issues})
            by_event = [[t for t in sorted(issues) if full[t]["episode_id"] == e] for e in events]
            sizes = np.array(list(map(len, by_event)))
            scores = np.stack(
                [
                    np.sum([(given[t] - float(full[t]["truth_nt"])) ** 2 for t in group], axis=0)
                    for group in by_event
                ]
            )
            each = np.sqrt(scores / sizes[:, None])
            sample = np.random.default_rng(SEED).integers(len(events), size=(REPEATS, len(events)))
            common = dict(policy=method, panel=panel)
            for e, n, val in zip(events, sizes, each):
                individual.append({**common, "event_start_utc": e, "issues": int(n), **fields(val)})
            for weights in ("pooled", "equal"):
                base = metrics(scores, sizes, weights)
                more = dict(**common, weight=weights, issues=len(issues), episodes=len(events))
                for i, e in enumerate(events):
                    if len(events) < 2:
                        continue
                    keep = np.arange(len(events)) != i
                    val = metrics(scores[keep], sizes[keep], weights)
                    delete.append({**more, "excluded_event": e, **fields(val)})
                row = {**more, **fields(base)}
                # Two-event subsets describe only those events.
                bands = None
                if len(events) >= 3:
                    boot = metrics(scores[sample], sizes[sample], weights)
                    bands = np.quantile(differences(boot), [0.025, 0.975], axis=0)
                for i, label in enumerate(("old_minus_recent", "recent_minus_scalar")):
                    row[label + "_positive"] = int((differences(each)[:, i] > 0).sum())
                    row[label + "_negative"] = int((differences(each)[:, i] < 0).sum())
                    row[label + "_lo"] = "" if bands is None else float(bands[0, i])
                    row[label + "_hi"] = "" if bands is None else float(bands[1, i])
                summary.append(row)
    return {"summary": summary, "episodes": individual, "leave-one-out": delete}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("run", "study", "out"):
        p.add_argument("--" + name, required=True, type=Path)
    a = p.parse_args()
    full, groups, excluded = panels(a.run, a.study)
    pred = validate(a.study, full, groups)
    results = evaluate(full, groups, pred)
    a.out.mkdir(parents=True, exist_ok=False)
    for key, data in results.items():
        write(a.out / (key + ".csv"), data)
    receipt = dict(
        status="passed",
        scope="Known outcomes, two image folds, no detection or operational claim",
        excluded_2025=excluded,
        bootstrap_draws=REPEATS,
        seed=SEED,
        rows={k: len(v) for k, v in results.items()},
        forecast_proof=sha(a.study / "prediction-check.json"),
        code=sha(Path(__file__)),
        output_hashes={k: sha(a.out / (k + ".csv")) for k in results},
    )
    (a.out / "scoring.json").write_text(
        json.dumps(receipt, indent=2, allow_nan=False) + "\n", encoding="utf8"
    )
    print(
        "Validated 210 storm hours and 18 episodes. See summary.csv for the 69 grid issues and sensitivity checks."
    )


if __name__ == "__main__":
    main()
