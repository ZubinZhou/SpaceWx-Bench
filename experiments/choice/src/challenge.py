"""Try to break the later Linear comparison. These tests followed inspection of operating.csv.

Keep the rolling fit, header validation dates and choice fixed. Audit the
same calibrated action, alternative clocks, and changed requirements.
"""

import argparse
from copy import copy
from pathlib import Path

from bounds import problem
from budgets import indices
from common import HERE, load, need, np, sha, write
from compile_scores import compiled
from dp_adapter import bounds, negative
from inputs import historical_labels, view
from metrics import alert_fields, position
from operating import services
from scan import count_by_runs
from trade import storms
from train import logistic


def issue(bank):
    d = services(bank, "rolling-later")
    t = view("rolling", "train")
    y = (historical_labels(t) >= 15).astype(float)
    for clock in ("header", "modified", "wmo"):
        v = view("rolling", "later", clock)
        a = copy(d)
        a.files, a.slots, a.ids = v.files, v.slots, v.ids
        a.n = len(a.files)
        a.length = (a.ids >= 0).sum(1)
        a.cap = a.n // 20
        a.cuts = np.r_[
            0, np.diff(np.char.rstrip(a.slots, "Z").astype("datetime64[m]").astype("int64")) != 720
        ].astype(np.int64)
        need(
            np.array_equal(v.issue, a.issue) and np.array_equal(v.target, a.target[: a.t]),
            "test grid",
        )
        a.cover = np.column_stack([v.ids >= 0, np.zeros(len(a.ids), bool)])
        a.raw = np.column_stack([np.rint(v.x[..., 1] * 3) >= 15, np.zeros(len(a.ids), bool)])
        a.linear = d.p[:, :, -1].copy()
        for l in [0, 1]:
            sl = slice(l * len(y), (l + 1) * len(y))
            s = slice(l * a.t, (l + 1) * a.t)
            tr = t.ids[sl, 0] >= 0
            keep = v.ids[s] >= 0
            pred, _ = logistic(t.x[sl, 0][tr], y[tr], v.x[s][keep])
            a.linear[s, :4][keep] = pred
        if clock == "header":
            need(
                np.array_equal(a.ids, d.ids)
                and np.allclose(a.linear, d.p[:, :, 0], rtol=0, atol=1e-12),
                "rolling fit",
            )
        yield clock, a


