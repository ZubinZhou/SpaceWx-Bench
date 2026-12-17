"""Create an offline Kp explorer for five rosters. Python 3.11 and NumPy."""

import argparse
import json
import sys
import gzip
from tempfile import TemporaryDirectory
from pathlib import Path

HOME = Path(__file__).resolve().parent
STUDY = HOME.parents[1] / "experiments/choice"
sys.path.insert(0, str(STUDY / "src"))
RIDGE = STUDY.parent / "development/ridge"
sys.path.insert(1, str(RIDGE))

from common import load, need, np, read, sha
from metrics import episodes, integer_loss, outcomes, panel, runs
from replay import table
from seventh import add
import verify as entries
from metrics import cutoff


def extra(d, q):
    """Stack predictions to save storage. The page compares only the named subsets."""
    with TemporaryDirectory() as folder:
        for name, pin in entries.PINS.items():
            temp = Path(folder) / (name + ".csv")
            temp.write_bytes(
                gzip.decompress((RIDGE / "inputs" / (name + ".csv.gz")).read_bytes())
            )
            panels, digest = entries.issue(temp)
            need(pin == digest, "entrant")
            flags = cutoff(outcomes(panels[0]))
            x = next(p for p in panels if p.name == d.name)
            need(np.array_equal(x.ids, d.ids), "shared option grid")
            d.models.append(name)
            d.m += 1
            d.p = np.concatenate([d.p, x.p[:, :, -1:]], axis=2)
            q = np.column_stack([q, flags[:, -1]])
    return q


def build(name):
    result = STUDY / "results"
    bank = STUDY / "bank"
    seal = load(result / "seal.json")
    need(sha(bank / "pins.json") == seal["pins"], "forecast bank")
    d = add(outcomes(panel(bank, name)))
    rec = [r for r in read(STUDY / "data/clocks.csv") if r["panel"] == name]
    need([r["file"] for r in rec] == list(d.files), "identity")
    q = np.asarray(load(result / "seventh.json")["fixed"]["thresholds"])
    need(
        np.array_equal(q[:, :6], seal["fixed"]["thresholds"]["5"]), "shared thresholds"
    )
    need(np.all(d.lead[: d.t] == 24) and np.all(d.lead[d.t :] == 48), "row order")
    # Preserve both integer scoring and unrounded threshold decisions in JS.
    # Store twice the integer loss in each field, using the low bit for the alert flag.
    q = extra(d, q)
    v = d.p
    code = 2 * integer_loss(d, v, d.y[:, None, None]) + (
        v > q[np.arange(len(v)) // d.t, None, :]
    )
    opts = []
    for i, row in enumerate(d.ids):
        labels = [int(k) for k in row if k >= 0] + [-1]
        need(np.array_equal(labels[:-1], row[: len(labels) - 1]), "chain")
        opts.append([[k, *code[i, j].tolist()] for j, k in enumerate(labels)])
    examples = load(result / "lists.json")[name]
    cases = {
        k: examples[k] for k in ["pair", "unchanged", "switch", "retained", "nominal"]
    }
    cases["seventh"] = load(result / "seventh_lists.json")[name]["switch"]
    cases["stable"] = list(
        map(
            int,
            next(
                r["idx"]
                for r in read(RIDGE / "results/witness.csv")
                if r["panel"] == name and r["rule"] == "primary"
            ).split(),
        )
    )
    for variant, tag in [("logit", "log"), ("both", "eight")]:
        for key in ["switch", "unchanged"]:
            cases[tag + key] = list(
                map(
                    int,
                    next(
                        r["index"]
                        for r in read(RIDGE / "results/replay.csv")
                        if r["panel"] == name
                        and r["test"] == variant
                        and r["case"] == key
                    ).split(),
                )
            )
    for variant in ("six", "frequency", "ridge", "logit", "both"):
        row = next(
            r
            for r in read(RIDGE / "results/order.csv")
            if r["panel"] == name
            and r["test"] == variant
            and r["criterion"] == "order"
            and r["model"] == "linear"
        )
        cases["locked" + variant] = list(map(int, row["worst_ids"].split()))
    cases["all"] = list(range(d.n))
    expect = {}
    for typ, mask in cases.items():
        rows, a = table(d, q, mask)
        expect[typ] = dict(
            runs=runs(d, set(mask)),
            stats=[
                [
                    r["brier_x1000"],
                    r["either"],
                    r["merged_false_runs"],
                    r["merged_false_h"],
                ]
                for r in rows
            ],
            notice=a.first.max(axis=0).T.tolist(),
        )
    return dict(
        name=name,
        cases=cases,
        expect=expect,
        cuts=np.flatnonzero(d.cuts).tolist(),
        cap=int(d.cap),
        slots=[r["scheduled_utc"] for r in rec],
        begin=str(d.target[0]),
        n=int(d.t),
        models=d.models,
        threshold=q.tolist(),
        options=opts,
        y=d.kp[: d.t].tolist(),
        episodes=[g.tolist() for g in episodes(d.y[: d.t])],
        seal=seal["pins"],
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("out", type=Path)
    arg = p.parse_args()
    data = {str(y): build("fixed-year" + str(y)) for y in (25, 26)}
    raw = json.dumps(data, ensure_ascii=True, separators=(",", ":"), allow_nan=False)
    page = (HOME / "page.html.in").read_text(encoding="utf8")
    need(page.count("__BANK__") == 1 and "<" not in raw, "embedding")
    with arg.out.open("xb") as dest:
        dest.write(page.replace("__BANK__", raw).encode("utf8"))
    print(arg.out.stat().st_size, sha(arg.out))
