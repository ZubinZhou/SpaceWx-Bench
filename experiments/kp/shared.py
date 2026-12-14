"""Prepare complete same-time NOAA bulletin cases and solve their joint ordering limits."""

import argparse
import csv
from datetime import datetime
from hashlib import sha256
import json
from pathlib import Path
import sys
from time import monotonic

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "benchmark"))
import archive_bounds as ab

FLARE = HERE.parent / "flare"
PERIODS = {"2023-25": "data", "2026": "data-2026"}
EDGES = [(1, 0), (2, 1), (3, 2), (3, 0)]
DESIGN = "c75b1accfd584726b2e0729cc8b4a1843f1f0df9996e30d2feaa1329ec490adf"
LOCK = {
    "data/observations.csv": "7b6fb3e76570a0b3fdf39c7d58a430f2b0d9b90849c511622c8c9bfb95073c8d",
    "data/updates.csv": "4608ece4d429a2f53b72fa3cdb9346ff2c8dece23450a51720e244c215752a11",
    "data-2026/observations.csv": "b013ac067e6c6f30f8597d05fcf3bc60eebf04676e1aca54a4b4eb42043c34cf",
    "data-2026/updates.csv": "39f8efc50f808a15aa1303e7b0464d10c881263a8ff8656b57b96ae62983e451",
    "estimated.csv": "c80f05186d78076920d44267cf20237d8a48c9ce39bb29402abd11ca7945d0ee",
    "../flare/data/days.csv": "1564140e678fccc09e3d3b0745525ac9525179cb1b3853c85d9602405f1c6478",
    "../flare/forecasts.csv": "d82e63f5f3cd201e0731190274b8b92d7f07100f041a23fe2d950b8dcc4214ef",
    "shared.md": DESIGN,
}
METHODS = {"Kp": dict(loss="absolute", scale=3), "flare": dict(loss="squared", scale=100)}


def read(file):
    with file.open("r", encoding="utf8", newline="") as f:
        yield from csv.DictReader(f, strict=True)


def tick(s):
    return int(datetime.fromisoformat(s.replace("Z", "+00:00")).timestamp())


def inventory(period):
    for name, h in LOCK.items():
        ab.need(sha256((HERE / name).read_bytes()).hexdigest() == h, "Locked data " + name)
    path = HERE / PERIODS[period]
    truth = {r["target_utc"]: int(r["kp_thirds"]) for r in read(path / "observations.csv")}
    dgd = {r["target_utc"]: int(r["estimated_thirds"]) for r in read(HERE / "estimated.csv")}
    science = {r["target_utc"]: 100 * int(r["flux"]) for r in read(FLARE / "data/days.csv")}
    files = {}
    values = {}
    for task, table, k in [
        ("Kp", path / "updates.csv", "kp_thirds"),
        ("flare", FLARE / "forecasts.csv", "r3_pct"),
    ]:
        for r in read(table):
            if r.get("archive", "ncei") != "ncei":
                continue
            target = r["target_utc"]
            if target not in truth:
                continue
            f = r["scheduled_utc"]
            slot = tick(f)
            arrival = max(slot, tick(r["issued_utc"])) if r["issued_utc"] else None
            ab.need(files.setdefault(f, [slot, arrival]) == [slot, arrival], "Delivery mismatch")
            ab.need((arrival is None) == (not r[k]), "Partial file")
            series = values.setdefault((task, target), {})
            j = int(r["cycle"])
            ab.need(j not in series, "Repeated vintage")
            series[j] = (f, int(r[k]) if r[k] else None)
    days = 1096 if period == "2023-25" else 273
    ab.need(len(files) == 2 * days + 2 and len(values) == days * 9, "Joint roster")
    ab.need(
        sum(a is None for _, a in files.values()) == (560 if days == 1096 else 2), "Missing files"
    )
    return files, values, truth, dgd, science


def example(source, labels, domain, new, old):
    files, values, truth, dgd, science = source
    result = []
    for (task, t), reports in values.items():
        obs = (truth if labels == "gfz" else dgd)[t] if task == "Kp" else science[t]
        default, limit, radius = (6, 27, 3) if task == "Kp" else (5, 100, 10)
        versions = {}
        for j in range(new + 1):
            name, v = reports[j]
            if v is None:
                anchor = default
                for i in range(j):
                    key, x = reports[i]
                    if x is not None and files[key][1] <= files[name][0]:
                        anchor = x
                v = (
                    [max(0, anchor - radius), min(limit, anchor + radius)]
                    if domain == "restricted"
                    else [0, limit]
                )
            versions[name] = v
        result.append(
            dict(
                id=task + "/" + t,
                task=task,
                early=files[reports[old][0]][0],
                late=files[reports[new][0]][0],
                at=tick(t),
                y=obs,
                backup=default,
                versions=versions,
            )
        )
    return dict(tasks=METHODS, files=files, targets=result)


