"""Add one local, pointwise probability model to the six frozen services.

Use only the current row's two numeric predictors. Timestamps identify the
decision, never inputs to the reference example. No custom code is imported.
"""

import argparse
import csv
import hashlib
import math
from collections import Counter
from pathlib import Path

from common import HERE, need, np, read, save, sha, write
from inputs import historical_labels, view
from metrics import cutoff, outcomes, panel
from replay import table
from reproduce import compile_code
from scan import compiled, execute, select, summarize, verify

BANK = HERE / "bank"
PANELS = ["fixed-valid24", "fixed-year25", "fixed-year26"]


def trainrows():
    tr = view("fixed", "train")
    y = historical_labels(tr) >= 15
    for i, origin in enumerate(tr.issue):
        if tr.ids[i, 0] < 0:
            continue
        lead = 24 if i < len(y) else 48
        j = i % len(y)
        yield dict(
            issue_utc=origin,
            target_utc=tr.target[j],
            lead_h=lead,
            native=tr.native[i],
            bulletin_kp=tr.x[i, 0, 1],
            y=int(y[j]),
        )


def query_id(name, d, i, j):
    raw = "|".join([name, str(d.issue[i]), str(int(d.lead[i])), str(d.files[d.ids[i, j]])])
    return hashlib.sha256(raw.encode()).hexdigest()[:24]


def queries():
    for name in PANELS:
        d = panel(BANK, name)
        data = view("fixed", name.split("-")[1])
        need(np.array_equal(data.ids, d.ids) and np.array_equal(data.files, d.files), "calendar")
        for i, j in zip(*np.nonzero(d.ids >= 0)):
            yield dict(
                id=query_id(name, d, i, j),
                split="validation" if name == PANELS[0] else "test",
                issue_utc=d.issue[i],
                target_utc=d.target[i],
                lead_h=d.lead[i],
                native=data.native[i],
                bulletin_kp=data.x[i, j, 1],
            )


def prepare(a):
    a.out.mkdir(parents=True, exist_ok=False)
    write(a.out / "train.csv", trainrows())
    rows = list(queries())
    need(len(rows) == len({r["id"] for r in rows}), "ID collision")
    write(a.out / "queries.csv", rows)
    print("Validation and test rows, including older reports:", len(rows))


def example(a):
    def key(r):
        # Empirical event frequencies by lead and bulletin Kp in thirds.
        return r["lead_h"], round(float(r["bulletin_kp"]) * 3)

    train = read(a.data / "train.csv")
    c = Counter(key(r) for r in train)
    n = Counter(key(r) for r in train if r["y"] == "1")
    count = Counter(r["lead_h"] for r in train)
    positive = Counter(r["lead_h"] for r in train if r["y"] == "1")

    def estimate(r):
        h = r["lead_h"]
        return (n[key(r)] + 10 * positive[h] / count[h]) / (c[key(r)] + 10)

    write(a.out, (dict(id=r["id"], p=estimate(r)) for r in read(a.data / "queries.csv")))


def issue(path):
    # Read once. Construct and validate every forecast before opening any target.
    payload = path.read_bytes()
    values = {}
    import io

    rows = csv.reader(io.StringIO(payload.decode("utf-8-sig"), newline=""), strict=True)
    need(next(rows, None) == ["id", "p"], "Expected header id,p")
    for row in rows:
        need(len(row) == 2, "Expected exactly two columns")
        key, v = row
        need(key not in values, "Duplicate ID: " + key)
        p = float(v)
        need(math.isfinite(p) and 0 <= p <= 1, "Invalid probability: " + key)
        values[key] = p
    output = []
    for name in PANELS:
        d = panel(BANK, name)
        extra = d.p[:, :, -1].copy()
        for i, j in zip(*np.nonzero(d.ids >= 0)):
            k = query_id(name, d, i, j)
            need(k in values, "Missing forecast: " + k)
            extra[i, j] = values.pop(k)
        d.p = np.concatenate([d.p, extra[:, :, None]], axis=2)
        d.models.append("entry")
        d.m += 1
        output.append(d)
    need(not values, "Unknown IDs")
    return output, hashlib.sha256(payload).hexdigest()


def score(a):
    need(not a.out.exists(), "Use a fresh output folder")
    panels, digest = issue(a.predictions)
    a.out.mkdir(parents=True)
    save(a.out / "input.json", dict(sha256=digest, bank=sha(BANK / "pins.json"), panels=PANELS))
    exact = None
    if not a.nominal:
        (a.out / "bin").mkdir()
        exact = next(compile_code(a.out / "bin", a.cxx))
    choices = []
    nominal = []
    for n, d in enumerate(panels):
        d = outcomes(d)
        if n == 0:
            q = cutoff(d)
        base, _ = table(d, q, [])
        nominal.extend(dict(panel=d.name, **r) for r in base)
        if exact:
            c = compiled(d, q)
            raw, _ = execute(c, d, exact, a.out / "raw", d.name)
            front = summarize(raw, d, c)
            verify(d, q, front)
            choices.extend(front)
            row = next(
                r
                for r in front
                if r["model"] == "entry" and r["score"] == "brier" and r["clock_rule"] == "strict"
            )
            print(
                d.name,
                "strict wins",
                row["wins"],
                "of",
                row["total"],
                "max regret",
                round(row["regret"], 6),
            )
        if n == 0:
            policies = (
                select(front, d.m)
                if exact
                else {"nominal": min(base, key=lambda r: r["brier_x1000"])["model"]}
            )
            save(
                a.out / "validation.json",
                dict(
                    predictions=digest, models=d.models, thresholds=q.tolist(), selection=policies
                ),
            )
    write(a.out / "nominal.csv", nominal)
    if exact:
        write(a.out / "front.csv", choices)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest="command", required=True)
    for fn in [prepare, example, score]:
        q = sub.add_parser(fn.__name__)
        q.add_argument("--out", type=Path, required=True)
        q.set_defaults(fn=fn)
    sub.choices["example"].add_argument("--data", type=Path, required=True)
    q.add_argument("--predictions", type=Path, required=True)
    q.add_argument("--nominal", action="store_true", help="Skip enumeration and compilation")
    q.add_argument("--cxx")
    args = p.parse_args()
    try:
        args.fn(args)
    except (ValueError, OSError, csv.Error) as e:
        p.error(str(e))
