"""Post-hoc analysis of the decision cutoff after all reports are lost.

Same probability fallback does not imply the same binary action if each service
keeps its own cutoff. Compare a shared fallback action and thresholds estimated
only where reports were available. Do not alter the probability forecasts.
"""

import argparse
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from common import HERE, PRIMARY, load, need, np, sha, write
from compile_scores import compiled
from metrics import outcomes, panel
from pareto import audit_dom
from scan import count_by_runs, execute
from trade import setting, trade_run


def branch(bank, seal, name, rule):
    v = outcomes(panel(bank, seal[name.split("-")[0]]["validation"]))
    d = outcomes(panel(bank, name))
    q, extra, price, duration = setting(d, seal, "primary")
    if rule == "covered":
        for h in (0, 1):
            sel = (v.lead == 24 * (h + 1)) & (v.ids[:, 0] >= 0) & (v.y == 0)
            p = v.p[sel, 0, :-1]
            need(len(p) > 0, "empty validation branch")
            q[h, :-1] = np.sort(p, axis=0)[-1 - len(p) // 20]
    elif rule != "terminal":
        raise ValueError(rule)
    qs = np.repeat(q, d.t, axis=0)[:, None, :]
    missing = np.column_stack([d.ids < 0, np.ones(len(d.ids), bool)])
    d.flags = d.p > np.where(missing[:, :, None], qs[:, :, -1:], qs)
    need(np.all(d.flags[missing] == d.flags[missing][:, -1:]), "fallback actions")
    return d, (q, extra, price, duration)


def single(args, job):
    name, rule = job
    d, definition = branch(args.bank, args.frozen, name, rule)
    q, extra, price, duration = definition
    groups = trade_run(args, job, d, definition)
    out = []
    for mode in ["sum", "combined"]:
        extra = dict(extra, combined=mode == "combined")
        c = compiled(d, q, **extra)
        rows, elapsed = execute(c, d, args.pareto, args.out / "raw", name + "_" + rule + "_" + mode)
        need(int(rows[0]["lists"]) == int(count_by_runs(d.n, d.cap, d.cuts).sum()), "mask count")
        out.extend(
            dict(panel=name, rule=rule, mode=mode, **r) for r in audit_dom(rows, d, q, extra)
        )
    return (
        groups[0],
        groups[1],
        out,
        [
            dict(panel=name, rule=rule, model=m, q24=q[0, j], q48=q[1, j])
            for j, m in enumerate(d.models)
        ],
    )


def main(a):
    a.out.mkdir(parents=True, exist_ok=False)
    a.frozen = load(a.seal)
    need(a.frozen["pins"] == sha(a.bank / "pins.json"), "seal")
    outputs = [[], [], [], []]
    jobs = [(n, k) for n in PRIMARY for k in ["terminal", "covered"]]
    with ThreadPoolExecutor(a.jobs) as pool:
        for group in pool.map(lambda job: single(a, job), jobs):
            for records, table in zip(outputs, group):
                records.extend(table)
    for k, rows in zip(["trade", "models", "dominance", "thresholds"], outputs):
        write(a.out / ("branch_" + k + ".csv"), rows)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for name in ["bank", "exe", "pareto", "out"]:
        p.add_argument(name, type=Path)
    p.add_argument("--seal", type=Path, default=HERE / "results/seal.json")
    p.add_argument("--jobs", type=int, default=1)
    main(p.parse_args())
