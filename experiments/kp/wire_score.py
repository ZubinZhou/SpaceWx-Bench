"""Compare two archived copies and the effect of recovering previously unretained files."""

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

from evaluate import (
    DAYS,
    H,
    EDGES,
    compare,
    policy,
    blocks,
    output,
    digest,
    require,
    forecasts,
    observations,
    alert_rows,
)
from wire_build import VALUES

WIRE = "87c1fbff7821cdf4df550fe78c561e5d369e95f5decf138157abe359d8851c1c"
HERE = Path(__file__).resolve().parent


def lookup(folder, days):
    """Require an exact physical bin and originating cycle for each join."""
    p = HERE / "wire.csv"
    require(digest(p) == WIRE, "Changed IEM copy")
    messages = pd.read_csv(p)
    rows = messages[messages.state == "chosen"].set_index("scheduled_utc", verify_integrity=True)
    cells = pd.read_csv(folder / "updates.csv")
    use = rows.reindex(cells.scheduled_utc)
    domain = use[VALUES].to_numpy()
    index = 8 * (cells.cycle.to_numpy() < 2) + np.arange(len(cells)) // 4 % 8
    mat = lambda v: np.asarray(v).reshape(len(days), 8, 4)
    third = mat(domain[np.arange(len(cells)), index])
    time = lambda n: mat(pd.to_datetime(use[n], utc=True).array.as_unit("ns").asi8)
    wmo, issued = time("wmo_utc"), time("issued_utc")
    x, printed, modified, clock, _ = forecasts(folder, days)
    require(
        np.all(np.isnan(third) == (wmo == np.iinfo("int64").min))
        and np.all(
            np.isnan(third)
            | ((third >= 0) & (third <= 27) & (issued <= wmo) & (wmo < clock + 12 * H))
        ),
        "Wire cell or time",
    )
    both = np.isfinite(third) & np.isfinite(x)
    dd = (both & (third != np.rint(3 * x))).ravel()
    state = np.select(
        [both, np.isfinite(x), np.isfinite(third)],
        ["both", "ncei_only", "iem_only"],
        default="neither",
    )
    meta = pd.DataFrame(
        dict(
            slot=cells.scheduled_utc,
            status=state.ravel(),
            different=dd.astype(int),
            bins=1,
            issue_diff=(both & (printed != issued)).ravel().astype(int),
            wmo_later=(both & (wmo > clock)).ravel().astype(int),
            modified_later=(both & (modified > clock)).ravel().astype(int),
        )
    )
    ss = (
        meta.groupby("slot")
        .agg(
            dict(
                status="first",
                different="sum",
                bins="sum",
                issue_diff="max",
                wmo_later="max",
                modified_later="max",
            )
        )
        .reset_index()
    )
    counts = ss.status.value_counts()
    ngap = int(counts.get("neither", 0) + counts.get("iem_only", 0))
    restored = int(counts.get("iem_only", 0))
    require(
        np.all((ss.bins == 8) | (ss.bins == 16)) and len(ss) == 2 * (len(days) + 1), "File counts"
    )
    z = third / 3.0
    policies = {
        "ncei": policy(x, printed, clock),
        "iem": policy(z, issued, clock),
        "wmo": policy(z, wmo, clock),
        "wmo_5m": policy(z, wmo, clock + H // 12),
        "wmo_1h": policy(z, wmo, clock + H),
        "restored": policy(
            np.where(np.isnan(x), z, x), np.where(np.isnan(x), issued, printed), clock
        ),
    }
    return policies, ss, ngap, restored, (z, wmo, clock)


def paired(v, j, i):
    return np.isfinite(v[:, :, j]) & np.isfinite(v[:, :, i])


def run(d, t, root, out):
    rows, coverage, alerts, stress, inventory = [], [], [], [], []
    for phase, data, dates, lock in [
        ("kp", d, DAYS, "panel.json"),
        ("kp-2026", t, pd.date_range("2026-01-01", "2026-09-30", tz="UTC"), "later.json"),
    ]:
        for n, h in json.loads((HERE / lock).read_bytes()).items():
            require(digest(data / n) == h, "Changed panel")
        rules, info, missing, restored, _ = lookup(data, dates)
        info.insert(0, "phase", phase)
        inventory.append(info)
        y = observations(data, dates)
        block = blocks(dates)
        bounds = pd.read_csv(root / phase / "availability.csv")
        bounds = bounds[
            (bounds.model == "delayed") & (bounds.radius == 9) & (bounds.budget == restored)
        ]
        require(len(bounds) == 4, "Bound subset")
        for mode, (direct, service, idx) in rules.items():
            for j in range(4):
                aa = direct[:, :, j]
                ok = np.isfinite(aa)
                coverage.append(
                    dict(
                        phase=phase,
                        mode=mode,
                        cycle=j,
                        slots=y.size,
                        issued=int(ok.sum()),
                        from_older=int(((idx[:, :, j] >= 0) & (idx[:, :, j] < j)).sum()),
                        constant=int((idx[:, :, j] < 0).sum()),
                        direct_mae=np.abs(aa[ok] - y[ok]).mean() if ok.any() else None,
                        service_mae=np.abs(service[:, :, j] - y).mean(),
                    )
                )
            for j, i in EDGES:
                initial = paired(rules["ncei"][0], j, i)
                overlap = initial & paired(rules["iem"][0], j, i)
                populations = {"paired": (direct, None), "complete": (service, None)}
                if mode in ("ncei", "iem"):
                    populations["shared"] = (direct, overlap)
                if mode == "restored":
                    populations["added"] = (direct, ~initial)
                    populations["previous"] = (direct, initial)
                for cohort, (v, mask) in populations.items():
                    a, b = v[:, :, j], v[:, :, i]
                    if mask is not None:
                        a, b = np.where(mask, a, np.nan), np.where(mask, b, np.nan)
                    key = dict(phase=phase, mode=mode, new=j, old=i, cohort=cohort)
                    result = compare(a, b, y, block)
                    rows.append({**key, **result})
                    alerts.extend(alert_rows(key, a, b, y, block))
                    if mode == "restored" and cohort == "complete":
                        row = bounds[(bounds.new == j) & (bounds.old == i)].iloc[0]
                        require(
                            missing == row.missing_files
                            and row.lower - 1e-10 <= result["delta"] <= row.upper + 1e-10,
                            "Outside archived sensitivity",
                        )
                        stress.append(
                            dict(
                                **key,
                                missing=missing,
                                recovered=restored,
                                remaining=missing - restored,
                                initial=row.baseline,
                                after=result["delta"],
                                lower=row.lower,
                                upper=row.upper,
                            )
                        )
        print(phase, dict(info.status.value_counts()), "different bins", info.different.sum())
    out.mkdir(exist_ok=False, parents=True)
    for name, arr in [
        ("updates", rows),
        ("coverage", coverage),
        ("thresholds", alerts),
        ("bounds", stress),
    ]:
        output(out / (name + ".csv"), arr)
    pd.concat(inventory, ignore_index=True).to_csv(
        out / "sources.csv", mode="x", lineterminator="\n", index=False
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for k in ["data", "later", "outputs", "out"]:
        p.add_argument(k, type=Path)
    a = p.parse_args()
    run(a.data, a.later, a.outputs, a.out)