def dump(file, data):
    with file.open("x", encoding="utf8", newline="\n") as f:
        json.dump(data, f, separators=(",", ":"), allow_nan=False)
        f.write("\n")


def csvout(file, data):
    with file.open("x", encoding="utf8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(data[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(data)


def selected(fronts, signs):
    for cost, points in enumerate(fronts[signs]):
        correct = next((q for q in points if min(q[0]) > 0), None)
        if correct:
            return cost, correct
    return None, None


def verify_shared(doc, cap, tag):
    """Solve shared timing first. Relax only if the two tight lower bounds differ."""
    scale = ab.validate(doc)
    fronts = ab.solve(doc, cap)
    rows = []
    sizes = []
    proofs = []
    one = {}
    for signs, series in fronts.items():
        for budget, points in enumerate(series):
            for i, v in enumerate(signs):
                val = max(q[0][i] for q in points)
                ab.need(one.setdefault((budget, i, v), val) == val, "Marginal extrema")
    for b in range(cap + 1):
        sizes.append(
            dict(
                **tag,
                budget=b,
                kp_n=scale["Kp"] // 3,
                flare_n=scale["flare"] // 10000,
                kp_min=-one[b, 0, -1],
                kp_max=one[b, 0, 1],
                flare_min=-one[b, 1, -1],
                flare_max=one[b, 1, 1],
            )
        )
    for signs in fronts:
        separate = [
            next((b for b in range(cap + 1) if one[b, k, v] > 0), None) for k, v in enumerate(signs)
        ]
        trivial = max(separate) if None not in separate else None
        common, pair = selected(fronts, signs)
        if common is not None:
            proof = ab.certificate(doc, signs, pair)
            ab.verify(doc, proof)
            proofs.append(proof)
        if common == trivial:
            shared_set = trivial
        else:
            ab.need(trivial is not None and (common is None or common > trivial), "Lower bound")
            # Smaller budgets only. A true witness also certifies a relaxed one.
            bound = cap if common is None else common - 1
            loose = ab.solve(doc, bound, True, directions=[signs])
            shared_set, relaxed = selected(loose, signs)
            if shared_set is None or (common is not None and shared_set >= common):
                shared_set = common
            else:
                proof = ab.certificate(doc, signs, relaxed, True)
                ab.verify(doc, proof)
                proofs.append(proof)
        rows.append(
            dict(
                **tag,
                maximum=cap,
                kp_sign=signs[0],
                flare_sign=signs[1],
                kp_only=separate[0],
                flare_only=separate[1],
                independent=trivial,
                shared_set=shared_set,
                shared_time=common,
            )
        )
    return sizes, rows, proofs


def run(a):
    start = monotonic()
    if a.export:
        src = inventory(a.period)
        doc = example(src, a.product, a.domain, *EDGES[a.edge])
        ab.validate(doc)
        dump(a.out, doc)
        return
    a.out.mkdir(parents=True, exist_ok=False)
    result = []
    mins = []
    certs = []
    for phase, cap in [("2026", 2), ("2023-25", 8)]:
        src = inventory(phase)
        for new, old in EDGES:
            for product in ("gfz", "dgd"):
                for regime in ("full", "restricted"):
                    case = example(src, product, regime, new, old)
                    meta = dict(period=phase, product=product, domain=regime, new=new, old=old)
                    bounds, signs, proof = verify_shared(case, cap, meta)
                    result.extend(bounds)
                    mins.extend(signs)
                    certs.append(dict(**meta, proof=proof))
                    print(
                        round(monotonic() - start, 2),
                        phase,
                        product,
                        regime,
                        new,
                        old,
                        [(s["independent"], s["shared_set"], s["shared_time"]) for s in signs],
                        flush=True,
                    )
    csvout(a.out / "budgets.csv", result)
    csvout(a.out / "joint.csv", mins)
    dump(a.out / "certificates.json", dict(design=DESIGN, synthetic=True, panels=certs))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("out", type=Path)
    p.add_argument("--export", action="store_true")
    p.add_argument("--period", choices=PERIODS, default="2026")
    p.add_argument("--product", choices=["gfz", "dgd"], default="gfz")
    p.add_argument("--domain", choices=["full", "restricted"], default="full")
    p.add_argument(
        "--edge", type=int, choices=range(4), default=2, help="0=1-0, 1=2-1, 2=3-2, 3=3-0"
    )
    run(p.parse_args())
