"""Re-score Figure 2 from the fitted D2 workstation files. No ICME catalogue required."""

from pathlib import Path
import sys
import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "comparisons/external"))
from solar import grid, paired
from base_exp import rd, save, ci


def run():
    records = rd(Path("local/D2/dst-grid/inputs/grid.csv"))
    issues = np.array([r["issue_utc"][:13] for r in records], "datetime64[h]")
    truth = np.array([float(r["truth_nt"]) for r in records])
    xx, pp = [], []
    for year in [2023, 2024, 2025]:
        fold = np.load(f"local/D2/folds/dst-grid/{year}.npz")
        times = fold["test_time"].astype("datetime64[ns]").astype("datetime64[h]")
        np.testing.assert_array_equal(
            issues[issues.astype("datetime64[Y]").astype(str) == str(year)], times
        )
        xx.append(fold["test_x"])
        pp.append(np.load(f"results/local/D2_{year}_score.npz")["test"][:, 2:])
    x, p = np.concatenate(xx), np.concatenate(pp)
    wind = grid("test")[0]
    history = issues[:, None] - np.arange(25, 1, -1)
    use = (history[:, 0] >= wind.min()) & (history[:, -1] <= wind.max())
    native = np.isfinite(x[use]).all((1, 2))
    keep = np.isin(history[use], wind).all(1)
    assert native[keep].all()
    t, y = issues[use], truth[use]
    errors = p[use] - y[:, None]
    # Reconstruct the hourly Dst series including the trailing days in 2025.
    idx = (history - history.min()).astype(int)
    dst = np.full(idx.max() + 1, np.nan)
    dst[idx] = x[:, :, 0]
    np.testing.assert_equal(dst[idx], x[:, :, 0])
    target = (t + 24 - history.min()).astype(int)
    np.testing.assert_allclose(dst[target], y)
    strong = y <= -100
    episodes = np.zeros(len(t), bool)
    crossings = np.flatnonzero(dst <= -50)

    def gap(mask):
        r = np.sqrt((errors[mask] ** 2).mean(0))
        return r[0] - r[1]

    leave = []
    for span in np.split(crossings, np.flatnonzero(np.diff(crossings) > 24) + 1):
        inside = (target >= span[0]) & (target <= span[-1])
        if inside.any() and dst[span].min() <= -100:
            episodes |= inside
            leave.append(
                dict(
                    storm=len(leave) + 1,
                    calls=inside.sum(),
                    reduction=gap(~inside) - gap(keep & ~inside),
                )
            )
    assert len(leave) == 17 and episodes.sum() == 275
    save("omit_storm", leave)
    base = rd(HERE / "controls/selection_d2_groups.csv")
    refs = rd(HERE / "controls/selection_d2_ci.csv")
    rows = []
    for tag, select in [
        ("all", np.ones(len(y), bool)),
        ("native_complete", native),
        ("retained", keep),
        ("no_severe_bin", ~strong),
        ("no_strong_episode", ~episodes),
    ]:
        stats = dict(
            n=select.sum(),
            strong=(select & strong).sum(),
            all_gap=gap(select),
            retained_gap=gap(select & keep),
            shift=gap(select) - gap(select & keep),
        )
        (ref,) = [r for r in base if r["sample"] == tag]
        np.testing.assert_allclose(
            list(stats.values()), [float(ref[k]) for k in stats], atol=1e-8
        )
        a, b = paired(t[select], errors[select], keep[select])
        low, high = ci(a[:, 0] - a[:, 1] - b[:, 0] + b[:, 1])
        for r in refs:
            if r["scope"] == tag:
                np.testing.assert_allclose(
                    [low, high], [float(r[k]) for k in ("lo", "hi")], atol=1e-8
                )
        print(tag, stats["n"], stats["strong"], round(stats["all_gap"], 3))
        rows.append(dict(sample=tag, **stats, low=low, high=high))
    save("figure2", rows)
    # Preserve runs by rotating complete days within each year. Keep partial days fixed.
    rng = np.random.default_rng(20261219)
    sums = np.zeros((4000, 2))
    for year in np.unique(t.astype("datetime64[Y]")):
        index = t.astype("datetime64[Y]") == year
        mask = keep[index]
        n = len(mask) // 8 * 8
        rolls = np.array(
            [
                np.r_[np.roll(mask[:n], j), mask[n:]] @ (errors[index] ** 2)
                for j in range(0, n, 8)
            ]
        )
        sums += rolls[rng.integers(len(rolls), size=4000)]
    rmse = np.sqrt(sums / keep.sum())
    count = int((rmse[:, 0] - rmse[:, 1] <= gap(keep) + 1e-9).sum())
    assert count == 9
    save("day_shift", [dict(draws=4000, at_least_observed=count)])


if __name__ == "__main__":
    run()
