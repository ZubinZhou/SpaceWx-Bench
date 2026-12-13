"""Freeze MAE validation decisions and check the original squared loss choices."""
from types import SimpleNamespace
import sys
import numpy as np

from analysis_files import ROOT, PLAN, arguments, data, digest, read, write, save, check, verified
sys.path.insert(0, str(ROOT/"experiments/dst-history/decision"))
from choose import BENCH, EPS, now, panel_inputs, quarterly, stamp


def inputs(a, era):
    cfg = SimpleNamespace(run=a.run, out=a.run/"decision", reference=a.expected/"dst-history",
                          recent=a.run/"calendar/dst-grid/source/omni", cache=a.cache/"decision",
                          history=a.cache/"early")
    return panel_inputs(era, cfg)


def validate(t, a, b, offset, values, cut):
    idx = np.flatnonzero((t >= cut-365*24) & (t < cut-28*24))
    check(len(idx) == 2696 and t[idx[-1]]+26 < cut-27*24, "Timing rule")
    x, z = a[idx], b[idx]
    times = t[idx]-offset
    check(times.min() >= 2 and times.max()+24 < len(values), "Label time")
    backup, y = values[times-2], values[times+24]
    check(np.isfinite([backup, y, z]).all() and not np.isinf(x).any(), "Incomplete archive")
    present = np.isfinite(x)
    out = dict(validation_n=len(idx), common_n=int(present.sum()))
    for rule, predictor, chosen in (("common", x, present),
                                    ("service", np.where(present, x, backup), np.ones(len(idx), bool))):
        t_err = np.abs(predictor[chosen] - y[chosen])
        r_err = np.abs(z[chosen] - y[chosen])
        for metric, power in (("mse", 2), ("mae", 1)):
            lt = float(np.mean(t_err**power)) if len(t_err) else None
            lr = float(np.mean(r_err**power)) if len(r_err) else None
            out[rule+"_t_"+metric] = lt
            out[rule+"_r_"+metric] = lr
            out[rule+"_"+metric] = "T" if lt is not None and lt-lr < -EPS else "R"
    return out


def select(a):
    verified(a.run)
    sealed = data(a.run/"decision/choice-seal.json")
    before = a.run/"decision/choices.csv"
    check(sealed["choices"] == digest(before), "Original choices changed")
    old = read(before)
    rows = []
    for era in BENCH:
        t, x, z, start, values = inputs(a, era)
        for year, quarter, q, end in quarterly(era):
            k = np.searchsorted(t, q)
            result = validate(t[:k], x[:k], z[:k], start, values[:q-start-27*24], q)
            # Control. Suppress everything at or after the information cut.
            vx, vz, vy = x.copy(), z.copy(), values.copy()
            vx[k:], vz[k:], vy[q-start-27*24:] = np.inf, np.inf, np.inf
            check(validate(t, vx, vz, start, vy, q) == result, "Future change affected choice")
            previous = old[len(rows)]
            meta = dict(era=era, year=year, quarter=quarter, valid_first=stamp(q-365*24),
                        valid_last=stamp(q-28*24-3), test_first=stamp(q), test_last=stamp(end-3))
            check(all(str(v) == previous[key] for key,v in meta.items()), "Clock mismatch")
            for key in ("common_n", "validation_n"):
                check(result[key] == int(previous[key]), "Changed validation support")
            for rule in ("common","service"):
                check(result[rule+"_mse"] == previous[rule], "Changed original decision")
                for name in ("t", "r"):
                    key = rule+"_"+name+"_mse"
                    original = previous[key]
                    check((not original and result[key] is None) or abs(float(original)-result[key]) < 1.e-8,
                          "Changed validation MSE")
            rows.append(dict(**meta, **result))
    check(len(old) == len(rows) == 92, "Decision count")
    write(a.out/"validation.csv", rows)
    save(a.out/"validation.json", dict(created_utc=now(), plan=PLAN, n=len(rows),
         original=digest(before), choices=digest(a.out/"validation.csv"), future_perturbations=len(rows)))
    print("92 choices frozen for each selection rule and loss. All original choices matched.")


if __name__ == "__main__":
    select(arguments(__doc__))
