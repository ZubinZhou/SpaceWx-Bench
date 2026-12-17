"""Build the portable D5 option bank from the full distribution (no refit)."""

from pathlib import Path
import sys, json, csv, gzip, hashlib
from datetime import datetime

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "stressnet"))
from grid import grid, targets, data, np, unroll, check, YEARS
from losses import bank, HERE as STRESS

# Fixed second checkpoint for each family. No search over test performance.
SNAPSHOTS = ["ridge_0_1", "boost_0_1", "mlp_17_1"]


def inputs(row):
    return [None if not np.isfinite(x) else float(x) for x in row[:4]]


def prepare():
    split = data("D5")
    weights = split.train.weight
    terminal = float(weights @ split.train.y)
    raw = bank("D5", STRESS / "bank")
    out = dict(terminal=terminal, train=[], panels={})
    tr = split.train
    for i, x in enumerate(tr.x):
        if x[-1] == 0 and x[4] < 3:
            out["train"].append([tr.issue[i], tr.target[i], int(x[4]), inputs(x), int(tr.y[i])])
    with (STRESS.parent / "flare/data/days.csv").open(encoding="utf8") as f:
        catalog = {r["target_utc"]: r["edited"] for r in csv.DictReader(f)}
    for key in YEARS:
        g = grid("D5", key)
        check(str(raw[key + "_pin"]) == g.signature, "grid digest")
        v = split.val if key == "val" else split.test
        y = targets(g)
        forecasts = np.column_stack([unroll(g, raw[key + "_" + m]) for m in SNAPSHOTS])
        days = {}
        for r, i in enumerate(g.idx):
            issue, t = v.issue[i], v.target[i]
            advance = (
                datetime.fromisoformat(t) - datetime.fromisoformat(issue)
            ).total_seconds() / 3600
            cycle = int(v.x[i, 4])
            check(advance == 47.5 - 12 * cycle, "header clock")
            if advance < 12:
                continue
            label = int(y[r]) if np.isfinite(y[r]) else None
            if key != "val":
                check(catalog[t] == ("" if label is None else str(label)), "edited day")
            day = days.setdefault(t, dict(y=label, rows=[]))
            check(day["y"] == label, "day truth")
            files = g.links[r]
            check(all(s <= issue for s, _ in files), "future file")
            a = inputs(v.x[i])
            columns = [j for j, x in enumerate(a) if x is not None]
            check(len(columns) == len(files), "mask")
            rows = []
            for mask in range(1 << len(files)):
                values = list(a)
                for bit, j in enumerate(columns):
                    if mask >> bit & 1:
                        values[j] = None
                latest = next((x for x in reversed(values) if x is not None), terminal)
                p = [latest, *forecasts[g.starts[r] + mask].tolist()]
                if mask == g.bits[r]:
                    check(all(x == terminal for x in p), "common fallback")
                rows.append([values, p])
            day["rows"].append([cycle, issue, files, rows])
        for d in days.values():
            d["rows"].sort()
            check([r[0] for r in d["rows"]] == [0, 1, 2], "missing cycle")
        out["panels"][key] = days
    return (
        json.dumps(out, allow_nan=False, separators=(",", ":"), sort_keys=True) + "\n"
    ).encode()


if __name__ == "__main__":
    import argparse

    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out", type=Path)
    args = p.parse_args()
    blob = prepare()
    if args.out:
        with args.out.open("xb") as f:
            f.write(gzip.compress(blob, mtime=0))
    else:
        check(gzip.decompress((HERE / "days.json.gz").read_bytes()) == blob, "day options")
    print("D5 option payload", hashlib.sha256(blob).hexdigest())
