"""Offline regression, negative cases and data interchange checks."""

import csv, tempfile, sys, json
from pathlib import Path
from dataclasses import replace
import numpy as np
from . import load_dataset, sample
from .selection import select, develop
from .core import check, sha


def invalid(fn):
    try:
        fn()
    except ValueError:
        return
    raise AssertionError("Expected rejection")


def run(tmp, parquet=False):
    for task, width in (("D1", 96), ("D2", 120), ("D3", 24)):
        ex = sample(task)
        check(ex.test.y is None and ex.train.x.shape == (64, width), "Practice shapes")
        if task == "D3":
            invalid(lambda: replace(ex, test=replace(ex.test, group=ex.val.group)))
    for task, counts in [
        ("D4", (23360, 21248, 38720)),
        ("D5", (2832, 2544, 4840)),
        ("D6", (6576, 2082, 3012)),
        ("KP", (5816, 5312, 9664)),
    ]:
        ds = load_dataset(task)
        s = ds.split()
        check((len(ds.train), len(ds.val), len(ds.test)) == counts, "Membership")
        check("y" not in s.test[0] and s.test.y is None, "Test labels")
        check(
            set(s.train.target).isdisjoint(s.val.target)
            and set(s.val.target).isdisjoint(s.test.target),
            "Targets",
        )
        check(s.test.columns == s.train.columns == s.val.columns, "Columns")
        invalid(lambda: replace(s, val=s.train))
        invalid(lambda: replace(s, test=s.val))
        invalid(lambda: ds.split("invalid"))
        if task == "D5":
            check(
                s.excluded["late_label"] == 8 and s.excluded["unknown_label"] == 192,
                "Training provenance",
            )
        if task == "D6":
            check(not next(ds.folds())[0], "Rule API changed")

        def factory(train):
            def estimate(view):
                check(view.y is None, "Model saw validation labels")
                return np.full(len(view), np.nan)

            return estimate

        invalid(lambda: select(task, s.train, s.val, {"bad": factory}))
        for fmt in ["npz", "csv"] + (["parquet"] if parquet else []):
            path = tmp / task / fmt
            s.export(path, fmt)
            m = json.loads((path / "manifest.json").read_bytes())
            for name, d in m["files"].items():
                check(sha(path / name) == d, "Integrity")
            for part in ("train", "val", "test"):
                ref = getattr(s, part)
                f = path / (part + "." + fmt)
                if fmt == "npz":
                    with np.load(f, allow_pickle=False) as z:
                        x = z["x"]
                        has_y = "y" in z
                        fields = dict(z)
                        check(np.array_equal(z["mask"], ref.mask), "Mask")
                elif fmt == "parquet":
                    import pyarrow.parquet as pq

                    z = pq.read_table(f)
                    x = np.column_stack([z[n].to_numpy() for n in ref.columns])
                    has_y = "y" in z.column_names
                    fields = z.to_pydict()
                else:
                    with f.open(newline="", encoding="utf8") as handle:
                        reader = csv.DictReader(handle)
                        has_y = "y" in reader.fieldnames
                        rows = list(reader)
                        fields = {k: [r[k] for r in rows] for k in reader.fieldnames}
                        x = np.array([[float(r[n]) for n in ref.columns] for r in rows])
                if has_y:
                    for k in ("y", "weight"):
                        check(
                            np.array_equal(np.asarray(fields[k], dtype=float), getattr(ref, k)), k
                        )
                else:
                    check("weight" not in fields, "Test weights")
                for k in ("issue", "target", "group"):
                    key = k if fmt == "npz" or k == "group" else k + "_utc"
                    check(np.array_equal(fields[key], getattr(ref, k)), key)
                if fmt != "npz":
                    for j, k in enumerate(ref.columns):
                        check(
                            np.array_equal(
                                np.asarray(fields[k + "_valid"], str), ref.mask[:, j].astype(str)
                            ),
                            k,
                        )
                check(
                    np.array_equal(x, ref.x, equal_nan=True) and has_y == (part != "test"),
                    "Round trip",
                )
        out = tmp / task / "fit"
        develop(ds, out)
        check((out / "scores/scores.csv").exists(), "Scoring")
        print(task, *counts, "ok", flush=True)


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as folder:
        run(Path(folder), "--parquet" in sys.argv)
