"""Independent recomputation from ledgers, source checks and candidate forecasts.

Uses neither the MAE functions nor their decision scripts. For the transfer
panels, use the alternative raw observation reconstruction. For Dst, read
fixed-width values and slice validation/test membership by UTC datetimes.
"""
from datetime import datetime, timedelta
import sys
import math
import numpy as np

from analysis_files import ROOT, PLAN, arguments, check, data, digest, read, save, verified

sys.path.insert(0, str(ROOT/"experiments/time-transfer"))
from check_inputs import rebuild
sys.path.insert(0, str(ROOT/"experiments/dst-history/decision"))
from verify import read_omni, clock
from test_bounds import run as test_bounds


EPS = 1.e-9
names = ("solo", "psp", "solo_later", "pvo")


class Checks:
    def __init__(self):
        self.fields = 0
        self.largest = 0.

    def compare(self, row, **items):
        for k, expected in items.items():
            got = row[k]
            if isinstance(expected, (float, np.floating)):
                diff = abs(float(got) - expected)
                self.largest = max(self.largest, float(diff))
                check(diff < 1.e-8, f"Different {k}: {got} vs {expected}")
            else:
                check(got == ("" if expected is None else str(expected)), "Difference in " + k)
            self.fields += 1


def values(rows, field):
    return np.array([float(r[field]) if r[field] else np.nan for r in rows])


def predict(file, rows):
    points = read(file)
    pred = {(r["issue_utc"], r["target_utc"]):float(r["prediction"]) for r in points}
    forecast = np.array([pred.get((r["issue_utc"],r["target_utc"]), np.nan) for r in rows])
    check(len(points) == len(pred) == int(np.isfinite(forecast).sum()), "Prediction keys")
    return forecast


def winner(lo, hi):
    return "A" if hi < -EPS else ("B" if lo > EPS else "?")


def paired(stat, row, groups, y, x, z, backup, limits):
    check(np.isfinite(backup).all(), "Invalid backup")
    seen, left, right = np.isfinite(y), np.isfinite(x), np.isfinite(z)
    both = seen & left & right
    a, b = np.where(left, x, backup), np.where(right, z, backup)

    def average(v, subset):
        means = []
        for k in np.unique(groups[subset]):
            ix = subset & (groups == k)
            means.append(float(v[ix].mean()))
        return math.fsum(means)/len(means) if means else None

    # In these single-lead comparisons each verification appears exactly once.
    all_rows = np.ones(len(y), bool)
    err_a, err_b = np.abs(a-y), np.abs(b-y)
    da = average(err_a, seen)
    db = average(err_b, seen)
    direct = average(err_a-err_b, both)
    center = average(np.where(seen, err_a-err_b, 0.), all_rows)
    radius = average(np.where(seen, 0., np.abs(a-b)), all_rows)
    lo, hi = center-radius, center+radius
    stat.compare(row, scheduled=len(y), measured=int(seen.sum()), common=int(both.sum()),
                 issued_a=int(left.sum()), issued_b=int(right.sum()), common_gap=direct,
                 gap=da-db, service_a=da, service_b=db, measured_winner=winner(da-db, da-db),
                 lower=lo, upper=hi, winner=winner(lo,hi),
                 unknown_different=int((~seen & (a != b)).sum()))
    if limits:
        # Monotonicity of each single-pair gap makes the two interval edges sufficient.
        left, right = limits
        right = right if right is not None else max(0., float(a.max()), float(b.max()))+1.
        low = np.abs(a-left)-np.abs(b-left)
        high = np.abs(a-right)-np.abs(b-right)
        small, big = (average(np.where(seen, err_a-err_b, f(low, high)), all_rows)
                      for f in (np.minimum, np.maximum))
        stat.compare(row, restricted_lower=small, restricted_upper=big, restricted_winner=winner(small,big))
    else:
        stat.compare(row, restricted_lower=None, restricted_upper=None, restricted_winner=None)


