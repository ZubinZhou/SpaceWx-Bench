"""Export or restore the public forecast fields. Never export persistence or test labels.

To reproduce with --reuse, reconstruct observation-derived backups from the
locked local history at the original issue time. Do not refit a predictor.
"""

import argparse
import csv
import json
from hashlib import sha256
from pathlib import Path

PUBLIC = [
    "task",
    "issue_utc",
    "target_utc",
    "lead",
    "group",
    "fold",
    "strict",
    "flex",
    "constant",
    "gaps",
    "ridge_update",
]
ORIGINAL = PUBLIC[:8] + ["base", "current", "constant", "last", "gaps"]
RECAP = "projection.json"


def need(test, why):
    if not test:
        raise ValueError(why)


def sha(path):
    return sha256(path.read_bytes()).hexdigest()


def export(source, out):
    """Only the author's reference run needs to export this projection."""
    raw = source / "predictions.csv"
    seal = json.loads((source / "seal.json").read_bytes())
    obs = json.loads((source / "observations.json").read_bytes())
    need(sha(raw) == seal["predictions"] == obs["predictions"], "Forecast seal")
    need(sha(source / "evaluation.csv") == obs["evaluation"], "Score ledger identity")
    out.mkdir(exist_ok=False, parents=True)
    public = out / "predictions.csv"
    n = n_ridge = 0
    with (
        raw.open(newline="", encoding="utf8") as src,
        public.open("x", newline="", encoding="utf8") as dst,
    ):
        rows = csv.DictReader(src, strict=True)
        need(rows.fieldnames == ORIGINAL, "Unexpected forecast schema")
        w = csv.DictWriter(dst, PUBLIC, lineterminator="\n", extrasaction="ignore")
        w.writeheader()
        for r in rows:
            n += 1
            # When Ridge coincides with the fallback, reconstruct via the fallback.
            # Transfer contains only the last-speed-or-400 backup, never a Ridge update.
            if r["task"] in ("Wind", "Dst") and float(r["current"]) != float(r["base"]):
                r["ridge_update"] = r["current"]
                n_ridge += 1
            w.writerow(r)
    need(n == seal["n"], "Size")
    for name in ("seal.json", "observations.json"):
        (out / name).write_bytes((source / name).read_bytes())
    manifest = dict(
        public_predictions_sha256=sha(public),
        public_columns=PUBLIC,
        rows=n,
        ridge_updates=n_ridge,
        omitted=["base", "last", "current"],
        original_predictions_sha256=seal["predictions"],
        original_evaluation_sha256=obs["evaluation"],
        note=(
            "seal.json and observations.json cover the complete local files. "
            "This manifest identifies the public projection. Rebuild omitted backups "
            "from the local history, then verify the original forecast digest before scoring."
        ),
    )
    (out / RECAP).write_bytes((json.dumps(manifest, indent=2) + "\n").encode())


def restore(args):
    import numpy as np
    import pandas as pd
    import generate as g

    source, out = args.source, args.out
    reg = json.loads((source / RECAP).read_bytes())
    seal = json.loads((source / "seal.json").read_bytes())
    obs = json.loads((source / "observations.json").read_bytes())
    public = source / "predictions.csv"
    need(
        sha(public) == reg["public_predictions_sha256"]
        and reg["original_predictions_sha256"] == seal["predictions"] == obs["predictions"]
        and reg["original_evaluation_sha256"] == obs["evaluation"]
        and seal["protocol"] == g.PROTOCOL == sha(g.HERE / "protocol.md"),
        "Forecast metadata",
    )
    f = pd.read_csv(public, float_precision="round_trip", dtype={"group": str, "fold": str})
    need(
        f.columns.tolist() == reg["public_columns"] == PUBLIC
        and reg["rows"] == len(f) == seal["n"] == 32319
        and f.ridge_update.count() == reg["ridge_updates"]
        and set(f.task) == set(g.SIZES),
        "Projection schema",
    )
    n = len(f)
    base, current, last = (np.full(n, np.nan) for _ in range(3))
    with g.kit(args) as bundle:
        for task in ("Wind", "Dst"):
            history, _ = g.pipeline(args, bundle, task)
            q = f.loc[f.task == task]
            x = history(g.replay.clocks(q.issue_utc))
            latest = x[:, 0].astype("float64")
            base[q.index] = last[q.index] = np.where(np.isfinite(latest), latest, q.constant)
            need(
                (q.ridge_update.isna() | np.isfinite(x[:, :24]).all(axis=1)).all(), "Ridge history"
            )
            current[q.index] = np.where(q.ridge_update.isna(), base[q.index], q.ridge_update)
    data = args.cache / "spacecraft"
    g.spacecraft.validate(g.CORE, data)
    for task in ("psp", "solo"):
        q = f.loc[f.task == task]
        need(not q.ridge_update.notna().any(), "No transfer Ridge")
        _, speed = g.spacecraft.candidates(g.build, data, task)
        u = pd.to_datetime(q.issue_utc, utc=True) - pd.Timedelta(hours=2)
        z = speed.reindex(u).to_numpy(dtype=float)
        base[q.index] = 400.0
        current[q.index] = last[q.index] = np.where(np.isfinite(z), z, 400.0)
    need(np.isfinite([base, current, last]).all(), "Missing backstop")
    out.mkdir(parents=True, exist_ok=False)
    g.table(out / "predictions.csv", f.assign(base=base, last=last, current=current)[ORIGINAL])
    need(sha(out / "predictions.csv") == seal["predictions"], "Original forecast digest")
    (out / "seal.json").write_bytes((source / "seal.json").read_bytes())
    print("Restored and verified all", n, "predictions before evaluation")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("stage", choices=["export", "restore"])
    for field in ("source", "out"):
        p.add_argument("--" + field, required=True, type=Path)
    for field in ("cache", "calendar", "kit"):
        p.add_argument("--" + field, type=Path)
    a = p.parse_args()
    if a.stage == "export":
        export(a.source, a.out)
    else:
        need(a.cache and a.calendar, "Restoration requires a source cache and calendar")
        restore(a)
