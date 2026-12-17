"""Post-hoc decision tradeoffs. Reoptimize both objectives after every change of definition."""

import argparse
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from common import HERE, load, need, np, sha, write
from compile_scores import compiled
from metrics import alert_fields, outcomes, panel, position, runs, scores
from scan import count_by_runs, execute, expand

TOL = (0, 0.01, 0.10, 0.25, 0.50)
RULES = [
    "primary",
    "miss1",
    "miss10",
    "days",
    "far1",
    "far10",
    "cut05",
    "cut10",
    "cut20",
    "lead24",
    "merge6",
    "combined",
]
MAIN = ["fixed-year25", "fixed-year26", "rolling-later"]


def storms(d):
    # Same Kp >= 7, within 72 h, +/-48 h rule as the earlier model-pair study.
    p = np.flatnonzero(d.kp[: d.t] >= 21)
    if not len(p):
        return {}
    result = {}
    for g in np.split(p, np.flatnonzero(np.diff(p) > 24) + 1):
        a, b = int(g[0]), int(g[-1])
        t = np.arange(d.t)
        result["drop_" + d.target[a][:13].replace("T", "_")] = np.tile(
            (t < a - 16) | (t > b + 16), 2
        )
    return result


def setting(d, seal, mode):
    v = seal[d.name.split("-")[0]]["thresholds"]
    q = np.array(v[mode[3:] if mode.startswith("far") else "5"])
    if mode.startswith("cut"):
        q = np.full_like(q, int(mode[3:]) / 100)
    keep = storms(d)[mode] if mode.startswith("drop_") else None
    extra = dict(
        advance=24 if mode == "lead24" else 12,
        join=2 if mode == "merge6" else 0,
        combined=mode == "combined",
        keep=keep,
    )
    price = {"miss1": 1, "miss10": 10, "days": 24}.get(mode, 3)
    return q, extra, price, mode == "days"


def cost_compile(d, q, extra, price, duration):
    c = compiled(d, q, **extra)

    # Reuse the two objective transport format with the entire second score in field 2.
    def transform(v):
        w = v.copy()
        w[..., 2, :] = price * v[..., 1, :] + v[..., 3 if duration else 2, :]
        w[..., 1, :] = w[..., 3, :] = 0
        return w

    c.base = transform(c.base)
    c.inc = transform(c.inc)
    return c


