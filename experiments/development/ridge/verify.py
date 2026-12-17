"""Fit the two entries and replay the post hoc seven- and eight-service audits."""

import argparse
import gzip
import sys
import time
from pathlib import Path
from types import SimpleNamespace
from concurrent.futures import ThreadPoolExecutor

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parents[1] / "choice/src"))
from common import HERE, load, write, read, sha, need, np
from entrant import prepare, issue, BANK
from metrics import panel, cutoff, outcomes, runs
from scan import execute, expand, summarize, verify, select
from compile_scores import compiled
from pareto import audit_dom
from replay import table
from reproduce import compile_code
from seventh import add
from submit import create

PINS = {
    "ridge": "276eedcb804ee31415c56c5f1c9253c43a817527cc26e4b1bc374985a548cbbd",
    "logit": "dc855fe33b7f89ccaff52e73af43a01b75e43a4db2e91114cd0049a46107808f",
}


def rebuild(out):
    data = out / "data"
    prepare(SimpleNamespace(out=data))
    start = time.perf_counter()
    create(data, out / "new")
    print("Fit both and write entries in", round(time.perf_counter() - start, 3), "s")
    for model, expected in PINS.items():
        path = out / (model + ".csv")
        with path.open("xb") as f:
            f.write(
                gzip.decompress((ROOT / "inputs" / (model + ".csv.gz")).read_bytes())
            )
        need(sha(path) == expected, "entry digest")
        orig, refit = read(path), read(out / "new" / path.name)
        need([r["id"] for r in orig] == [r["id"] for r in refit], "query IDs")
        err = max(abs(float(x["p"]) - float(y["p"])) for x, y in zip(orig, refit))
        need(err < 1e-11, "training check")
        print(model, "max probability difference", err, flush=True)


def run(a, tag):
    model = "logit" if tag == "both" else tag
    panels, digest = issue(a.out / (model + ".csv"))
    need(digest == PINS[model], "frozen entry")
    front = []
    decisions = []
    summaries = []
    examples = []
    bounds = []
    seal = load(HERE / "results/seal.json")
    masks = load(HERE / "results/lists.json")
    need(sha(BANK / "pins.json") == seal["pins"], "bank")
    for ix, d in enumerate(panels):
        d.models[-1] = model
        if tag == "both":
            h = add(panel(BANK, d.name))
            d.p = np.concatenate((d.p, h.p[:, :, -1:]), 2)
            d.m += 1
            d.models.append("frequency")
        outcomes(d)
        if ix == 0:
            q = cutoff(d)
            need(
                np.array_equal(q[:, :6], seal["fixed"]["thresholds"]["5"]), "thresholds"
            )
        c = compiled(d, q)
        key = tag + "_" + d.name
        raw, _ = execute(c, d, a.exact, a.out / "raw", key)
        full = summarize(raw, d, c)
        verify(d, q, full)
        if ix == 0:
            policies = select(full, d.m)
            for j, name in enumerate(d.models):
                decisions.append(
                    dict(
                        roster=tag,
                        model=name,
                        q24=q[0, j],
                        q48=q[1, j],
                        **{k: policies[k] for k in ("nominal", "regret", "worst")},
                    )
                )
        subset = [
            r for r in full if r["clock_rule"] == "strict" and r["score"] == "brier"
        ]
        front.extend(dict(test=tag, **r) for r in subset)
        old = min(subset, key=lambda r: r["nominal"])["model"]
        winners = [
            r
            for r in raw
            if r["scope"] == "strict"
            and r["score"] == "brier"
            and int(r["wins"])
            and d.models[int(r["model"])] != old
        ]
        ex = {"nominal": []}
        if winners:
            first = min(
                winners, key=lambda r: (int(r["k"]), -int(r["margin"]), int(r["model"]))
            )
            ex["switch"] = expand(first["margin_id"])
        if ix:
            ex["pair"] = masks[d.name]["pair"]
            ec = compiled(d, q, combined=True)
            rows, _ = execute(ec, d, a.pareto, a.out / "raw", key + "_counts")
            records = audit_dom(rows, d, q, dict(combined=True))
            bounds.extend(dict(test=tag, panel=d.name, **r) for r in records)
            for f in subset:
                count = next(
                    (int(r["lists"]) for r in records if r["winner"] == f["model"]), 0
                )
                need(count == f["wins"] and not f["tied"], "independent winner count")
            z = next(r for r in records if r["winner"] == old)
            ex["unchanged"] = expand(z["old_miss_delta_id"])
        cases = {}
        for kind, mask in ex.items():
            tab, _ = table(d, q, mask)
            need(runs(d, set(mask)) <= 2 and len(mask) <= d.cap, "case limits")
            cases[kind] = {r["model"]: r for r in tab}
            for r in tab:
                examples.append(
                    dict(
                        test=tag,
                        panel=d.name,
                        case=kind,
                        lost=len(mask),
                        index=" ".join(map(str, mask)),
                        **r,
                    )
                )
        order = lambda k: sorted(d.models, key=lambda j: cases[k][j]["brier_rank"])
        leader = order("nominal")[0]
        choice = policies["nominal"]
        s = dict(
            test=tag,
            panel=d.name,
            choice=choice,
            leader=leader,
            nominal=cases["nominal"][leader]["brier_x1000"],
            attainable="|".join(r["model"] for r in subset if r["wins"]),
            first_change=len(ex.get("switch", [])),
            switch=order("switch")[0] if "switch" in ex else "",
            events=cases["nominal"][leader]["events"],
            timely=cases["nominal"][leader]["either"],
            minimum="",
            fewer_lists="",
            pair_order_same="",
            pair_before="",
            pair_after="",
        )
        if ix:
            low = cases["unchanged"][leader]
            need(
                low["brier_rank"] == 1
                and s["timely"] - low["either"] == int(z["old_miss_delta"]),
                "minimum",
            )
            s.update(
                minimum=low["either"],
                fewer_lists=z["old_harmed"],
                pair_order_same=int(order("pair") == order("nominal")),
                pair_before=cases["nominal"][choice]["either"],
                pair_after=cases["pair"][choice]["either"],
            )
        summaries.append(s)
        print(
            key,
            s["choice"],
            s["leader"],
            s["first_change"],
            s["timely"],
            s["minimum"],
            flush=True,
        )
    return summaries, decisions, front, examples, bounds


def main(a):
    start = time.perf_counter()
    a.out.mkdir(exist_ok=False, parents=True)
    rebuild(a.out)
    if a.fit_only:
        return
    (a.out / "bin").mkdir()
    gen = compile_code(a.out / "bin", a.cxx)
    a.exact = next(gen)
    next(gen)
    a.pareto = next(gen)
    with ThreadPoolExecutor(a.jobs) as pool:
        allresults = list(pool.map(lambda k: run(a, k), ["ridge", "logit", "both"]))
    for name, groups in zip(
        ["summary", "selection", "front", "replay", "warnings"], zip(*allresults)
    ):
        file = a.out / (name + ".csv")
        write(file, (r for subset in groups for r in subset))
        ref = ROOT / "results" / file.name
        if ref.exists():
            need(sha(file) == sha(ref), "reference " + name)
        print(name, sha(file))
    print("Elapsed", round(time.perf_counter() - start, 2), "s")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--jobs", type=int, choices=[1, 2, 3], default=1)
    p.add_argument("--cxx")
    p.add_argument("--fit-only", action="store_true")
    main(p.parse_args())
