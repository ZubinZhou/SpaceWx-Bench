"""Retrospective transfer of validation choices. No tuning on the test rows."""

from comparison import (
    BANK,
    BASE,
    MODELS,
    Study,
    expanded,
    fit,
    need,
    np,
    save,
    write,
    worst_negative,
)
from common import read
from pathlib import Path
import argparse

FOLDS = {
    "fixed-valid24": ["fixed-year25", "fixed-year26", "fixed-later"],
    "rolling-year25": ["rolling-later"],
}


def select(rows):
    # Model order is a final deterministic tie break. False hours are merged by UTC target.
    return dict(
        brier=min(rows, key=lambda r: r["brier_x1000"])["model"],
        intact=min(rows, key=lambda r: (-r["intact"], r["max_h"]))["model"],
        floor=min(rows, key=lambda r: (-r["minimum"], r["max_h"]))["model"],
    )


def seal(dest, rates):
    selections = []
    for validation in FOLDS:
        v = expanded(validation)
        for rate in rates:
            for guard in [False, True]:
                q = fit(v, rate, guard)
                st = Study(v, q)
                rows = st.summaries()
                for r in rows:
                    need(
                        max(r["fp24"], r["fp48"]) * 100 <= rate * r["negative"], "intact threshold"
                    )
                for pool in ["core", "mix"]:
                    choices = select(rows[:6] if pool == "core" else rows)
                    selections.append(
                        dict(
                            validation=validation,
                            rate=rate,
                            pool=pool,
                            threshold="guarded" if guard else "ordinary",
                            choices=choices,
                            models=v.models,
                            thresholds=q.tolist(),
                            validation_rows=rows,
                        )
                    )
        print("Frozen", validation, flush=True)
    save(dest / "selection.json", selections)


def evaluate(dest):
    selections = read_seal(dest)
    rows = []
    comparisons = []
    examples = {}
    for validation, tests in FOLDS.items():
        for name in tests:
            d = expanded(name)
            previous = None
            for policy in selections:
                if policy["validation"] != validation:
                    continue
                tag = {k: policy[k] for k in ["validation", "rate", "threshold"]}
                if tag != previous:
                    q = np.array(policy["thresholds"])
                    need(d.models == policy["models"], "forecast roster")
                    st = Study(d, q)
                    bymodel = st.summaries()
                    for i, r in enumerate(bymodel):
                        r.update(tag)
                        for h in (24, 48):
                            r["worst" + str(h)] = int(
                                worst_negative(d, h, i, q[h // 24 - 1, i])[0]
                            )
                        rows.append(r)
                    previous = tag
                choices = policy["choices"]
                for rule in ["brier", "intact"]:
                    a, b = choices["floor"], choices[rule]
                    w = st.pair(a, b)
                    ra, rb = [bymodel[d.models.index(k)] for k in (a, b)]
                    key = "/".join(
                        map(str, (name, policy["rate"], policy["threshold"], policy["pool"], rule))
                    )
                    examples[key] = w
                    comparisons.append(
                        dict(
                            **tag,
                            panel=name,
                            pool=policy["pool"],
                            reference=rule,
                            floor_model=a,
                            other_model=b,
                            intact_difference=ra["intact"] - rb["intact"],
                            floor_difference=ra["minimum"] - rb["minimum"],
                            worst_hour_difference=ra["max_h"] - rb["max_h"],
                            **{k: v["value"] for k, v in w.items()}
                        )
                    )
            print("Checked", name, flush=True)
    write(dest / "scores.csv", rows)
    write(dest / "contrasts.csv", comparisons)
    save(dest / "witnesses.json", examples)


def read_seal(dest):
    from common import load

    return load(dest / "selection.json")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument(
        "--primary", action="store_true", help="Use only the 5 percent validation budget"
    )
    a = parser.parse_args()
    a.out.mkdir(parents=True, exist_ok=False)
    seal(a.out, [5] if a.primary else [1, 5, 10])
    evaluate(a.out)
