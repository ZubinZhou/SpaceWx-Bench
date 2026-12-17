"""Check both selected policies against the official scorer and published controls."""

from compare import parser, load, check, csv_rows, write, SCALAR, load_dataset, HERE
from pathlib import Path
import numpy as np


def official(k, folder):
    if k not in SCALAR:
        for r in csv_rows(folder / "scores.csv"):
            panel = "/".join(
                r[n] for n in ("period", "clock", "cycle", "lead_h", "labels") if n in r
            )
            yield (
                panel,
                int(r["scheduled"]),
                int(r["verified"]),
                float(r.get("mae", r.get("brier"))),
            )
        return
    for task in SCALAR[k]:
        j = load(folder / (task + ".json"))
        if k == "D2":
            c = j["strata"]["calendar"]
            check(c["a"]["issued"] == c["eligible"], "D2 coverage")
            yield task, c["eligible"], c["truth_known"], c["a"]["own_rmse_nt"]
        else:
            a = j["submissions"]["a"]
            check(a["issued"] == j["eligible"], "Scalar coverage")
            yield task, j["eligible"], j["known_truth"], a["rmse_on_own_issued_known_truth"]


def verify(k, root, out, local):
    folder = root / k
    dest = out / k
    dest.mkdir(parents=True)
    ds = load_dataset(k, local / k if k in SCALAR else None)
    tab = {
        (r["model"], r["panel"]): r
        for r in csv_rows(folder / "scores.csv")
        if int(r["span_days"]) in (0, 28)
    }
    checks = []

    def match(m, p, seed, i, n, v, loss, tol):
        r = tab[m, p]
        check(n == int(r["scheduled"]) and v == int(r["verified"]), "Different panel membership")
        score = float(r["seed_losses"].split("|")[i])
        check(abs(loss - score) < tol, (m, p, score, loss))
        checks.append(
            dict(
                task=k,
                model=m,
                panel=p,
                seed=seed,
                scheduled=n,
                verified=v,
                original=loss,
                computed=score,
                error=abs(loss - score),
            )
        )

    for r in csv_rows(HERE.parent / "development/reference.csv"):
        if r["task"] == k:
            match(
                r["method"],
                r["panel"],
                0,
                0,
                int(r["scheduled"]),
                int(r["verified"]),
                float(r["loss"]),
                6e-9,
            )
    for name, seeds in [("classic", [0]), ("neural", [17, 43, 101])]:
        for i, seed in enumerate(seeds):
            model = name + "_" + str(seed)
            path = dest / model
            ds.evaluate(folder / model / "predictions", path)
            for p, n, v, loss in official(k, path):
                match(name, p, seed, i, n, v, loss, 1e-7)
            print(k, model, "OK", flush=True)
    check(len(checks) == 6 * len([m for m, p in tab if m == "classic"]), "Coverage")
    write(dest / "verified.csv", checks)


if __name__ == "__main__":
    args = parser()
    for k in args.tasks:
        verify(k, args.run, args.out, args.local)
