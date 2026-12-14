"""Build historical forecasts from the core cache. No test outcomes in prediction files."""

from pathlib import Path
import argparse
import hashlib
import json
import io
import sys
from types import SimpleNamespace
from zipfile import ZipFile

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.linear_model import Ridge
from sklearn.preprocessing import StandardScaler
from threadpoolctl import threadpool_limits

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "reproduce"))
import prepare_folds as core
from prepare_folds import (
    HOUR,
    TASKS,
    require,
    utc,
    replay,
    near,
    spacecraft,
    build,
    read,
    digest,
    R2,
    CORE,
)
from forecast import estimator

TASK = dict(zip(("Wind", "Dst", "solo", "psp"), TASKS))
LEADS = (24, 48, 72)
PROTOCOL = "3d88edb881b64162b2f52ba61425090785dbe65c0c58c6cec9f8f25be5e77d7f"
SIZES = {"Wind": [692] * 3, "Dst": [8760, 8752, 8744], "solo": [522] * 3, "psp": [818, 807, 796]}


def save(path, obj):
    with path.open("x", encoding="utf8", newline="\n") as f:
        json.dump(obj, f, indent=2, allow_nan=False)
        f.write("\n")


def table(path, df):
    df.to_csv(path, mode="x", index=False, lineterminator="\n")


def ns(t):
    return pd.DatetimeIndex(t).as_unit("ns").asi8


def h(x):
    return hashlib.sha256(np.ascontiguousarray(x).tobytes()).hexdigest()


def ridge(x, y, z):
    scale = StandardScaler()
    model = Ridge(alpha=1.0).fit(scale.fit_transform(np.asfortranarray(x)), y)
    a = np.where(np.isnan(z), scale.mean_, z)
    return model.predict(scale.transform(np.asfortranarray(a)))


def model(name, x, y, z, params):
    """Only historical predictors and eligible training labels reach these fits."""
    good = np.isfinite(z).all(axis=1)
    single = np.isfinite(z[:, :24]).all(axis=1)
    latest = z[:, 0].astype("float64")
    base = np.where(np.isfinite(latest), latest, y.mean())
    direct = (
        ridge(x, y, z)
        if name == "Wind"
        else HistGradientBoostingRegressor(**params).fit(x, y).predict(z)
    )
    current = np.where(single, ridge(x[:, :24], y, z[:, :24]), base)
    return dict(
        strict=np.where(good, direct, np.nan),
        flex=direct,
        base=base,
        current=current,
        constant=y.mean(),
        last=base,
        gaps=(~np.isfinite(z)).sum(axis=1),
    )


def prediction(name, t, k, group, fold, values):
    d = pd.DataFrame(
        dict(
            task=name,
            issue_utc=[utc(v) for v in t],
            target_utc=[utc(v + k * HOUR) for v in t],
            lead=k,
            group=group,
            fold=fold,
            **values,
        )
    )
    require(d[["base", "current", "last", "constant"]].notna().all().all(), "Missing backstop")
    require((d.strict.isna() | (d.strict == d.flex)).all(), "Changed common forecast")
    return d


def kit(args):
    file = args.kit or args.calendar / "artifacts" / "AlphaSolar-Bench-v1.1.0.zip"
    require(digest(file) == core.KIT_SHA, "Use the locked core archive")
    with ZipFile(file) as z:
        manifest = z.read("r2/public_manifest.zip")
    require(hashlib.sha256(manifest).hexdigest() == core.MANIFEST, "Membership drift")
    return ZipFile(io.BytesIO(manifest))


def pipeline(args, bundle, name):
    wind = name == "Wind"
    opts = SimpleNamespace(
        source=(args.cache if wind else args.calendar / "dst-grid/source"), candidate=R2 / "toolkit"
    )
    get_x, get_y, _, identity = (near.wind_pipeline if wind else near.dst_pipeline)(
        opts, bundle, replay
    )
    require(
        identity["exact_files"] == 219
        if wind
        else identity["exact_omni_years"] == list(range(2010, 2026)),
        "Missing data",
    )
    # These audited readers take an ISSUE, not a target, and add their native lead.
    native = 72 if wind else 24
    return get_x, lambda target: get_y(target - native * HOUR)