def test(a, q, base, rule, params, clock, frontier):
    d = copy(a)
    raw = a.raw.copy()
    linear = a.linear > np.repeat(q, a.t)[:, None]
    backup = np.zeros_like(raw) if base is None else a.p[:, :, -1] > np.repeat(base, a.t)[:, None]
    x = np.where(a.cover, linear, backup)
    y = np.where(a.cover, raw, backup)
    d.flags = np.stack([x, y, x | y], axis=2)
    d.p = d.flags.astype(float)
    del d.flags
    d.m = 3
    d.models = ["linear", "bulletin", "union"]
    threshold = np.full((2, d.m), 0.5)
    extra = dict(combined=True, **params)
    c = compiled(d, threshold, **extra)

    def fields(ids):
        pos = position(d, ids)
        return alert_fields(d, d.p[np.arange(len(pos)), pos], threshold, **extra)

    nominal = fields([])
    cuts = list(map(int, np.flatnonzero(d.cuts)))
    record = dict(
        rule=rule,
        files=d.n,
        cap=d.cap,
        lists=int(count_by_runs(d.n, d.cap, d.cuts).sum()),
        events=nominal.n,
        timely=int(nominal.hit[0, :, 0].sum()),
        direct=int(nominal.hit[0, :, 1].sum()),
        starts=int(nominal.alarms[0, 0] - nominal.alarms[0, 1]),
        hours=int(nominal.hours[0, 0] - nominal.hours[0, 1]),
    )

    def value(z, col):
        h = z.hit[0]
        return int(
            {
                "hit_diff": h[:, 0].sum() - h[:, 1].sum(),
                "start_diff": z.alarms[0, 0] - z.alarms[0, 1],
                "hour_diff": z.hours[0, 0] - z.hours[0, 1],
                "direct_only": (h[:, 1] & ~h[:, 0]).sum(),
            }[col]
        )

    configs = [
        ("miss", "hit_diff", 0, 1, -1),
        ("false", "start_diff", 0, 1, 1),
        ("hours", "hour_diff", 0, 1, 1),
        ("miss", "direct_only", 0, 2, 1),
    ]
    rows = {
        tag: dict(record, scope=tag)
        for tag in (["strict", "free", "any"] if rule == "primary" else ["strict"])
    }
    for metric, key, i, j, sign in configs:
        p = problem(d, c, metric, i, j)
        for objective, direction in [("max", 1), ("min", -1)]:
            if direction == -1 and key == "direct_only":
                continue
            target = p if sign * direction < 0 else negative(p)
            pairs = {"strict": bounds(target, [d.cap], limits=[2], cuts=cuts)[d.cap, 2]}
            if "free" in rows:
                data = bounds(target, [d.cap, d.n], limits=["free"])
                pairs.update(free=data[d.cap, "free"], any=data[d.n, "free"])
                if direction == 1 and metric in ("false", "hours"):
                    budgets = list(range(d.cap + 1))
                    limits = list(range(1, d.cap + 1))
                    grid = bounds(target, budgets, limits=limits, cuts=cuts)
                    need(
                        grid[d.cap, d.cap][0] == data[d.cap, "free"][0]
                        and grid[d.cap, 2][0] == pairs["strict"][0],
                        "run frontier",
                    )
                    for b in limits:
                        best, idx = grid[d.cap, b]
                        need(value(fields(idx), key) == -best, "run witness")
                        r = dict(
                            clock=clock,
                            metric=key,
                            runs=b,
                            cap=d.cap,
                            upper=-best,
                            index=indices(idx),
                        )
                        for label, cut in [("tie", 0), ("extra", 1)]:
                            first = next((k for k in budgets if -grid[k, b][0] >= cut), None)
                            mask0 = grid[first, b][1] if first is not None else ()
                            if first is not None:
                                need(
                                    len(mask0) == first and value(fields(mask0), key) >= cut,
                                    "run break",
                                )
                            r[label + "_k"] = first if first is not None else ""
                            r[label + "_ids"] = indices(mask0)
                        frontier.append(r)
            for scope, (best, mask) in pairs.items():
                score = -best * direction
                need(value(fields(mask), key) == score, "direct control replay")
                rows[scope][objective + "_" + key] = score
                rows[scope][objective + "_" + key + "_ids"] = indices(mask)
    for tag, r in rows.items():
        if tag != "strict":
            r["lists"] = ""
            if tag == "any":
                r["cap"] = d.n
        yield r


def main(a):
    policy = load(a.policy)
    need(
        policy["bank"] == sha(a.bank / "pins.json")
        and policy["plan"] == sha(HERE / "OPERATING.md"),
        "reference seal",
    )
    settings = policy["families"]["rolling"]
    v = services(a.bank, "rolling-year25")
    q = np.array(settings["q"])[:, 0]
    base = settings["rules"]["base"]["terminal"]

    def nudge(steps):
        values = []
        for j, h in enumerate([24, 48]):
            prob = v.p[(v.lead == h) & (v.y == 0) & v.cover[:, 0], 0, 0]
            count = settings["counts"][j]["budget"] + steps[j]
            values.append(np.sort(prob)[-1 - count])
        return np.array(values)

    need(np.array_equal(nudge([0, 0]), q), "rolling calibration")
    rows = []
    frontier = []
    for clock, d in issue(a.bank):
        jobs = [
            ("primary", q, base, {}),
            ("silent", q, None, {}),
            ("merge6", q, base, dict(join=2)),
            ("quiet24", q, base, dict(join=7)),
            ("lead24", q, base, dict(advance=24)),
            ("peak7", q, base, dict(min_peak=21)),
        ]
        jobs += [(label, q, base, dict(keep=keep)) for label, keep in storms(d).items()]
        for h in [0, 1]:
            for delta in [-1, 1]:
                change = [0, 0]
                change[h] = delta
                jobs.append((f"cap{24 * (h + 1)}_{delta:+d}", nudge(change), base, {}))
        for rule, levels, backup, params in jobs:
            rows.extend(
                dict(clock=clock, **r)
                for r in test(d, levels, backup, rule, params, clock, frontier)
            )
        print(clock, "verified", len(jobs), "comparisons")
    a.out.mkdir(parents=True)
    write(a.out / "challenge.csv", rows)
    write(a.out / "runs.csv", frontier)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("bank", type=Path)
    p.add_argument("out", type=Path)
    p.add_argument("--policy", type=Path, default=HERE / "results/operating.json")
    main(p.parse_args())
