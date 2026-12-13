"""Evaluate later-quarter MAE under the two sets of fixed validation choices."""
import numpy as np

from analysis_files import PLAN, arguments, data, digest, read, write, save, check, verified
from select_quarters import inputs, BENCH, EPS, quarterly, stamp


def interval(annual, block):
    n = len(annual)
    if n < 5:
        return None, None
    start = np.random.default_rng(314159).integers(n, size=(10000, (n+block-1)//block))
    ix = ((start[:, :, None] + np.arange(block)) % n).reshape(10000, -1)[:, :n]
    samples = annual[ix].sum(axis=1)
    return tuple(np.quantile(samples[:, 0]/samples[:, 1], [.025, .975]))


def summarize(era, frozen, metric, source):
    t, x, z, offset, index = source
    y, fallback = index[t+24-offset], index[t-2-offset]
    errors = {"T": np.abs(np.where(np.isfinite(x), x, fallback)-y), "R": np.abs(z-y)}
    check(np.isfinite(list(errors.values())).all(), "Invalid future error")
    yearly, later = [], []
    how = ("common", "service")
    dates = list(quarterly(era))
    check(len(frozen) == len(dates), "Incomplete choice set")
    for (year, quarter, q, end), r in zip(dates, frozen):
        test = (t >= q) & (t < end)
        n = int(test.sum())
        check(n == (end-q)//3 and r["test_first"] == stamp(q) and r["test_last"] == stamp(end-3),
              "Test membership")
        picks = {name: r[name+"_"+metric] for name in how}
        values = {name + "_mae": float(errors[k][test].mean()) for name,k in
                  {**picks, "fixed_t": "T", "fixed_r": "R"}.items()}
        later.append(dict(era=era, selected_by=metric, year=year, quarter=quarter, n=n, **picks, **values,
                          gap=values["service_mae"] - values["common_mae"]))
    check(sum(r["n"] for r in later) == int(np.sum(t >= dates[0][2])), "Changed period")

    def aggregate(rows):
        n = sum(r["n"] for r in rows)
        point = {k: sum(r[k]*r["n"] for r in rows)/n for k in
                 ("common_mae", "service_mae", "fixed_t_mae", "fixed_r_mae")}
        return dict(era=era, selected_by=metric, n=n, **point, gap=point["service_mae"]-point["common_mae"])

    for test_year in sorted({row["year"] for row in later}):
        yearly.append(dict(**aggregate([row for row in later if row["year"] == test_year]), year=test_year))
    items = np.array([[r["gap"]*r["n"], r["n"]] for r in yearly])
    lo, hi = interval(items, 1)
    lo2, hi2 = interval(items, 2)
    drop = items.sum(axis=0)-items
    omitted = drop[:, 0]/drop[:, 1]
    changed = [r for r in later if r["service"] != r["common"]]
    point = aggregate(later)
    summary = dict(**point, quarters=len(later), disagreements=len(changed),
                   affected=sum(r["n"] for r in changed),
                   service_wins=sum(r["gap"] < -EPS for r in changed),
                   common_wins=sum(r["gap"] > EPS for r in changed),
                   service_chooses_t=sum(r["service"] == "T" for r in later),
                   common_chooses_t=sum(r["common"] == "T" for r in later),
                   lower=lo, upper=hi, two_year_lower=lo2, two_year_upper=hi2,
                   omit_low=omitted.min(), omit_high=omitted.max())
    return summary, yearly, later


def main(args):
    verified(args.run)
    manifest = data(args.out/"validation.json")
    check(manifest["plan"] == PLAN and manifest["choices"] == digest(args.out/"validation.csv")
          and manifest["original"] == digest(args.run/"decision/choices.csv"), "Validate choices first")
    locked = read(args.out/"validation.csv")
    check(len(locked) == manifest["n"] == 92, "Wrong number of decisions")
    summary, annual, quarters = [], [], []
    for era in BENCH:
        source = inputs(args, era)
        rows = [r for r in locked if r["era"] == era]
        for metric in ("mse", "mae"):
            s, a, q = summarize(era, rows, metric, source)
            summary.append(s)
            annual.extend(a)
            quarters.extend(q)
    files = {}
    for name, table in [("quarterly", quarters), ("annual", annual), ("decision", summary)]:
        path = args.out/(name+".csv")
        write(path, table)
        files[path.name] = digest(path)
    save(args.out/"scoring.json", dict(validation=digest(args.out/"validation.json"), outputs=files))
    print("Scored all three periods using MAE after both validation rules.")


if __name__ == "__main__":
    main(arguments(__doc__))
