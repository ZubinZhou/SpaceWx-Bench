"""Post-hoc guard checks for alarm design, initialization and roster choice."""

import argparse
from concurrent.futures import ThreadPoolExecutor
from copy import copy
from pathlib import Path

from common import HERE, PRIMARY, SEEDS, VALID, load, need, np, save, sha, write
from metrics import alert_fields, cutoff, outcomes, panel
from trade import setting, trade_run


def seed_view(d, seed):
    a = copy(d)
    a.p = d.p.copy()
    a.p[:, :, 3:5] = d.seed[:, :, :, SEEDS.index(seed)]
    return a


def tuned(d, price):
    # Minimize the nominal cost for each lead and service on the historical validation grid.
    # Prefer fewer alerts in exact ties. The additional diagnostic is outside the primary lock.
    need(d.name in VALID.values(), "validation")
    scores0 = []
    levels = np.arange(100, -1, -1) / 100
    for h in levels:
        z = alert_fields(d, d.p[:, 0], np.full((2, d.m), h))
        scores0.append(price * z.miss + z.alarms)
    return levels[np.argmin(scores0, axis=0)]


def make_frozen(bank):
    rows = {}
    for k, name in VALID.items():
        d = outcomes(panel(bank, name))
        row = {"tune" + str(price): tuned(d, price).tolist() for price in (1, 3, 10)}
        row.update({"seed" + str(seed): cutoff(seed_view(d, seed)).tolist() for seed in SEEDS})
        rows[k] = row
    return rows


def setup(args, name, rule):
    d = outcomes(panel(args.bank, name))
    family = name.split("-")[0]
    q, extra, price, duration = setting(d, args.frozen, "primary")
    if rule == "users":
        d.models = d.models[:-1]
        d.m -= 1
        d.p = d.p[:, :, :-1]
        q = q[:, :-1]
    if rule.startswith(("seed", "tune")):
        q = np.array(args.operating[family][rule])
    if rule.startswith("seed"):
        d = seed_view(d, int(rule[4:]))
    if rule.startswith("tune"):
        price = int(rule[4:])
    if rule == "two":
        d.cap = 2
    if rule == "held_threshold":
        need(name == "rolling-later", "threshold control")
        q = np.array(args.frozen["fixed"]["thresholds"]["5"])
    if rule == "fresh_threshold":
        need(name == "fixed-later", "threshold control")
        v = outcomes(panel(args.bank, "fixed-year25"))
        q = cutoff(v, refresh=True)
    return d, (q, extra, price, duration)


def control_jobs():
    for n in [*PRIMARY, "fixed-year25-wmo", "fixed-year26-wmo", "fixed-year26-held"]:
        yield n, "users"
    for n in [*PRIMARY, *VALID.values()]:
        for key in ["seed17", "seed43", "seed101", "tune1", "tune3", "tune10"]:
            yield n, key
    yield "portable-oct-duplicate", "two"
    yield "fixed-later", "fresh_threshold"
    yield "rolling-later", "held_threshold"


def run(a):
    a.out.mkdir(parents=True, exist_ok=False)
    a.frozen = load(a.seal)
    need(a.frozen["pins"] == sha(a.bank / "pins.json"), "seal")
    a.operating = make_frozen(a.bank)
    save(a.out / "controls.json", a.operating)
    outputs = [[], [], [], []]
    with ThreadPoolExecutor(a.jobs) as pool:
        for result in pool.map(lambda j: trade_run(a, j, *setup(a, *j)), control_jobs()):
            for records, table in zip(outputs, result):
                records.extend(table)
    for key, table in zip(
        ["control_trade", "control_models", "control_pairs", "control_cost"], outputs
    ):
        write(a.out / (key + ".csv"), table)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("bank", type=Path)
    p.add_argument("exe", type=Path)
    p.add_argument("out", type=Path)
    p.add_argument("--seal", type=Path, default=HERE / "results/seal.json")
    p.add_argument("--jobs", type=int, default=1)
    run(p.parse_args())
