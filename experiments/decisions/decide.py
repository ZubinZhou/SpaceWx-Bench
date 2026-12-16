"""Exact finite-record decisions at integer half-sfu precision."""

import sys
import csv
import itertools
from pathlib import Path
import numpy as np

base = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(base / "horizon"))
from radio import all_panels
from protocol import RATES

weights = [(1, 1, 1), (3, 1, 1), (1, 3, 1), (1, 1, 3)]
axes = [(1, 0, 0), (0, 1, 0), (0, 0, 1)]


def singles(tab):
    # Damage of dropping one release in isolation, including future trend inputs.
    v = tab.g.copy()
    if tab.kind == "memory":
        for j in range(3):
            v[: -j - 1] += tab.g[j + 1 :] - tab.states[j + 1 :, 1 << j]
    return v


def run(path):
    with path.open("x", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(
            "panel scope return weights pct reports k denominator2 nominal shared independent additive known".split()
        )
        for panel, x in all_panels().items():
            for scope in ("triples", "calendar"):
                for recovery, tab in zip(("next", "never"), x.boards(scope)):
                    n = tab.n
                    grid = [n * p // 100 for p in RATES]
                    curves = {q: tab.solve(q)[0] for q in axes + weights}
                    damage = singles(tab)
                    for pct, k in zip(RATES, grid):
                        gone = tuple((2 * i + 1) * n // (2 * k) for i in range(k))
                        scenario = tab.replay(gone)
                        for q in weights:
                            initial = curves[q][0]
                            coupled = curves[q][k]
                            split = sum(v * curves[a][k] for v, a in zip(q, axes))
                            approx = initial - int(
                                np.sort(np.maximum(damage @ q, 0))[n - k :].sum()
                            )
                            known = int(np.dot(scenario, q))
                            assert split <= coupled <= known and coupled <= initial
                            if recovery == "next":
                                assert approx == coupled
                            w.writerow(
                                [
                                    panel,
                                    scope,
                                    recovery,
                                    "".join(map(str, q)),
                                    pct,
                                    n,
                                    k,
                                    2 * int(np.dot(tab.counts, q)),
                                    initial,
                                    coupled,
                                    split,
                                    approx,
                                    known,
                                ]
                            )
            print(panel, flush=True)


def compare(path, out):
    with path.open() as f, out.open("x", newline="") as g:
        w = csv.writer(g, lineterminator="\n")
        w.writerow(
            "panel scope return weights pct cost_sfu method shared_sfu proxy_sfu decision margin_lost_sfu".split()
        )
        for row in csv.DictReader(f):
            den = int(row["denominator2"])
            exact = int(row["shared"])
            for cost, method in itertools.product(
                (0, 1, 5), ("independent", "additive", "known")
            ):
                other = int(row[method])
                yes = 10 * exact > cost * den
                pick = 10 * other > cost * den
                verdict = (
                    ("pass" if yes else "reject")
                    if yes == pick
                    else ("false_pass" if pick else "false_reject")
                )
                dist = abs(10 * exact - cost * den) / (10 * den) if yes != pick else 0
                w.writerow(
                    [
                        *list(row.values())[:5],
                        cost / 10,
                        method,
                        f"{exact / den:.9f}",
                        f"{other / den:.9f}",
                        verdict,
                        f"{dist:.9f}",
                    ]
                )


if __name__ == "__main__":
    root = Path(sys.argv[1])
    root.mkdir(parents=True, exist_ok=True)
    run(root / "minima.csv")
    compare(root / "minima.csv", root / "choices.csv")
