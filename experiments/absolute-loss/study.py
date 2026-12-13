"""Compute MAE comparisons on the fixed primary and transfer rosters."""
import sys
import numpy as np

from analysis_files import ROOT, PLAN, arguments, check, data, digest, read, save, verified, write
from paired import calendar, evaluate
sys.path.insert(0, str(ROOT/"experiments/time-transfer"))
from data import PANELS, hour
from forecast import stream
from score import contrasts


def result(info, key):
    common = info["common"]
    r = info["policies"][key]
    obs = r["measured"]
    g, s = r["unrestricted"], r["restricted"] or {}
    return dict(scheduled=info["scheduled"], measured=obs["n"], issued_a=info["issued_a"],
                issued_b=info["issued_b"], common=common["n"], common_gap=common["gap"],
                service_a=obs["a"], service_b=obs["b"], gap=obs["gap"], measured_winner=obs["winner"],
                unknown_different=g["missing_rows_different"], lower=g["lower"], upper=g["upper"],
                winner=g["winner"], restricted_lower=s.get("lower"), restricted_upper=s.get("upper"),
                restricted_winner=s.get("winner"))


def primary(run):
    cal, study = run/"calendar", run/"study"
    w = cal/"input-grid/d1"
    d = cal/"dst-grid/examples"
    ridge = run/"dst-ridge/ridge.csv"
    jobs = [
        ("wind", "control", w/"filled.csv", w/"strict.csv", None, None),
        ("wind", "models", w/"strict.csv", study/"wind-field24.csv", None, ["persistence", "training-mean"])]
    for m in ("solo", "psp"):
        src = cal/"input-grid/d3"
        strict = src/(m+"-ar_kms.csv")
        jobs.extend([(m, "control", src/(m+"-relaxed_ar_kms.csv"), strict, None, None),
                     (m, "models", strict, study/(m+"-median12.csv"), None, None)])
    jobs.extend([("dst", "control", d/"native_tree.csv", d/"strict_tree.csv", ridge, None),
                 ("dst", "models", d/"strict_tree.csv", ridge, None, None),
                 ("dst", "native-models", d/"native_tree.csv", ridge, None, None)])
    support = read(study/"summary.csv")
    compared = data(study/"comparisons.json")
    out = []
    for panel, label, a, b, alt, only in jobs:
        info = calendar(cal, panel, a, b, alt, only)
        check(info["files"] == compared[panel+"_"+label]["files"], "Forecast identity")
        for rule in info["policies"]:
            x = result(info, rule)
            old = support[len(out)]
            check((panel, label, rule) == tuple(old[k] for k in ("task", "contrast", "fallback")),
                  "Primary comparison changed")
            check(all(x[k] == int(old["eligible" if k == "scheduled" else k])
                      for k in ("scheduled","measured","common","issued_a","issued_b","unknown_different")),
                  "Different primary support")
            out.append(dict(task=panel, contrast=label, fallback=rule, rmse_gap=float(old["delta"]), **x))
    check(len(support) == len(out) == 17, "Number of main comparisons")
    return out


def panel_arrays(panel, folder, cache):
    seal = data(folder/"forecast-seal.json")
    name = panel+"-issuance-local.csv"
    check(digest(folder/name) == seal["files"][name], "Changed forecast file")
    rows = read(folder/name)
    keys = read(folder/(panel+"-calendar.csv"))
    check(keys == [{k: r[k] for k in keys[0]} for r in rows], "Transfer clocks")
    series, _ = stream(cache, panel)
    ids = np.array([r["target_utc"] for r in rows])
    y = np.array([series.get(hour(k), np.nan) for k in ids])
    group = np.array([r["group"] for r in rows])
    phase = np.array([r["issue_utc"][11:13] for r in rows])
    check(len(set(ids)) == len(rows), "Repeated panel target")
    v = {name: np.array([float(r[name] or "nan") for r in rows])
         for name in ["constant","last","strict","relaxed","median","h1_relaxed","h1_strict"]}
    return y, ids, group, phase, v


def transfer(run, cache, main):
    folder = run/"transfer"
    ref = read(folder/"scores.csv")
    out = []
    for panel in PANELS:
        y, ids, group, phase, v = panel_arrays(panel, folder, cache/"transfer")
        for label, left, right in contrasts(panel):
            for h in [f"{x:02d}" for x in range(24)] + ["pooled"]:
                ix = phase == h if h != "pooled" else np.ones(len(y), bool)
                fallback = {name: v[name][ix] for name in ("constant","last")}
                info = evaluate(v[left][ix], v[right][ix], y[ix], ids[ix].tolist(),
                                None if panel == "pvo" else group[ix], fallback, (125., 1000.))
                old = ref[len(out)//2]
                check((panel,label,h) == (old["panel"], old["contrast"], old["phase"]), "Comparison order")
                for rule in fallback:
                    x = result(info, rule)
                    check(all(x[k] == int(old[k]) for k in ("scheduled","measured","common","issued_a","issued_b"))
                          and x["unknown_different"] == int(old[rule+"_unknown_different"]), "Transfer support")
                    if panel in ("solo","psp") and h == "00":
                        k = "fixed-400" if rule == "constant" else "last-then-400"
                        origin, = [r for r in main if (r["task"],r["contrast"],r["fallback"]) == (panel,label,k)]
                        for field in x:
                            if isinstance(x[field], float):
                                check(abs(origin[field]-x[field]) < 1.e-8, "Midnight value " + field)
                            else:
                                check(x[field] == origin[field], "Midnight count or order " + field)
                    out.append(dict(panel=panel, contrast=label, phase=h, fallback=rule,
                                    rmse_gap=float(old[rule+"_gap"]), **x))
    check(len(ref) == len(out)//2 == 225, "Transfer count")
    return out


def run_study(a):
    verified(a.run)
    main = primary(a.run)
    other = transfer(a.run, a.cache, main)
    write(a.out/"primary.csv", main)
    write(a.out/"transfer.csv", other)
    save(a.out/"rosters.json", dict(plan=PLAN, comparison=digest(a.run/"comparison.json"),
         primary=digest(a.out/"primary.csv"), transfer=digest(a.out/"transfer.csv")))
    print("MAE and marginal bounds for", len(main), "core rows and", len(other)//2,
          "D3 comparisons with two policies each")


if __name__ == "__main__":
    run_study(arguments(__doc__))
