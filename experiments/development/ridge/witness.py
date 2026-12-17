"""Verify two common lists, including negative-bin identity. NumPy only."""

import argparse
from pathlib import Path
from tempfile import TemporaryDirectory
import gzip
import hashlib
import verify as entry
from common import read, write, need, np, sha
from order import tasks
from metrics import alert_fields, scores, runs

ROOT = Path(__file__).resolve().parent


def check(tag, d, q, bounds):
    row = next(
        r
        for r in bounds
        if r["test"] == tag
        and r["panel"] == d.name
        and r["model"] == "linear"
        and r["criterion"] == "burden"
    )
    idx = [175, 535] if d.name == "fixed-year25" else [100, 101, 264, 265]
    need(
        int(row["max_loss"]) == 2
        and int(row["first_two"]) == len(idx),
        "maximal and shortest under the relaxed constraint",
    )
    need(0 < len(idx) <= d.cap and runs(d, set(idx)) == 2, "budget")
    b0, den, p0 = scores(d, [])
    b1, _, p1 = scores(d, idx)
    k = d.models.index("linear")
    order = np.argsort(b0)
    need(
        np.all(np.diff(b0[order]) > 0) and np.all(np.diff(b1[order]) > 0),
        "entire strict order",
    )

    def false(p):
        flags = (p[:, k].reshape(2, d.t) > q[:, k, None]) & (d.y[: d.t] == 0)
        return flags

    f0 = false(p0)
    f1 = false(p1)
    need(np.array_equal(f0, f1), "false targets at each lead")
    for rule, kw in [
        ("primary", {}),
        ("quiet24", {"join": 7}),
        ("notice24", {"advance": 24}),
        ("quiet_peak7", {"join": 7, "min_peak": 21}),
    ]:
        z0 = alert_fields(d, p0, q, combined=True, **kw)
        z1 = alert_fields(d, p1, q, combined=True, **kw)
        lost = np.flatnonzero(z0.hit[0, :, k] & ~z1.hit[0, :, k])
        gained = np.flatnonzero(z1.hit[0, :, k] & ~z0.hit[0, :, k])
        if rule == "primary":
            need(len(lost) == 2 and not len(gained), "two original events")

        def first(z, i):
            val = int(z.first[0, i, k])
            return str(val) if val != -10000 else "none"

        yield dict(
            test=tag,
            panel=d.name,
            rule=rule,
            idx=" ".join(map(str, idx)),
            slots=" ".join(map(str, d.slots[idx])),
            order="|".join(d.models[i] for i in order),
            events=z0.n,
            hits0=int(z0.hit[0, :, k].sum()),
            hits1=int(z1.hit[0, :, k].sum()),
            lost=len(lost),
            added=len(gained),
            onset=" ".join(d.target[z0.events[i][0]] for i in lost),
            before_hours=" ".join(first(z0, i) for i in lost),
            after_hours=" ".join(first(z1, i) for i in lost),
            merged_false_starts=int(z0.alarms[0, k]),
            merged_false_hours=int(z0.hours[0, k]),
            false_changed24=int(np.count_nonzero(f0[0] != f1[0])),
            false_changed48=int(np.count_nonzero(f0[1] != f1[1])),
            merged_false_changes=int(np.count_nonzero(f0.any(0) != f1.any(0))),
            merged_mask_sha256=hashlib.sha256(
                f0.any(0).astype(np.uint8).tobytes()
            ).hexdigest(),
        )


if __name__ == "__main__":
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument("--out", type=Path)
    a = args.parse_args()
    from types import SimpleNamespace

    with TemporaryDirectory() as t:
        root = Path(t)
        for k, pin in entry.PINS.items():
            target = root / (k + ".csv")
            target.write_bytes(
                gzip.decompress((ROOT / "inputs" / (k + ".csv.gz")).read_bytes())
            )
            need(sha(target) == pin, "input")
        bounds = read(ROOT / "results/order.csv")
        rows = [
            r
            for tag, d, q in tasks(SimpleNamespace(out=root))
            for r in check(tag, d, q, bounds)
        ]
        for r in rows:
            if r["test"] == "six":
                print(r["panel"], r["rule"], r["hits0"], r["hits1"], r["onset"])
        out = a.out or root / "direct.csv"
        write(out, rows)
        ref = ROOT / "results/witness.csv"
        if ref.exists():
            need(sha(out) == sha(ref), "reference cases")
        print(len(rows), "checks", sha(out))
