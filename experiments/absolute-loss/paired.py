"""Score two forecast submissions with MAE on a SpaceWx-Bench issue calendar."""
import argparse
from pathlib import Path
import sys

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT/"experiments/coverage-robustness"))
from evaluate import TASKS, check, digest, ledger, save, submission
from absolute_bounds import absolute_bounds, order, TOL


def weights(groups, keep):
    """Equal weight per represented group, then per included issue."""
    if not keep.any():
        return np.zeros(len(keep))
    if groups is None:
        return keep / keep.sum()
    _, ids = np.unique(groups, return_inverse=True)
    n = np.bincount(ids, weights=keep)
    return keep / (np.count_nonzero(n) * np.maximum(1, n[ids]))


def measured(a, b, y, groups):
    valid = np.isfinite(y) & np.isfinite(a) & np.isfinite(b)
    if not valid.any():
        return dict(n=0, a=None, b=None, gap=None, winner="?")
    w = weights(groups, valid)[valid]
    x, z = (float(w @ np.abs(v[valid]-y[valid])) for v in (a, b))
    return dict(n=int(valid.sum()), a=x, b=z, gap=x-z, winner=order(x-z, x-z))


def evaluate(a, b, y, ids, groups, fallbacks, limits):
    ma, mb = np.isfinite(a), np.isfinite(b)
    check(not np.isinf([a, b, y]).any(), "Invalid forecast or observation")
    common = measured(a, b, y, groups)
    weights_all = weights(groups, np.ones(y.shape, bool))
    policies = {}
    for name, values in fallbacks.items():
        check(np.isfinite(values).all() and values.shape == y.shape, "Incomplete fallback")
        u, z = np.where(ma, a, values), np.where(mb, b, values)
        observed = measured(u, z, y, groups)
        bounds = absolute_bounds(u, z, y, weights_all, ids)
        sensitivity = absolute_bounds(u, z, y, weights_all, ids, limits) if limits else None
        if sensitivity:
            check(bounds["lower"] <= sensitivity["lower"] + TOL and
                  bounds["upper"] >= sensitivity["upper"] - TOL, "Range must be nested")
        policies[name] = dict(measured=observed, unrestricted=bounds, restricted=sensitivity)
    return dict(scheduled=len(y), measured=int(np.isfinite(y).sum()),
                issued_a=int(ma.sum()), issued_b=int(mb.sum()), common=common,
                limits=limits, policies=policies)


def calendar(run, target, a_path, b_path, alternate=None, only=None):
    rows, y, fallbacks = ledger(run, target)
    if only is not None:
        fallbacks = {k: fallbacks[k] for k in only}
    if alternate:
        fallbacks["submitted"] = submission(alternate, rows, total=True)
    a, b = [submission(f, rows) for f in (a_path, b_path)]
    space = target in ("solo", "psp")
    ids = [r["target_utc"] for r in rows]
    groups = np.array([r["orbit"] for r in rows]) if space else None
    limits = (125., 1000.) if space else ((0., None) if target == "wind" else None)
    report = evaluate(a, b, y, ids, groups, fallbacks, limits)
    report.update(target=target, unit="km/s" if space else "nT", metric="MAE",
                  sign="A minus B", tolerance=TOL, joint_test=False,
                  files={k: digest(f) for k, f in zip(("a","b","alternate"),(a_path,b_path,alternate)) if f})
    return report


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for key in ("run", "a", "b", "out"):
        p.add_argument("--"+key, required=True, type=Path)
    p.add_argument("--task", required=True, choices=TASKS)
    p.add_argument("--alternate", type=Path)
    args = p.parse_args()
    result = calendar(args.run, TASKS[args.task], args.a, args.b, args.alternate)
    args.out.parent.mkdir(exist_ok=True, parents=True)
    save(args.out, result)
    print("MAE", result["target"], result["scheduled"], "issues,", result["measured"], "observed")
