"""Independent scoring, paired cluster resampling, policy selection and official exports."""

from pathlib import Path
import sys, os

for var in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[var] = "1"
import csv, json, argparse, hashlib
from collections import defaultdict
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from spacewx import load_dataset
from spacewx.core import read, write, check, sha, SCALAR, KEYS
from spacewx.development import save, PROB

SEEDS = (17, 43, 101)
HERE = Path(__file__).resolve().parent


def load(f):
    return json.loads(f.read_bytes())


def csv_rows(f):
    with f.open(encoding="utf8", newline="") as h:
        return list(csv.DictReader(h))


def roster(k):
    fixed = ["mean", "rule", "ridge"] + ([] if k in PROB else ["delta_ridge"]) + ["boost"]
    nets = ["mlp", "resnet"] + (["patch"] if k in SCALAR else [])
    return {m: ((0,) if m in fixed else SEEDS) for m in fixed + nets}


def choose(names, index, seed):
    return min(names, key=lambda n: index[n, seed]["val_loss"])


def collect(folder, s, cost, selected):
    """Validate all candidate records before making any family choice."""
    k = s.task
    p = folder / s.fold
    check(load(p / "split.json") == json.loads(json.dumps(s.audit())), "Changed split")
    ident = sha(p / "split.json")
    index = {}
    data = {}
    for model, seeds in roster(k).items():
        data[model] = []
        for seed in seeds:
            root = p / f"{model}_{seed}"
            rec = load(root / "choice.json")
            t = load(root / "timing.json")
            spec = rec.pop("validation")
            check(
                (rec["task"], rec["fold"], rec["split_id"], rec["model"], rec["seed"])
                == (k, s.fold, ident, model, seed),
                "Run identity",
            )
            order = (
                ["fixed"]
                if model in ("mean", "rule")
                else ["0.001", "0.1", "1.0"]
                if "ridge" in model
                else ["12", "36", "72"]
                if model == "boost"
                else ["2", "6", "12"]
            )
            check(
                set(order) == set(spec)
                and all(np.isfinite(list(spec.values())))
                and rec["chosen"] == min(order, key=spec.get)
                and rec["val_loss"] == min(spec.values()),
                "Validation choice",
            )
            a = np.load(root / "prediction.npy", allow_pickle=False)
            check(
                len(a) == rec["test_n"] == len(s.test) and a.ndim == 1 and np.isfinite(a).all(),
                "Coverage",
            )
            if k in PROB:
                check(((0 <= a) & (a <= 1)).all(), "Probability")
            if k == "D6":
                check((a >= 0).all(), "Flux")
            check(
                t["prediction"]
                == hashlib.sha256(np.ascontiguousarray(a, dtype="<f8").tobytes()).hexdigest(),
                "Changed forecast",
            )
            check(
                len(t["runs"]) == 5 and t["predict_s"] == np.median(t["runs"]), "Inference timings"
            )
            rec.update(
                looks=len(spec),
                candidates=json.dumps(spec, sort_keys=True),
                predict_s=t["predict_s"],
                us_per_row=t["us_per_row"],
            )
            index[model, seed] = rec
            cost.append(rec)
            data[model].append(a)
        data[model] = np.array(data[model])
    for name, rep in (("classic", (0,)), ("neural", SEEDS)):
        names = [m for m, seeds in roster(k).items() if seeds == rep]
        rows = []
        for i, seed in enumerate(rep):
            winner = choose(names, index, seed)
            rows.append(data[winner][i])
            r = index[winner, seed]
            selected.append(
                dict(
                    task=k,
                    fold=s.fold,
                    policy=name,
                    seed=seed,
                    model=winner,
                    chosen=r["chosen"],
                    val_loss=r["val_loss"],
                    looks=sum(index[m, seed]["looks"] for m in names),
                    search_s=sum(index[m, seed]["search_s"] for m in names),
                    cpu_s=sum(index[m, seed]["cpu_s"] for m in names),
                    predict_s=r["predict_s"],
                    test_n=r["test_n"],
                    state_bytes=r["state_bytes"],
                )
            )
        data[name] = np.array(rows)
    return data


def panels(k, ds, parts):
    n = sum(len(d.test) for d in parts)
    groups = defaultdict(list)
    if k in SCALAR:
        f = (
            ds.calendar
            / (
                {
                    "D1": "input-grid/d1/ledger.csv",
                    "D2": "dst-grid/inputs/grid.csv",
                    "D3": "input-grid/d3/ledger.csv",
                }[k]
            )
        )
        table = {}
        for r in csv_rows(f):
            key = (r.get("mission", ""), r["issue_utc"], r["target_utc"])
            check(key not in table, "Duplicated verification")
            table[key] = r["truth_kms" if k == "D3" else "truth_nt"]
        i = 0
        for s in parts:
            key = s.fold if k == "D3" else SCALAR[k][0]
            mission = s.fold.split("-")[2] if k == "D3" else ""
            for t, u, orbit in zip(s.test.issue, s.test.target, s.test.group, strict=True):
                y = table[mission, t, u]
                groups[key].append((i, u, orbit, y))
                i += 1
        check(i == n, "Scalar roster")
    else:
        truth = {r["target_utc"]: r for r in read(k, "verify")}
        decision = read(k, "test")
        check(len(decision) == n, "Schedule")
        for i, r in enumerate(decision):
            u = r["target_utc"]
            check(
                u == parts[0].test.target[i]
                and r.get("decision_utc", r.get("issue_utc")) == parts[0].test.issue[i],
                "Wrong keys",
            )
            for label, y in truth[u].items():
                if label == "target_utc":
                    continue
                if k == "D6":
                    panel = r["lead_h"]
                elif k == "KP":
                    panel = "/".join([r["issue_utc"][:4], "header", r["lead"], label])
                else:
                    panel = "/".join([r["period"], r["clock"], r["cycle"], label])
                groups[panel].append((i, u, "", y))
    return groups