def near_fits(args, bundle, name, receipts):
    wind = name == "Wind"
    get_x, labels = pipeline(args, bundle, name)
    years = TASKS[TASK[name]]
    spec = json.loads(bundle.read("folds.json"))["c1_wind_b72" if wind else "c2_dst24"]
    params = R2 / "toolkit/tree_parameters.json"
    require(
        digest(params) == "3a75f66276cad15dbee17a71261c54b233d383ced1234b6bb3a44069006ea08f",
        "Parameters",
    )
    if not wind:
        members = replay.record_rows(bundle, "c2_training_memberships.jsonl.gz")
    t = core.schedule(TASK[name])
    year = replay.year_of(t)
    stop = replay.clocks(["2026-01-01T00:00:00Z"])[0]
    for fold in years:
        cut = replay.clocks([spec[fold]["fit_cutoff_utc"]])[0]
        train = (
            replay.clocks(spec[fold]["target_valid_fit_origins_utc"])
            if wind
            else replay.clocks(r["issue_utc"] for r in members if int(fold) in r["tree_fit_years"])
        )
        test = t[year == int(fold)]
        require(
            utc(cut) == f"{int(fold) - 1}-12-05T00:00:00Z"
            and cut <= test.min()
            and np.all(np.diff(train) > 0),
            "Cutoff or order",
        )
        raw = get_x(train)
        require(np.isfinite(raw).all(), "Non-complete training history")
        for k in LEADS:
            timely = train[train + (k + 2) * HOUR < cut]
            y0 = labels(timely + k * HOUR)
            ok = np.isfinite(y0)
            fit = timely[ok]
            x, y = raw[: len(timely)][ok], y0[ok]
            require(np.all(fit + (k + 2) * HOUR < cut) and len(fit) > 0, "Late label")
            eligible = test if wind else test[test + (k + 1) * HOUR <= stop]
            z = get_x(eligible)
            values = model(name, x, y, z, read(params))
            receipts.append(
                dict(
                    task=name,
                    fold=fold,
                    lead=k,
                    source=name,
                    n=len(y),
                    original_n=len(train),
                    late=len(train) - len(timely),
                    unobserved=int((~ok).sum()),
                    cutoff=utc(cut),
                    last_ready=utc(fit[-1] + (k + 2) * HOUR),
                    issued_grid=len(eligible),
                    outside=len(test) - len(eligible),
                    train_issue=h(fit),
                    x=h(x),
                    y=h(y),
                    history=h(z),
                )
            )
            yield prediction(name, eligible, k, fold, fold, values)


def spacecraft_fits(args, receipts):
    data = args.cache / "spacecraft"
    spacecraft.validate(CORE, data)
    frames = {m: spacecraft.candidates(build, data, m) for m in ("psp", "solo")}
    ends = {o["id"]: o["end"] for m in frames for o in build.orbit_data(data, m)[2]}
    for source, name in (("psp", "solo"), ("solo", "psp")):
        rows, speed = frames[source]
        train = rows[(rows.split == "train") & rows.legacy_member].copy()
        other, _ = frames[name]
        grid = other[(other.split == "test") & other.in_domain].copy()
        require(np.array_equal(ns(grid.issue), core.schedule(TASK[name])), "Template mismatch")
        for k in LEADS:
            within = lambda d: d.issue + (k + 1) * spacecraft.H <= d.orbit.map(ends)
            tr = train.loc[within(train)].copy()
            test = grid.loc[within(grid)].copy()
            valid = tr.issue + k * spacecraft.H
            require(
                (valid + spacecraft.H <= build.CUT).all()
                and (test.issue - 25 * spacecraft.H >= build.CUT).all()
                and all(t.startswith(source + "_") for t in tr.orbit)
                and all(t.startswith(name + "_") for t in test.orbit),
                "Mission or time leakage",
            )
            tr["truth"] = speed.reindex(valid).to_numpy()
            used = tr.dropna(subset=["truth"])
            ar, info = estimator(used, ["last"])
            last = test["last"].to_numpy()
            flex = ar(test[["last"]])
            strict = np.where(test.legacy_member, flex, np.nan)
            current = np.where(np.isfinite(last), last, 400.0)
            values = dict(
                strict=strict,
                flex=flex,
                base=400.0,
                current=current,
                constant=info["intercept"],
                last=current,
                gaps=24 - test.n24.to_numpy(),
            )
            receipts.append(
                dict(
                    task=name,
                    fold="transfer",
                    lead=k,
                    source=source,
                    n=len(used),
                    original_n=len(train),
                    late=len(train) - len(tr),
                    unobserved=len(tr) - len(used),
                    cutoff=utc(build.CUT.value),
                    last_ready=utc((used.issue.max() + (k + 1) * spacecraft.H).value),
                    issued_grid=len(test),
                    outside=len(grid) - len(test),
                    train_issue=h(ns(used.issue)),
                    x=h(used["last"].to_numpy()),
                    y=h(used.truth.to_numpy()),
                    history=h(last),
                    train_orbits=sorted(set(used.orbit)),
                    fit=info,
                )
            )
            yield prediction(name, ns(test.issue), k, test.orbit.to_numpy(), "transfer", values)


