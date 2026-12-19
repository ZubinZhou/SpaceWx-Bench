"""Fit and evaluate the three Table 4 services and the separate silent fallback."""

from pathlib import Path
from dataclasses import replace
import sys, csv, numpy as np

HERE = Path(__file__).resolve().parent
B = HERE.parent / "comparisons/code"
L = Path.cwd()
sys.path.insert(0, str(B))
import service as sv
from prepare import ridge
from base_exp import rd, ci, save as wr

t = sv.t
s = sv.get("KP")[1][0]
assert max(s.train.target) < min(s.val.issue) and max(s.val.target) < min(s.test.issue)


def prepare():
    rows = list(t.entrant.queries())
    X = np.array(
        [[r["native"], round(r["bulletin_kp"] * 3), r["lead_h"]] for r in rows]
    )
    p = []
    assert len([r["id"] for r in rows]) == 29868 and s.train.columns == (
        "native",
        "kp_thirds",
        "lead",
    )
    fitlog = []
    for name, ix in [("latest", [1, 2]), ("native", [0, 2]), ("both", [0, 1, 2])]:

        def subset(a):
            return replace(a, x=a.x[:, ix], columns=tuple(a.columns[j] for j in ix))

        train, val = subset(s.train), subset(s.val)

        def solve(alpha):
            f = ridge(train, alpha, True)
            return val.weight @ ((val.y - f(val)) ** 2), alpha, f

        loss, a, fun = min(solve(a) for a in [0.001, 0.1, 1.0])
        prev = next(r for r in rd(B.parent / "kp_fits.csv") if r["model"] == name)
        np.testing.assert_allclose(
            [loss, a], [float(prev["val"]), float(prev["alpha"])], atol=1.0e-10
        )
        fitlog.append(
            dict(name=name, alpha=a, val=loss, train=len(train.y), options=len(X))
        )
        pred = fun(replace(s.test, x=X[:, ix]))
        f = L / (name + ".csv")
        with f.open("w", newline="") as h:
            w = csv.writer(h)
            w.writerow(["id", "p"])
            w.writerows(zip([r["id"] for r in rows], pred))
        p.append(t.entrant.issue(f)[0])
    wr("r1_fits", fitlog)
    return p


def getds(pred):
    out = []
    for i, tag in enumerate(t.entrant.PANELS):
        d = t.outcomes(t.panel(t.BANK, tag))
        assert np.array_equal(d.y[: d.t], d.y[d.t :]) and np.array_equal(
            d.target[: d.t], d.target[d.t :]
        )
        assert (d.lead[: d.t] == 24).all() and (d.lead[d.t :] == 48).all()
        for model, panels in zip(["latest", "native", "both"], pred):
            r = panels[i]
            assert np.array_equal(d.ids, r.ids)
            t.append(d, model, r.p[:, :, -1])
        pp = d.p[:, :, -3:]
        assert np.allclose(pp[:, -1], d.p[:, -1, 5:6]) and np.allclose(
            pp[d.ids[:, 0] < 0, 0], pp[d.ids[:, 0] < 0, -1]
        )
        # Zero on unavailable ranks is used for the separate no-bulletin / silent policy.
        t.append(
            d,
            "silent",
            np.where(np.c_[d.ids < 0, np.ones(len(d.ids), bool)], 0.0, pp[:, :, 0]),
        )
        out.append(d)
    return out