def clusters(day, orbit, span):
    if not span:
        return np.unique(orbit, return_inverse=True)[1]
    days = day.astype("datetime64[D]")
    year = days.astype("datetime64[Y]")
    key = year.astype(int) * 400 + ((days - year.astype("datetime64[D]")).astype(int) // span)
    return np.unique(key, return_inverse=True)[1]


def aggregate(k, rows, allpred):
    ids, day, orbit, y = map(
        np.asarray, zip(*[(i, u[:10], g, float(y)) for i, u, g, y in rows if y != ""])
    )
    check(np.isfinite(y).all() and len(y) > 0 and len(set(ids)) == len(ids), "Verification")
    errors = {m: np.abs(arr[:, ids] - y) for m, arr in allpred.items()}
    metric = (
        "MAE sfu"
        if k == "D6"
        else "Brier"
        if k in PROB
        else "RMSE km/s"
        if k == "D3"
        else "RMSE nT"
    )
    seed_rows = []
    for span in [0] if k == "D3" else [28, 14, 56]:
        idx = clusters(day, orbit, span).reshape(-1)
        size = np.bincount(idx)
        n = len(size)
        # Resample intact target-time clusters. Annual strata keep calendar composition.
        strata = np.zeros(n, int)
        if span:
            strata[idx] = day.astype("datetime64[Y]").astype(int)
        rng = np.random.default_rng(20261217 + span)
        draws = np.zeros((2000, n))
        for year in np.unique(strata):
            take = np.flatnonzero(strata == year)
            draws[:, take] = rng.multinomial(
                len(take), np.full(len(take), 1 / len(take)), size=len(draws)
            )
        mass = np.ones(n) if k == "D3" else size
        denom = draws @ mass
        points = {}
        sampled = {}
        for name, err in errors.items():
            loss = err if k == "D6" else err**2
            sums = np.stack([np.bincount(idx, weights=x) for x in loss], axis=1)
            if k == "D3":
                sums /= size[:, None]
            point = sums.sum(0) / mass.sum()
            boot = (draws @ sums) / denom[:, None]
            if k in SCALAR:
                point, boot = np.sqrt(point), np.sqrt(boot)
            points[name] = point
            sampled[name] = boot.mean(1)
        for m, v in points.items():
            d = sampled[m] - sampled["classic"]
            low, high = np.quantile(d, [0.025, 0.975])
            seed_rows.append(
                dict(
                    model=m,
                    metric=metric,
                    scheduled=len(rows),
                    verified=len(ids),
                    span_days=span,
                    clusters=n,
                    loss=v.mean(),
                    seed_sd=v.std(ddof=1) if len(v) > 1 else "",
                    replicates=len(v),
                    seed_losses="|".join(f"{x:.12g}" for x in v),
                    delta=v.mean() - points["classic"][0],
                    lo=low,
                    hi=high,
                )
            )
    return seed_rows


def submit(ds, parts, models, folder):
    k = ds.task
    for method, seed, i in [("classic", 0, 0)] + [("neural", s, j) for j, s in enumerate(SEEDS)]:
        name = f"{method}_{seed}"
        out = folder / name / "predictions"
        files = defaultdict(list)
        for part, a in zip(parts, models, strict=True):
            v = a[method][i]
            if k in SCALAR:
                key = part.fold if k == "D3" else SCALAR[k][0]
                files[key].extend(
                    dict(issue_utc=t, target_utc=u, prediction=float(y))
                    for t, u, y in zip(part.test.issue, part.test.target, v, strict=True)
                )
            else:
                files[k] = [
                    dict(**{field: r[field] for field in KEYS[k]}, prediction=float(y))
                    for r, y in zip(read(k, "test"), v, strict=True)
                ]
        for task, rows in files.items():
            write(out / (task + ".csv"), rows)
        save(
            out / "seal.json",
            dict(task=k, lost=[], files={f.name: sha(f) for f in out.glob("*.csv")}),
        )


def compare(k, root, local, out):
    ds = load_dataset(k, local / k if k in SCALAR else None)
    p = root / k
    check((p / "done").read_text().strip() == "complete", "Incomplete training")
    env = load(p / "environment.json")
    check(
        env["group"] == "all" and env["cpu_threads"] == 1, "Expect all candidates, one CPU thread"
    )
    for file, h in env["code"].items():
        check(sha(HERE / file) == h, "Training code changed")
    dest = out / k
    dest.mkdir(parents=True)
    parts = list(ds.splits())
    costs = []
    choices = []
    models = [collect(p, s, costs, choices) for s in parts]
    write(dest / "cost.csv", costs)
    write(dest / "choices.csv", choices)
    submit(ds, parts, models, dest)
    pred = {m: np.concatenate([a[m] for a in models], axis=1) for m in models[0]}
    result = []
    for panel, rows in sorted(panels(k, ds, parts).items()):
        result.extend(dict(task=k, panel=panel, **row) for row in aggregate(k, rows, pred))
    write(dest / "scores.csv", result)
    print(k, len(costs), "runs", len(result), "comparisons", flush=True)


def parser():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("tasks", nargs="+", choices=["D1", "D2", "D3", "D4", "D5", "D6", "KP"])
    p.add_argument("--local", type=Path, default=Path("local"))
    p.add_argument("--run", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    return p.parse_args()


if __name__ == "__main__":
    args = parser()
    for task in args.tasks:
        compare(task, args.run, args.local, args.out)
