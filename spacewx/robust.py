"""A model sees only one eligible bulletin or sanitized radio history per call."""

import json
import sys
from collections import Counter, defaultdict
from math import lcm
from pathlib import Path
from types import MappingProxyType as view

from .core import ROOT, baseline, check, number, read, sha, write


def stress(ds, out, fit=baseline, cap=33, segments=2, year="2025"):
    sys.path[:0] = [str(ROOT / "experiments/episodes"), str(ROOT / "experiments/linked")]
    from outages import constrained, runs
    from shared import Problem, chain

    task = ds.task
    check(task in ("D6", "KP"), "Use KP or D6")
    check(0 <= cap <= 100 and 1 <= segments <= 4, "Use a cap from 0 to 100 and one to four runs")
    out = Path(out)
    out.mkdir(parents=True)
    model = fit(next(ds.folds())[0])
    solar = task == "D6"
    details = []
    slots = {}
    counts = Counter()
    if solar:
        rows = read("D6", "test")
        valid = Counter(r["report"] for r in rows if r["report"])
        for r in rows:
            key = r["report"]
            if valid[key] != 3:
                continue
            slots[key] = r["issue_utc"]
            stripped = dict(r, prior="", prior_id="", reserve="")
            a = number(task, model(view(dict(r, reserve=""))))
            b = number(task, model(view(stripped)))
            details.append(
                dict(
                    target=r["target_utc"],
                    lead=r["lead_h"],
                    reference=float(r["current"]),
                    ids=[key, r["prior_id"]],
                    preds=[a, b],
                )
            )
    else:
        choices = defaultdict(list)
        for v in read(task, "options"):
            choices[v["issue_utc"], v["target_utc"]].append(v)
        for r in read(task, "test"):
            if not r["issue_utc"].startswith(year):
                continue
            options = choices[r["issue_utc"], r["target_utc"]]
            ids = []
            preds = []
            for opt in options:
                check(max(opt["printed_utc"], opt["slot_utc"]) <= r["issue_utc"], "Future bulletin")
                key = opt["report"]
                check(slots.setdefault(key, opt["slot_utc"]) == opt["slot_utc"], "Version mismatch")
                ids.append(key)
                preds.append(
                    number(
                        task,
                        model(
                            view(
                                dict(
                                    r,
                                    **{k: opt[k] for k in ("slot_utc", "printed_utc", "kp_thirds")},
                                )
                            )
                        ),
                    )
                )
            details.append(
                dict(
                    target=r["target_utc"],
                    lead=r["lead"],
                    reference=float(r["native"]),
                    ids=ids,
                    preds=preds,
                )
            )
    check(len(details) > 0, "Empty calendar")
    frozen = out / "issued.json"
    frozen.write_text(json.dumps(details, allow_nan=False, separators=(",", ":")))
    pin = sha(frozen)
    y = {r["target_utc"]: float(r["flux" if solar else "gfz"]) for r in read(task, "verify")}
    order = tuple(sorted(slots, key=slots.get))
    idx = {k: i for i, k in enumerate(order)}
    counts = Counter(r["lead"] for r in details)
    scale = 10**7 if solar else 10**11
    weights = lcm(*counts.values())
    uses = []
    terms = defaultdict(int)
    nom = 0
    pool = []
    for r in details:
        ids = r["ids"]
        obs = y[r["target"]]
        loss = lambda v: abs(v - obs) if solar else (v - obs) ** 2
        gains = [
            round((loss(r["reference"]) - loss(v)) * scale) * (weights // counts[r["lead"]])
            for v in r["preds"]
        ]
        if solar:
            i = idx[ids[0]]
            nom += gains[0]
            terms[i,] += gains[0]
            if ids[1] in idx:
                j = idx[ids[1]]
                check(j < i, "Future history")
                terms[j,] += gains[0] - gains[1]
                terms[j, i] -= gains[0] - gains[1]
        else:
            uses.append(([idx[t] for t in ids], gains, 0))
        pool.append((r, gains))
    p = Problem(order, nom, terms) if solar else chain(order, uses)
    value, mask = constrained(p, [cap], [segments])[cap, segments]
    gone = {order[i] for i in mask}
    trace = []
    total = 0
    for r, g in pool:
        ids = r["ids"]
        if solar:
            rank = None if ids[0] in gone else int(ids[1] in gone)
        else:
            rank = next((i for i, k in enumerate(ids) if k not in gone), None)
        total += 0 if rank is None else g[rank]
        trace.append(
            dict(
                target=r["target"],
                lead=r["lead"],
                selected="common" if rank is None else rank,
                gain_units=0 if rank is None else g[rank],
            )
        )
    check(total == value and sha(frozen) == pin and runs(mask) <= segments, "Replay mismatch")
    den = scale * weights * len(counts) // (1 if solar else 1000)
    result = dict(
        task=task,
        example="teaching",
        fit=fit.__name__,
        candidate=model.__name__,
        reference="persistence" if solar else "native",
        terminal="common, zero difference" if solar else "native",
        clock="triples" if solar else "header",
        period="N24 triples" if solar else year,
        versions=len(order),
        uses=dict(counts),
        cap=cap,
        segments=segments,
        nominal=p.gain / den,
        minimum=value / den,
        denominator=den,
        unit="sfu MAE reduction" if solar else "Brier reduction x 1000",
        sha256=pin,
        removed=sorted(gone, key=slots.get),
    )
    write(out / "trace.csv", trace)
    (out / "report.json").write_text(json.dumps(result, indent=2))
    return result
