"""Recompute public table joins, validation choices and costs without training dependencies."""

import csv, json, statistics, math, sys
from pathlib import Path
from collections import Counter, defaultdict


def require(ok, why):
    if not ok:
        raise ValueError(why)


def close(a, b):
    require(math.isclose(float(a), float(b), rel_tol=1e-9, abs_tol=1e-9), (a, b))


def load(path):
    with path.open(encoding="utf8", newline="") as h:
        return list(csv.DictReader(h))


def unique(rows, keys):
    d = {tuple(r[k] for k in keys.split()): r for r in rows}
    require(len(d) == len(rows), "Duplicate key")
    return d


def main(folder):
    def rows(name):
        return load(folder / (name + ".csv"))

    dev = Path(__file__).resolve().parents[1] / "development"
    plan = unique(load(dev / "manifest.csv"), "task fold")
    cost = unique(rows("cost"), "task fold model seed")
    replay = unique(rows("replay"), "task fold model seed")
    wide = unique(rows("choices"), "task fold policy seed")
    small = unique(rows("matched"), "task fold policy seed")
    require(
        len(plan) == 13
        and len(cost) == 167
        and len(replay) == 105
        and len(wide) == len(small) == 52,
        "Run counts",
    )
    for (k, fold), p in plan.items():
        ids = set()
        classic = (
            ["mean", "rule", "ridge"]
            + (["delta_ridge"] if k in ("D1", "D2", "D3", "D6") else [])
            + ["boost"]
        )
        nets = ["mlp", "resnet"] + (["patch"] if k in ("D1", "D2", "D3") else [])
        for policy, seed, names in [("classic", "0", classic)] + [
            ("neural", s, nets) for s in ["17", "43", "101"]
        ]:
            pool = {}
            for m in names:
                key = k, fold, m, seed
                r = cost[key]
                ids.add(r["split_id"])
                pool[m] = r
                for part in ("train", "val", "test"):
                    require(r[part + "_n"] == p[part], "Wrong split size")
                values = json.loads(r["candidates"])
                require(
                    len(values) == int(r["looks"]) == (1 if m in ("mean", "rule") else 3),
                    "Validation budget",
                )
                close(r["val_loss"], min(values.values()))
                close(r["val_loss"], values[r["chosen"]])
                close(float(r["fit_s"]) + float(r["val_s"]), r["search_s"])
                close(float(r["predict_s"]) * 1e6 / int(r["test_n"]), r["us_per_row"])
                require(
                    all(
                        float(r[c]) >= 0
                        for c in ("fit_s", "val_s", "search_s", "cpu_s", "predict_s", "state_bytes")
                    ),
                    "Cost",
                )
                if seed != "0":
                    t = replay[key]
                    require(
                        t["rows"] == p["test"]
                        and t["test_exact"] == "True"
                        and float(t["validation_error"]) <= 1e-8,
                        "State replay",
                    )
                    require(
                        int(r["parameters"]) > 0
                        and int(r["steps"]) >= int(r["selected_steps"]) > 0,
                        "Neural steps",
                    )
            for table, tag, menu in [
                (wide, policy, names),
                (small, "six_" + policy, ["ridge", "boost"] if policy == "classic" else nets[:2]),
            ]:
                chosen = table[k, fold, tag, seed]
                best = min(menu, key=lambda m: float(pool[m]["val_loss"]))
                require(chosen["model"] == best, "Wrong policy")
                close(chosen["search_s"], sum(float(pool[m]["search_s"]) for m in menu))
                close(chosen["predict_s"], pool[best]["predict_s"])
                close(chosen["looks"], sum(int(pool[m]["looks"]) for m in menu))
        require(len(ids) == 1, "Different split fingerprints")
    ref = unique(load(dev / "reference.csv"), "task panel method")
    scores = unique(rows("scores"), "task panel model span_days")
    proof = unique(rows("verified"), "task panel model seed")
    sense = unique(rows("sensitivity"), "task panel first second span_days")
    require(len(scores) == 1793 and len(proof) == 450 and len(sense) == 699, "Panel completeness")
    require(len(rows("orbit")) == 2, "Both directions required")
    for (k, p, m, span), r in scores.items():
        require(span in (["0"] if k == "D3" else ["14", "28", "56"]), "Span")
        q = ref[k, p, "mean"]
        require(all(r[f] == q[f] for f in ("scheduled", "verified", "metric")), "Schedule or units")
        seeds = [float(v) for v in r["seed_losses"].split("|")]
        close(r["loss"], statistics.mean(seeds))
        if len(seeds) > 1:
            close(r["seed_sd"], statistics.stdev(seeds))
        close(r["loss"], scores[k, p, m, "0" if k == "D3" else "28"]["loss"])
        close(r["delta"], float(r["loss"]) - float(scores[k, p, "classic", span]["loss"]))
        require(float(r["lo"]) <= float(r["hi"]), "Interval endpoints")
        if m in ("mean", "ridge", "classic", "neural"):
            for seed, loss in zip(
                ["17", "43", "101"] if m == "neural" else ["0"], seeds, strict=True
            ):
                v = proof[k, p, m, seed]
                close(v["computed"], loss)
                require(
                    abs(float(v["original"]) - loss) < (6e-9 if m in ("mean", "ridge") else 1e-7),
                    "Score verification",
                )
                if m in ("mean", "ridge"):
                    close(ref[k, p, m]["loss"], v["original"])
    for (k, p, l, r, span), item in sense.items():
        close(item["delta"], float(item["first_loss"]) - float(item["second_loss"]))
        if (k, p, l, span) in scores:
            close(item["first_loss"], scores[k, p, l, span]["loss"])
            close(item["second_loss"], scores[k, p, r, span]["loss"])
    print(
        "Verified 13 splits, 167 fits and controls, 105 neural states, 75 panels and 450 reference checks."
    )


if __name__ == "__main__":
    main(Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).with_name("results"))