def model_checks(a, stat):
    core = read(a.out/"primary.csv")
    more = read(a.out/"transfer.csv")
    check(len(core) == 17 and len(more) == 450, "Missing comparisons")
    original = read(a.run/"study/summary.csv")
    for r,s in zip(core, original):
        stat.compare(r, task=s["task"], contrast=s["contrast"], fallback=s["fallback"], rmse_gap=float(s["delta"]))
    base = a.run/"calendar"
    rows = read(base/"input-grid/d1/ledger.csv")
    cols = {k:values(rows,k+"_nt") for k in ("mean","strong","persistence","strict","filled","truth")}
    pred = predict(a.run/"study/wind-field24.csv", rows)
    wind_pairs = {"control": (cols["filled"],cols["strict"]), "models":(cols["strict"],pred)}
    for r in core:
        if r["task"] == "wind":
            field = {"field-ridge":"strong","persistence":"persistence","training-mean":"mean"}[r["fallback"]]
            paired(stat, r, np.zeros(len(rows)), cols["truth"], *wind_pairs[r["contrast"]], cols[field], (0.,None))

    rows = read(base/"dst-grid/inputs/grid.csv")
    src = base/"dst-grid/examples"
    t = predict(src/"strict_tree.csv", rows)
    native = predict(src/"native_tree.csv", rows)
    ridge = predict(a.run/"dst-ridge/ridge.csv", rows)
    index = {"control":(native,t),"models":(t,ridge),"native-models":(native,ridge)}
    for r in core:
        if r["task"] == "dst":
            back = ridge if r["fallback"] == "submitted" else values(rows,"latest_dst")
            paired(stat, r, np.zeros(len(rows)), values(rows,"truth_nt"), *index[r["contrast"]], back, None)

    original = {(r["panel"],r["contrast"],r["phase"]):r for r in read(a.run/"transfer/scores.csv")}
    seen = set()
    for panel in names:
        rows, y, _ = rebuild(a.cache/"transfer", a.run/"transfer", panel)
        check(len({r["target_utc"] for r in rows}) == len(rows), "Repeated physical target")
        g = np.zeros(len(y)) if panel == "pvo" else np.array([r["group"] for r in rows])
        h = np.array([r["issue_utc"][11:13] for r in rows])
        v = {k: values(rows,k) for k in ("strict","relaxed","median","h1_relaxed","h1_strict","last","constant")}
        keys = {"control":("relaxed","strict"), "models":("strict","median"), "h1":("h1_relaxed","h1_strict")}
        todo = [(r, r["phase"], r["fallback"]) for r in more if r["panel"] == panel]
        todo.extend((r,"00","constant" if r["fallback"] == "fixed-400" else "last")
                    for r in core if r["task"] == panel)
        for r, phase, rule in todo:
            if "panel" in r:
                key = panel,r["contrast"],phase
                check((*key, rule) not in seen and rule in ("constant","last"), "Duplicate comparison")
                seen.add((*key, rule))
                stat.compare(r, rmse_gap=float(original[key][rule+"_gap"]))
            ix = h == phase if phase != "pooled" else np.ones(len(h),bool)
            left, right = keys[r["contrast"]]
            paired(stat,r,g[ix],y[ix],v[left][ix],v[right][ix],v[rule][ix],(125.,1000.))
    check(len(seen) == 450, "Transfer rows")


def dt(x):
    return datetime.strptime(x, "%Y-%m-%dT%H:%M:%SZ")


def date(x):
    return x.strftime("%Y-%m-%dT%H:%M:%SZ")