def direct(d, mask, q, extra, price, duration):
    b, den, v = scores(d, mask, extra["keep"])
    z = alert_fields(d, v, q, **extra, index=position(d, mask))
    a = (price * z.miss + (z.hours // 3 if duration else z.alarms)).sum(0)
    return b, a, z, den


def audit(d, raw, c, setting):
    cache = {}

    def check_one(r, side):
        code = r[side + "_id"]
        if code not in cache:
            mask = expand(code)
            need(runs(d, set(mask)) <= 2 and len(mask) <= d.cap, "witness budget")
            b, a, z, den = direct(d, mask, *setting)
            cache[code] = b, a
        b, a = cache[code]
        j = int(r["id"])
        mode = r["metric"]
        if mode == "joint":
            v = a[b <= min(b) + int(round(c.den * TOL[j]))].min() - a.min()
        elif mode == "reverse":
            v = b[a == a.min()].min() - b.min()
        elif mode == "pair":
            v = b[j % 10] - b[j // 10]
        else:
            v = {"brier": b - b.min(), "alert": a - a.min(), "cost": a}[mode][j]
        need(int(r[side]) == v, "direct trade verification " + str(r))

    for r in raw:
        for side in ("min", "max"):
            if r[side + "_id"]:
                check_one(r, side)
    return len(cache)


def trade_run(args, job, d=None, setting0=None):
    name, rule = job
    if d is None:
        d = outcomes(panel(args.bank, name))
    if setting0 is None:
        setting0 = setting(d, args.frozen, rule)
    q, extra, price, duration = setting0
    c = cost_compile(d, *setting0)
    tag = name + "_" + rule
    raw, sec = execute(c, d, args.exe, args.out / "raw", tag)
    ncheck = audit(d, raw, c, setting0)
    total = int(raw[-1]["zero"])
    need(total == int(count_by_runs(d.n, d.cap, d.cuts).sum()), "count")
    b, a, z, den = direct(d, [], *setting0)
    need(den == c.den and np.array_equal(a, c.base[2]) and np.array_equal(b, c.base[0]), "nominal")

    def line(k, i):
        return next(r for r in raw if r["metric"] == k and int(r["id"]) == i)

    def best(x):
        return "|".join(d.models[i] for i in np.flatnonzero(x == min(x)))

    base = dict(
        panel=name,
        rule=rule,
        rows=int(extra["keep"].sum() if extra["keep"] is not None else len(d.ids)),
        events=z.n,
        lists=total,
        p_first=best(b),
        a_first=best(a),
    )
    joint = []
    portfolio = []
    pair = []
    for j, tol in enumerate(TOL):
        r = line("joint", j)
        x = line("reverse", 0)
        bg = min(b[a == min(a)]) - min(b)
        joint.append(
            dict(
                **base,
                delta=tol,
                agreement_count=int(r["zero"]),
                nominal_excess=int(min(a[b <= min(b) + round(den * tol)]) - min(a)),
                min_excess=r["min"],
                max_excess=r["max"],
                best_id=r["min_id"],
                worst_id=r["max_id"],
                nominal_brier_penalty=bg / den,
                min_brier_penalty=int(x["min"]) / den,
                max_brier_penalty=int(x["max"]) / den,
                p_low_id=x["min_id"],
                p_high_id=x["max_id"],
            )
        )
    for j, m in enumerate(d.models):
        u, v, w = (line(s, j) for s in ["brier", "alert", "cost"])
        pair_can = True
        for k, other in enumerate(d.models):
            if j == k:
                continue
            r = line("pair", 10 * j + k)
            pair_can &= int(r["max"]) > 0
            if rule == "primary" or rule.startswith(("drop_", "seed", "users")):
                pair.append(
                    dict(
                        panel=name,
                        rule=rule,
                        model=m,
                        other=other,
                        margin=int(r["max"]) / den,
                        witness=r["max_id"],
                    )
                )
        portfolio.append(
            dict(
                **base,
                model=m,
                nominal_brier=b[j] / den,
                brier_best_lists=u["zero"],
                brier_regret=int(u["max"]) / den,
                regret_id=u["max_id"],
                can_beat_each=int(pair_can),
                hits=int(z.hit[:, :, j].sum()),
                any_hits=int(z.hit[:, :, j].any(axis=0).sum()),
                false=int(z.alarms[:, j].sum()),
                hours=int(z.hours[:, j].sum()),
                cost=int(a[j]),
                min_cost=w["min"],
                max_cost=w["max"],
                max_cost_id=w["max_id"],
                cost_best_lists=v["zero"],
                cost_regret=v["max"],
                cost_regret_id=v["max_id"],
            )
        )
    info = dict(panel=name, rule=rule, checked=ncheck, seconds=round(sec, 5))
    print(
        name,
        rule,
        "min-max",
        joint[0]["min_excess"],
        joint[0]["max_excess"],
        "n",
        joint[0]["agreement_count"],
        flush=True,
    )
    return joint, portfolio, pair, [info]


def jobs(bank):
    for k in load(bank / "pins.json"):
        name = k[:-4]
        if name.startswith("legacy"):
            continue
        yield name, "primary"
        if name in MAIN + ["fixed-later", "portable-later", "portable-oct"]:
            for mode in RULES[1:]:
                yield name, mode
        if name in MAIN:
            d = outcomes(panel(bank, name))
            for label in storms(d):
                yield name, label


def main(args):
    args.out.mkdir(parents=True, exist_ok=False)
    args.frozen = load(args.seal)
    need(args.frozen["pins"] == sha(args.bank / "pins.json"), "seal")
    tables = [[], [], [], []]
    tasks = list(jobs(args.bank))
    with ThreadPoolExecutor(args.jobs) as pool:
        for result in pool.map(lambda job: trade_run(args, job), tasks):
            for a, b in zip(tables, result):
                a.extend(b)
    for k, v in zip(["trade", "objectives", "pairwise", "trade_cost"], tables):
        write(args.out / (k + ".csv"), v)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("bank", type=Path)
    p.add_argument("exe", type=Path)
    p.add_argument("out", type=Path)
    p.add_argument("--seal", type=Path, default=HERE / "results/seal.json")
    p.add_argument("--jobs", type=int, default=1)
    main(p.parse_args())
