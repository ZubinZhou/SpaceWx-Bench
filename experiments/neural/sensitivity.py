"""Post-hoc checks on frozen predictions. No refitting or new checkpoints."""

from compare import *


def run(k, root, out, local):
    ds = load_dataset(k, local / k if k in SCALAR else None)
    parts = list(ds.splits())
    variants = []
    selection = []
    for s in parts:
        cost = []
        v = collect(root / k, s, cost, [])
        index = {(r["model"], r["seed"]): r for r in cost}
        for family, names, seeds in [
            ("six_classic", ["ridge", "boost"], [0]),
            ("six_neural", ["mlp", "resnet"], SEEDS),
        ]:
            chosen = []
            for i, seed in enumerate(seeds):
                m = choose(names, index, seed)
                chosen.append(v[m][i])
                check(sum(index[a, seed]["looks"] for a in names) == 6, "Budget")
                selection.append(
                    dict(
                        task=k,
                        fold=s.fold,
                        policy=family,
                        seed=seed,
                        model=m,
                        looks=6,
                        search_s=sum(index[a, seed]["search_s"] for a in names),
                        predict_s=index[m, seed]["predict_s"],
                    )
                )
            v[family] = np.array(chosen)
        variants.append(v)
    pred = {m: np.concatenate([a[m] for a in variants], axis=1) for m in variants[0]}
    result = []
    groups = panels(k, ds, parts)
    extra = {}
    if k == "D2":
        for f in ("2023", "2024", "2025"):
            extra["issue-" + f] = [
                r
                for r in groups["dst-grid"]
                if np.concatenate([s.test.issue for s in parts])[r[0]][:4] == f
            ]
    for panel, rows in sorted({**groups, **extra}.items()):
        for left, right in [
            ("neural", "ridge"),
            ("neural", "boost"),
            ("six_neural", "six_classic"),
        ] + ([("neural", "classic")] if panel in extra else []):
            info = aggregate(k, rows, {"left": pred[left], "classic": pred[right]})
            for r in info:
                if r["model"] != "left":
                    continue
                ref = next(
                    t for t in info if t["span_days"] == r["span_days"] and t["model"] == "classic"
                )
                result.append(
                    dict(
                        task=k,
                        panel=panel,
                        first=left,
                        second=right,
                        span_days=r["span_days"],
                        clusters=r["clusters"],
                        scheduled=r["scheduled"],
                        verified=r["verified"],
                        metric=r["metric"],
                        first_loss=r["loss"],
                        second_loss=ref["loss"],
                        delta=r["delta"],
                        lo=r["lo"],
                        hi=r["hi"],
                    )
                )
    if k == "D3":
        influence = []
        for panel, rows in groups.items():
            keep = [(i, g, float(y)) for i, u, g, y in rows if y != ""]
            names = sorted({g for i, g, y in keep})
            check(len(names) > 1, "Single orbit")

            def scores(method):
                err = defaultdict(list)
                for i, g, y in keep:
                    err[g].append((pred[method][:, i] - y) ** 2)
                x = np.stack([np.mean(err[g], axis=0) for g in names])
                return np.sqrt((x.sum(0) - x) / (len(names) - 1)).mean(1)

            deltas = scores("neural") - scores("classic")
            influence.append(
                dict(
                    task=k,
                    panel=panel,
                    orbits=len(names),
                    min_delta=deltas.min(),
                    max_delta=deltas.max(),
                    lower=int(sum(deltas < 0)),
                )
            )
        write(out / k / "orbit.csv", influence)
    write(out / k / "sensitivity.csv", result)
    write(out / k / "matched.csv", selection)
    print(k, len(result), "post-hoc checks", flush=True)


if __name__ == "__main__":
    a = parser()
    for k in a.tasks:
        run(k, a.run, a.out, a.local)