def uncertainty(years, block):
    n = len(years)
    if n < 5:
        return None, None
    rng = np.random.default_rng(314159)
    starts = rng.integers(0, n, size=(10000, math.ceil(n/block)))
    counts = np.zeros((10000,n), int)
    for offset in range(n):
        col = (starts[:,offset//block] + offset%block) % n
        counts[np.arange(len(col)), col] += 1
    check((counts.sum(1) == n).all(), "Bootstrap dimension")
    index = counts @ np.array(years, float)
    gaps = index[:,0]/index[:,2] - index[:,1]/index[:,2]
    return tuple(np.percentile(gaps,[2.5, 97.5]))


def decision_checks(a, stat):
    sources = {"early":a.cache/"decision", "historical":a.cache/"early",
               "recent":a.run/"calendar/dst-grid/source/omni"}
    first = {"early":1976, "historical":1998, "recent":2024}
    last = {"early":1984, "historical":2009, "recent":2025}
    original = read(a.run/"decision/choices.csv")
    validation = read(a.out/"validation.csv")
    scored = read(a.out/"quarterly.csv")
    yearly = read(a.out/"annual.csv")
    summary = read(a.out/"decision.csv")
    check(list(map(len,[original,validation,scored,yearly,summary])) == [92,92,184,46,6], "Decision coverage")
    for era in sources:
        origin, measurements = read_omni(era, sources[era])
        folder = a.run/"decision" if era == "early" else a.expected/"dst-history"
        issued = read(folder/(era+"-models.csv"))
        t = [dt(r["issue_utc"]) for r in issued]
        keys = {day:i for i,day in enumerate(t)}
        check(len(keys) == len(t) and all(x == t[0]+timedelta(hours=3*i) for i,x in enumerate(t)),
              "Issue clock")
        target = np.array([clock(dt(r["target_utc"]))-origin for r in issued])
        check(np.array_equal(target, np.array([clock(x)+24-origin for x in t])), "Label clock")
        y, fb = measurements[target,0], measurements[target-26,0]
        x, z = values(issued, "strict"), values(issued, "ridge")
        ok = np.isfinite(x)
        stats = {}
        chosen = {}
        for i,r in enumerate(validation):
            if r["era"] != era:
                continue
            yr, q = int(r["year"]),int(r["quarter"])
            start = datetime(yr, (q-1)*3+1, 1)
            stop = datetime(yr+int(q == 4), 3*q%12+1, 1)
            stop = min(stop, datetime(last[era],12,31))
            before = start-timedelta(days=365)
            past = start-timedelta(days=28)
            valid = np.arange(keys[before],keys[past])
            shared = valid[ok[valid]]
            check(len(valid)==2696 and t[valid[-1]]+timedelta(hours=26) < start-timedelta(days=27),
                  "Validation years")
            check((yr,q) not in chosen, "Duplicate quarter")
            stat.compare(r, year=yr, quarter=q, common_n=len(shared), validation_n=len(valid),
                         valid_first=date(before), valid_last=date(t[valid[-1]]),
                         test_first=date(start), test_last=date(stop-timedelta(hours=3)))
            selection = {}
            for name, idx in (("common", shared), ("service", valid)):
                for metric, power in (("mse",2), ("mae",1)):
                    # Scalar aggregation uses only admissible validation indices.
                    total = math.fsum(abs((x[j] if ok[j] else fb[j])-y[j])**power for j in idx)
                    baseline = math.fsum(abs(z[j]-y[j])**power for j in idx)
                    choose = "T" if len(idx) and total < baseline - EPS*len(idx) else "R"
                    selection[name+"_"+metric] = choose
                    stat.compare(r, **{name+"_t_"+metric:total/len(idx) if len(idx) else None,
                                       name+"_r_"+metric:baseline/len(idx) if len(idx) else None,
                                       name+"_"+metric:choose})
                    if metric == "mse":
                        stat.compare(original[i], era=era, year=yr, quarter=q, **{name:choose})
            chosen[yr,q] = selection
            stats[yr,q] = slice(keys[start],keys.get(stop,len(t)))
        years = list(range(first[era], last[era]+1))
        check(set(chosen) == {(yr,q) for yr in years for q in range(1,5)}, "Quarter set")
        loss = {"T": np.abs(np.where(ok,x,fb)-y), "R":np.abs(z-y)}
        check(np.isfinite(list(loss.values())).all(), "Missing evaluation data")
        for metric in ("mse","mae"):
            def matching(rows):
                return [r for r in rows if r["era"] == era and r["selected_by"] == metric]
            history = matching(scored)
            decisions = []
            common, service = [], []
            for key in sorted(chosen):
                yr,q = key
                c, s = (chosen[key][name+"_"+metric] for name in ("common","service"))
                sub = stats[key]
                ca, sa = loss[c][sub], loss[s][sub]
                gap = float((sa-ca).mean())
                stat.compare(history[len(decisions)],year=yr,quarter=q,common=c,service=s,
                             common_mae=float(ca.mean()),service_mae=float(sa.mean()),
                             fixed_t_mae=float(loss["T"][sub].mean()),fixed_r_mae=float(loss["R"][sub].mean()),
                             n=len(sa),gap=gap)
                decisions.append((c,s,gap,len(sa)))
                common.extend(ca)
                service.extend(sa)

            def levels(c,s,t,r):
                return dict(common_mae=float(c.mean()),service_mae=float(s.mean()),
                            fixed_t_mae=float(t.mean()),fixed_r_mae=float(r.mean()),
                            n=len(c),gap=float((s-c).mean()))

            ca, sa = np.array(common), np.array(service)
            test = np.array([v.year for v in t if v.year >= first[era]])
            tt, rr = loss["T"][-len(test):], loss["R"][-len(test):]
            check(len(test) == len(sa) == len(ca), "Incomplete issue coverage")
            blocks, delete = [], []
            for j, yr in enumerate(years):
                keep = test == yr
                stat.compare(matching(yearly)[j],year=yr,**levels(ca[keep],sa[keep],tt[keep],rr[keep]))
                blocks.append((sa[keep].sum(),ca[keep].sum(),keep.sum()))
                delete.append(float((sa-ca)[~keep].mean()))
            low,high = uncertainty(blocks,1)
            l2,u2 = uncertainty(blocks,2)
            row, = matching(summary)
            stat.compare(row, **levels(ca,sa,tt,rr), lower=low, upper=high,
                         two_year_lower=l2, two_year_upper=u2, omit_low=min(delete), omit_high=max(delete),
                         disagreements=sum(c!=s for c,s,_,_ in decisions),
                         affected=sum(n for c,s,_,n in decisions if c!=s),
                         service_wins=sum(v < -EPS for _,_,v,_ in decisions),
                         common_wins=sum(v > EPS for _,_,v,_ in decisions),
                         quarters=len(chosen), service_chooses_t=sum(s == "T" for _,s,_,_ in decisions),
                         common_chooses_t=sum(c == "T" for c,_,_,_ in decisions))


def main(a):
    verified(a.run)
    s = Checks()
    core = data(a.out/"rosters.json")
    check(core["comparison"] == digest(a.run/"comparison.json") and core["plan"] == PLAN,
          "Roster source changed")
    check(all(digest(a.out/(k+".csv")) == core[k] for k in ("primary","transfer")), "Roster table drift")
    prior = data(a.out/"validation.json")
    score = data(a.out/"scoring.json")
    check(prior["choices"] == digest(a.out/"validation.csv") and prior["plan"] == PLAN
          and prior["original"] == digest(a.run/"decision/choices.csv")
          and prior["future_perturbations"] == 92 and score["validation"] == digest(a.out/"validation.json"),
          "Decision provenance")
    for k,v in score["outputs"].items():
        check(digest(a.out/k) == v, "Changed file " + k)
    model_checks(a, s)
    decision_checks(a, s)
    receipt = dict(status="passed", plan=PLAN, primary=17, transfer=225, decisions=92,
                   cases=test_bounds(), fields=s.fields, max_difference=s.largest,
                   files={k.name:digest(k) for k in sorted(a.out.glob("*.csv"))})
    check(len(receipt["files"]) == 6, "Expected six result files")
    save(a.out/"checks.json", receipt)
    print("Passed", s.fields, "field checks. Largest discrepancy", s.largest)


if __name__ == "__main__":
    main(arguments(__doc__))
