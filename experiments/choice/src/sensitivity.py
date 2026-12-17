"""Re-optimize leader retention and distinct warnings under alternative event definitions.

All reported controls are retrospective. Peak restriction affects which
episodes of Kp >= 5 are counted. It never changes the prediction target.
"""

import argparse
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from common import HERE, load, need, np, sha, write
from compile_scores import compiled
from controls import setup
from metrics import alert_fields, outcomes, panel, scores
from pareto import audit_dom
from scan import count_by_runs, execute, expand
from trade import setting, storms


def jobs(bank):
    for yr in ("fixed-year25", "fixed-year26"):
        for key in [
            "primary",
            "merge6",
            "quiet24",
            "peak7",
            "quiet24_peak7",
            "lead24",
            "far1",
            "far10",
            "cut05",
            "cut10",
            "cut20",
            "seed17",
            "seed43",
            "seed101",
        ]:
            yield yr, key
        for key in storms(outcomes(panel(bank, yr))):
            yield yr, key
        for suffix in ["-wmo", "-modified"]:
            yield yr + suffix, "primary"
    for panel_name in ["fixed-later", "rolling-later", "fixed-year26-held"]:
        for key in ["primary", "quiet24", "peak7"]:
            yield panel_name, key


def one(a, job):
    name, key = job
    if key.startswith("seed"):
        d, (q, extra, _, _) = setup(a, name, key)
    else:
        d = outcomes(panel(a.bank, name))
        q, extra, _, _ = setting(d, a.frozen, key)
    extra["combined"] = True
    if key.startswith("quiet24"):
        extra["join"] = 7
    if key.endswith("peak7"):
        extra["min_peak"] = 21
    c = compiled(d, q, **extra)
    raw, _ = execute(c, d, a.exe, a.out / "raw", name + "_" + key)
    need(int(raw[0]["lists"]) == int(count_by_runs(d.n, d.cap, d.cuts).sum()), "family")
    dom = audit_dom(raw, d, q, extra)
    m = int(c.base[0].argmin())
    old = d.models[m]
    winner = next(r for r in dom if r["winner"] == old)
    if not winner["old_miss_delta_id"]:
        raise ValueError("no strict win for nominal service")
    mask = expand(winner["old_miss_delta_id"])
    b, den, p = scores(d, mask, extra["keep"])
    before = alert_fields(d, d.p[:, 0], q, **extra)
    after = alert_fields(d, p, q, **extra)

    def times(items):
        return " ".join(str(d.target[g[0]]) for j, g in enumerate(before.events) if items[j])

    h0 = before.hit[0, :, m]
    h1 = after.hit[0, :, m]
    need(h0.sum() - h1.sum() == int(winner["old_miss_delta"]) and np.argmin(b) == m, "effect")
    # Independently reconstruct groups and the earliest timely hit from positive indices.
    indices = []
    for t, kp in enumerate(d.kp[: d.t]):
        if kp < 15:
            continue
        if not indices or t - indices[-1][-1] > 1 + extra["join"]:
            indices.append([])
        indices[-1].append(t)
    valid = []
    for group in indices:
        lo = group[0] - extra["join"] - 1
        hi = group[-1] + extra["join"] + 1
        if lo < 0 or hi >= d.t or max(d.kp[j] for j in group) < extra.get("min_peak", 0):
            continue
        if extra["keep"] is not None and not all(extra["keep"][lo : hi + 1]):
            continue
        valid.append(group)
    need(valid == [list(x) for x in before.events], "grouping")
    for v, h in [(p, h1), (d.p[:, 0], h0)]:
        direct = [
            any(
                v[t + d.t * l, m] > q[l, m] and 24 * (l + 1) - 3 * (t - g[0]) >= extra["advance"]
                for l in [0, 1]
                for t in g
            )
            for g in valid
        ]
        need(direct == h.tolist(), "direct detection")
    record = dict(
        panel=d.name,
        rule=key,
        previous=old,
        events=len(h0),
        nominal=int(h0.sum()),
        minimum=int(h1.sum()),
        loss=int(h0.sum() - h1.sum()),
        original_lost=times(h0 & ~h1),
        added=times(~h0 & h1),
        starts0=int(before.alarms[0, m]),
        starts1=int(after.alarms[0, m]),
        hours0=int(before.hours[0, m]),
        hours1=int(after.hours[0, m]),
        won=winner["lists"],
        fewer=winner["old_harmed"],
        more=winner["old_helped"],
        removed=len(mask),
        index=" ".join(map(str, mask)),
        score=b[m] / den,
    )
    print(d.name, key, old, int(h0.sum()), int(h1.sum()), len(h0), flush=True)
    return record, [dict(panel=d.name, rule=key, **r) for r in dom]


def main(a):
    a.out.mkdir(parents=True)
    a.frozen = load(a.seal)
    need(a.frozen["pins"] == sha(a.bank / "pins.json"), "seal")
    a.operating = load(a.controls)
    with ThreadPoolExecutor(a.jobs) as pool:
        rows, parts = zip(*pool.map(lambda j: one(a, j), jobs(a.bank)))
    write(a.out / "sensitivity.csv", rows)
    write(a.out / "sensitivity_dom.csv", sum(parts, []))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for k in ["bank", "exe", "out"]:
        p.add_argument(k, type=Path)
    p.add_argument("--seal", type=Path, default=HERE / "results/seal.json")
    p.add_argument("--controls", type=Path, default=HERE / "results/controls.json")
    p.add_argument("--jobs", type=int, default=1)
    main(p.parse_args())