def forecast(args):
    require(digest(HERE / "protocol.md") == PROTOCOL, "Protocol changed")
    args.out.mkdir(parents=True, exist_ok=False)
    receipts, parts = [], []
    with kit(args) as bundle, threadpool_limits(limits=1):
        for name in ("Wind", "Dst"):
            parts.extend(near_fits(args, bundle, name, receipts))
            print("Generated", name, flush=True)
        parts.extend(spacecraft_fits(args, receipts))
    d = pd.concat(parts, ignore_index=True).sort_values(["task", "issue_utc", "lead"])
    require(
        len(receipts) == 27 and not d.duplicated(["task", "issue_utc", "target_utc"]).any(),
        "Unexpected fits",
    )
    for name, counts in SIZES.items():
        require(d.loc[d.task == name].groupby("lead").size().tolist() == counts, "Schedule " + name)
    table(args.out / "predictions.csv", d)
    save(
        args.out / "seal.json",
        dict(
            protocol=PROTOCOL,
            predictions=digest(args.out / "predictions.csv"),
            n=len(d),
            folds=receipts,
        ),
    )
    print("Sealed", len(d), "forecasts across", len(receipts), "fits")


def attach(args):
    """Lookup verification only after checking the forecast seal."""
    seal = read(args.out / "seal.json")
    require(
        seal["protocol"] == PROTOCOL
        and seal["predictions"] == digest(args.out / "predictions.csv"),
        "Forecast seal mismatch",
    )
    df = pd.read_csv(
        args.out / "predictions.csv", float_precision="round_trip", dtype={"group": str}
    )
    require("truth" not in df, "Unexpected column")
    checks = {}
    with kit(args) as bundle:
        for name, counts in dict(
            Wind=[671, 678, 671], Dst=[8760, 8752, 8744], solo=[419, 422, 420], psp=[349, 347, 347]
        ).items():
            d = df.loc[df.task == name].copy()
            t = replay.clocks(d.target_utc)
            if name in ("Wind", "Dst"):
                _, labels = pipeline(args, bundle, name)
                truth = labels(t)
            else:
                spacecraft.validate(CORE, args.cache / "spacecraft")
                _, speed = spacecraft.candidates(build, args.cache / "spacecraft", name)
                truth = speed.reindex(pd.to_datetime(t, utc=True)).to_numpy()
            d["truth"] = truth
            require(d.groupby("lead").truth.count().tolist() == counts, "Truth support " + name)
            df.loc[d.index, "truth"] = truth
            sub = d.loc[d.lead == (72 if name == "Wind" else 24)].set_index("issue_utc")
            old = args.calendar
            if name == "Dst":
                x = pd.read_csv(old / "dst-grid/inputs/grid.csv").set_index("issue_utc")
                y = pd.read_csv(old / "dst-grid/baselines/grid.csv").set_index("issue_utc")
                prior = x.join(y[["strict_tree", "native_tree"]])
                cols = ["truth_nt", "strict_tree", "native_tree", "latest_dst"]
            elif name == "Wind":
                prior = pd.read_csv(old / "input-grid/d1/ledger.csv").set_index("issue_utc")
                cols = ["truth_nt", "strict_nt", "filled_nt", "persistence_nt", "strong_nt"]
            else:
                prior = pd.read_csv(old / "input-grid/d3/ledger.csv")
                prior = prior[(prior.mission == name) & (prior.in_domain == 1)].set_index(
                    "issue_utc"
                )
                cols = ["truth_kms", "ar_kms", "relaxed_ar_kms"]
            require(prior.index.equals(sub.index), "Legacy calendar order")
            checks[name] = {}
            for new, ref in zip(["truth", "strict", "flex", "base", "current"], cols):
                a, b = sub[new].to_numpy(), prior[ref].to_numpy()
                require(
                    np.allclose(a, b, rtol=0, atol=1.0e-8, equal_nan=True),
                    f"Original {name} {new} changed",
                )
                checks[name][new] = float(np.nanmax(abs(a - b)))
    table(args.out / "evaluation.csv", df)
    save(
        args.out / "observations.json",
        dict(
            max_absolute_difference=checks,
            predictions=seal["predictions"],
            evaluation=digest(args.out / "evaluation.csv"),
        ),
    )
    print("Attached observations and matched all four registered leads")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=["forecast", "attach"])
    for field in ["cache", "calendar", "out"]:
        parser.add_argument("--" + field, required=True, type=Path)
    parser.add_argument("--kit", type=Path, help="Equivalent copy of the pinned core archive")
    options = parser.parse_args()
    (forecast if options.stage == "forecast" else attach)(options)
