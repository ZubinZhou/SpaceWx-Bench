"""Extract aggregate validation and evaluation metrics only. Run after develop."""

import csv, json, sys
from pathlib import Path
from collections import Counter


def export(root, tasks, method):

    rows = []
    plan = []

    def score(task, subset, metric, n, m, v):
        rows.append(
            dict(
                task=task,
                panel=subset,
                method=method,
                metric=metric,
                scheduled=n,
                verified=m,
                loss=f"{float(v):.8f}",
            )
        )

    for k in tasks:
        path = root / k
        meta = json.loads((path / "selection.json").read_bytes())
        for item in meta:
            info = dict(
                task=k,
                fold=item["fold"],
                criterion=item["criterion"],
                choice=item["chosen"],
                validation_loss=round(item["validation"][item["chosen"]], 9),
                excluded=sum(item["excluded"].values()),
            )
            for part in ("train", "val", "test"):
                data = item[part]
                info[part] = data["n"]
                info[part + "_targets"] = data["unique_targets"]
                info[part + "_start"] = data["issue_first"]
                info[part + "_end"] = data["target_last"]
            plan.append(info)
        if k in ("D1", "D2", "D3"):
            for f in sorted((path / "scores").glob("*.json")):
                r = json.loads(f.read_bytes())
                if k == "D2":
                    c = r["strata"]["calendar"]
                    assert c["a"]["issued"] == c["eligible"]
                    score(
                        k,
                        "dst-grid",
                        "RMSE nT",
                        c["eligible"],
                        c["truth_known"],
                        c["a"]["own_rmse_nt"],
                    )
                    continue
                a = r["submissions"]["a"]
                assert a["issued"] == r["eligible"]
                score(
                    k,
                    r["task"],
                    "RMSE " + r["units"],
                    r["eligible"],
                    r["known_truth"],
                    a["rmse_on_own_issued_known_truth"],
                )
        else:
            for r in csv.DictReader((path / "scores/scores.csv").open()):
                panel = "/".join(
                    r[t] for t in ("period", "clock", "cycle", "lead_h", "labels") if t in r
                )
                score(
                    k,
                    panel,
                    "MAE sfu" if k == "D6" else "Brier",
                    r["scheduled"],
                    r["verified"],
                    r.get("brier", r.get("mae")),
                )
    assert (len(plan), len(rows)) == ((13, 75) if "D1" in tasks else (4, 71))
    return plan, rows