def weights(n):
    rng = np.random.default_rng(20261219)
    idx = (rng.integers(n, size=(3000, (n + 26) // 27))[:, :, None] + np.arange(27)) % n
    return np.stack(
        [np.bincount(row, minlength=n) for row in idx.reshape(3000, -1)[:, :n]]
    )


def run():
    ds = getds(prepare())
    models = ["latest", "native", "both", "silent"]
    cuts = []
    scores = []
    compare = []
    events = []
    for rate in [5, 1, 10]:
        qall = t.joint_cut(ds[0], rate)
        q = qall[:, -4:]
        valid = ds[0]
        neg = valid.y[: valid.t] == 0
        for j, name in enumerate(models):
            used = (
                (valid.p[:, 0, -4 + j].reshape(2, valid.t)[:, neg] > q[:, j, None])
                .any(0)
                .sum()
            )
            assert used <= int(neg.sum() * rate / 100)
            cuts.append(
                dict(
                    cap=rate,
                    model=name,
                    q24=q[0, j],
                    q48=q[1, j],
                    alerts=used,
                    n=neg.sum(),
                )
            )
        for year, d in zip(["2025", "2026"], ds[1:]):
            ev = t.Events(t.Study(d, qall), 0, False)
            day, di = np.unique(d.target[: d.t].astype("U10"), return_inverse=True)
            assert np.all(np.diff(day.astype("datetime64[D]")).astype(int) == 1)
            wt = weights(len(day))
            Y = d.y[: d.t]
            tm = d.target[: d.t]
            for scenario, mask in [
                ("available", []),
                ("slot_gap", sv.gap("KP", year, d.files)),
            ]:
                rank = np.where(
                    (np.isin(d.ids, mask) | (d.ids < 0)).all(1),
                    4,
                    (~(np.isin(d.ids, mask) | (d.ids < 0))).argmax(1),
                )
                p = d.p[np.arange(len(rank)), rank, -4:]
                alert = p.reshape(2, d.t, 4) > q[:, None, :]
                assert not alert[:, :, 3].ravel()[rank == 4].any()
                hit = np.zeros((d.t, 4), int)
                for group in ev.groups:
                    i = group[0]
                    early = np.zeros(4, int)
                    for k in group:
                        for j, l in enumerate([24, 48]):
                            notice = l - 3 * (k - i)
                            if notice >= 12:
                                early = np.maximum(early, alert[j, k] * notice)
                    hit[i] = early > 0
                    if rate == 5:
                        events.append(
                            dict(
                                year=year,
                                scenario=scenario,
                                onset=tm[i],
                                bins=len(group),
                                **dict(zip(models, early)),
                            )
                        )
                false = 3 * alert.any(0) * (Y == 0)[:, None]
                loss = ((p - d.y[:, None]) ** 2).reshape(2, d.t, 4).mean(0)
                Ht = hit.sum(0)
                Ft = false.sum(0)
                br = loss.mean(0)
                test = ev.replay(tuple(mask))

                def sumday(a):
                    r = np.zeros((len(day), 4))
                    np.add.at(r, di, a)
                    return r

                z = wt @ np.column_stack([sumday(a) for a in [hit, false, loss]])
                hs = z[:, :4]
                fs = z[:, 4:8]
                bs = z[:, 8:] / (wt @ np.bincount(di))[:, None]
                for j, name in enumerate(models):
                    assert test[name]["all"] == Ht[j] and test[name]["false"] == Ft[j]
                    scores.append(
                        dict(
                            cap=rate,
                            year=year,
                            scenario=scenario,
                            model=name,
                            calls=len(rank),
                            fallback=(rank == 4).sum(),
                            backup=((rank > 0) & (rank < 4)).sum(),
                            events=len(ev.groups),
                            hits=Ht[j],
                            false=Ft[j],
                            brier=br[j],
                            utility=48 * Ht[j] - Ft[j],
                        )
                    )
                for i, j in [(0, 2), (1, 2), (3, 2), (1, 0), (3, 0)]:
                    dh = hs[:, j] - hs[:, i]
                    df = fs[:, j] - fs[:, i]
                    du = 48 * dh - df
                    db = bs[:, i] - bs[:, j]
                    h = Ht[j] - Ht[i]
                    f = Ft[j] - Ft[i]
                    row = dict(
                        cap=rate,
                        year=year,
                        scenario=scenario,
                        base=models[i],
                        compare=models[j],
                        gain=br[i] - br[j],
                        extra=h,
                        added=((hit[:, j] - hit[:, i]) > 0).sum(),
                        lost=((hit[:, j] - hit[:, i]) < 0).sum(),
                        false=f,
                        u48=48 * h - f,
                    )
                    for k, a in [
                        ("gain", db),
                        ("hits", dh),
                        ("false", df),
                        ("u48", du),
                    ]:
                        row[k + "_lo"], row[k + "_hi"] = ci(a)
                    compare.append(row)
    wr("r1_scores", scores)
    wr("r1_changes", compare)
    wr("r1_events", events)
    wr("r1_cuts", cuts)
    for row in scores:
        if row["cap"] == 5 and row["scenario"] == "available":
            print(row["year"], row["model"], row["hits"], row["false"], row["utility"])
    for table, keys in [
        ("r1_scores", ["cap", "year", "scenario", "model"]),
        ("r1_changes", ["cap", "year", "scenario", "base", "compare"]),
    ]:
        key = lambda r: tuple(r[k] for k in keys)
        data = {key(r): r for r in rd(L / "results" / (table + ".csv"))}
        ref = rd(HERE / "controls" / ("selection_" + table + ".csv"))
        for r in ref:
            a = data[key(r)]
            for k in r.keys() - set(keys):
                np.testing.assert_allclose(
                    float(a[k]), float(r[k]), atol=1.0e-9, rtol=1.0e-9
                )
        print("Verified", len(ref), table, "records")


if __name__ == "__main__":
    run()
