"""Run the public histogram example as the seventh service on all three families."""

import argparse
from pathlib import Path

from common import HERE, PRIMARY, VALID, load, need, np, save, sha, write
from compile_scores import compiled
from metrics import cutoff, outcomes, panel
from pareto import audit_dom
from report import all_services
from scan import execute, expand, select, summarize, verify
from seventh import add
from trade import setting, trade_run


def main(a):
    a.out.mkdir(parents=True, exist_ok=False)
    a.frozen = load(a.seal)
    need(a.frozen["pins"] == sha(a.bank / "pins.json"), "seal")
    results, policies, examples, prices, dom = [], {}, [], [], []
    menu = {}

    def contest(name):
        d = outcomes(add(panel(a.bank, name)))
        fam = name.split("-")[0]
        validation = name in VALID.values()
        if validation:
            q = cutoff(d)
            need(np.array_equal(q[:, :6], a.frozen[fam]["thresholds"]["5"]), "prior thresholds")
        else:
            q = np.array(policies[fam]["thresholds"])
        c = compiled(d, q)
        raw, duration = execute(c, d, a.exact, a.out / "raw", name + "-7")
        summary = summarize(raw, d, c)
        verify(d, q, summary)
        results.extend(summary)
        if validation:
            policies[fam] = dict(validation=name, choice=select(summary, 7), thresholds=q.tolist())
        models = [v for v in summary if v["score"] == "brier" and v["clock_rule"] == "strict"]
        old = min(models, key=lambda r: r["nominal"])["model"]
        menu[name] = {"nominal": []}
        examples.extend(all_services(d, [], q, "nominal"))
        winners = [
            r
            for r in raw
            if r["scope"] == "strict"
            and r["score"] == "brier"
            and int(r["wins"])
            and d.models[int(r["model"])] != old
        ]
        if winners:
            winner = min(winners, key=lambda r: (int(r["k"]), -int(r["margin"]), int(r["model"])))
            mask = expand(winner["margin_id"])
            menu[name]["switch"] = mask
            examples.extend(all_services(d, mask, q, "switch"))
        print(name, old, min([int(r["k"]) for r in winners], default=None), flush=True)
        if name in ["fixed-year25", "fixed-year26"]:
            _, extra, price, duration0 = setting(d, a.frozen, "primary")
            prices.extend(trade_run(a, (name, "seventh"), d, (q, extra, price, duration0))[0])
            extra = dict(extra, combined=True)
            c = compiled(d, q, **extra)
            rows, _ = execute(c, d, a.pareto, a.out / "raw", name + "-7-counts")
            dom.extend(dict(panel=name, rule="combined", **r) for r in audit_dom(rows, d, q, extra))

    for k in VALID.values():
        contest(k)
    save(a.out / "seventh.json", policies)
    for k in PRIMARY:
        contest(k)
    write(a.out / "seventh.csv", results)
    save(a.out / "seventh_lists.json", menu)
    write(a.out / "seventh_examples.csv", examples)
    write(a.out / "seventh_trade.csv", prices)
    write(a.out / "seventh_dominance.csv", dom)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for k in ("bank", "exact", "exe", "pareto", "out"):
        p.add_argument(k, type=Path)
    p.add_argument("--seal", type=Path, default=HERE / "results/seal.json")
    main(p.parse_args())
