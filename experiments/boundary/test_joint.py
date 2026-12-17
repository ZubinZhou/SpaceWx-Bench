"""CSV round trips and small exhaustive comparisons. No test submits anything online."""

import argparse
from pathlib import Path
from types import SimpleNamespace
import sys
import tempfile

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "choice" / "src"))
from common import load, need, write, np
from entrant import PANELS, prepare, issue, example, query_id
from metrics import cutoff, outcomes, panel
from joint import BANK, compiler, make, exact
from paired import together


def submit(path, model):
    def rows():
        for label in PANELS:
            d = panel(BANK, label)
            for i, k in zip(*np.nonzero(d.ids >= 0)):
                p = 0.0 if model == "zero" else d.p[i, k, d.models.index(model)]
                yield dict(id=query_id(label, d, i, k), p=float(p))

    write(path, rows())
    ds, digest = issue(path)
    return ds, cutoff(outcomes(ds[0]))


def roundtrip(folder, exe, model):
    ds, q = submit(folder / (model + ".csv"), model)
    for d in ds[1:]:
        j = d.models.index(model)
        need(np.array_equal(q[:, j], q[:, -1]), "threshold mismatch")
        data, bank = make(d, q, "entry", "paper")
        result = exact(d, data, bank, exe)
        checked = load(HERE / "tables/examples.json")[
            "/".join(["services", d.name, "2024", model])
        ]
        need(result["bounds"] == checked["bounds"], "Different bounds after CSV round trip")
        for k, r in checked["examples"].items():
            row = result["cases"][k]
            need(
                row["lost"][0] == r["lost"]
                and row["gained"][0] == r["gained"]
                and r["files"] == row["files"]
                and r["common"] == row["common"],
                "Different witness",
            )
        if model == "linear":
            prior = load(HERE / "results.json")[d.name[-2:]]
            need(
                result["fixed"] == prior["counts"][2]
                and result["two_shared"] == prior["joint24"]["two_shared"],
                "Reference mismatch",
            )
            need(result["group_masks"] == prior["groups"], "Different event intersections")
        print("Matched CSV and built-in", d.name, model, flush=True)


def small(folder, exe):
    # Truncate only the file budget. Independently replay every singleton
    # by walking the bank and identifying changes without the search tables.
    ds, q = submit(folder / "zero.csv", "zero")
    d = ds[1]
    d.cap = 1
    a, b = make(d, q, "entry", "core")
    z = exact(d, a, b, exe)
    need(z["scanned"] == d.n + 1 and "shortest" not in z["cases"], "degenerate entry")
    calls = [(k, d, q, k, "core") for k in ("entry", "linear")]
    paired = together(calls, exe)
    rows = np.arange(2 * d.t)
    intact = np.arange(6 + 1)
    count = fixed = 0
    for k in [-2, *range(d.n)]:
        c = (d.ids[:, 0] == k).astype(int)
        p = d.p[rows, c]
        losses = np.rint((p - d.y[:, None]) ** 2 * 1e10).astype("i8").sum(0)
        alert = (p > q[d.lead // 24 - 1])[d.y == 0]
        if k == -2:
            intact = np.sign(losses[:, None] - losses)
            before = alert
        if np.array_equal(intact, np.sign(losses[:, None] - losses)):
            count += 1
            fixed += int(np.array_equal(before[:, [0, -1]], alert[:, [0, -1]]))
    need(paired["conditions"]["ranks"]["feasible"] == count == z["ranked"], "ranking count")
    need(paired["conditions"]["fixed"]["feasible"] == fixed, "paired fixed count")
    print("Singleton and empty-list checks passed")


def rolling(folder, exe):
    root = folder / "roll"
    prepare(SimpleNamespace(out=root, policy="rolling"))
    path = folder / "rolling.csv"
    example(SimpleNamespace(out=path, data=root))
    try:
        issue(path, "fixed")
    except ValueError:
        pass
    else:
        raise AssertionError("accepted a CSV for the wrong policy")
    ds, _ = issue(path, "rolling")
    q = cutoff(outcomes(ds[0]))
    d = ds[1]
    r = together([(m, d, q, m, "core") for m in ("entry", "linear")], exe)
    need(r["intact"][1] == 8, "wrong common grid")
    print("Rolling selection and incompatible-ID check passed")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--cxx")
    args = p.parse_args()
    need(__debug__, "Use Python without -O")
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        exe = compiler(root, args.cxx)
        small(root, exe)
        rolling(root, exe)
        for model in ["linear", "mlp"]:
            roundtrip(root, exe, model)
