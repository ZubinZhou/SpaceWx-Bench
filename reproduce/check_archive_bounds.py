"""Enumerate short calendars at every integer time and compare complete Pareto frontiers.

Times, admissible values, file subsets and clock assumptions are finite in
these software tests. Uses only the standard library, no NOAA observations.
"""

import argparse
from copy import deepcopy
from itertools import product
import json
from pathlib import Path
from random import Random
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "benchmark"))
import archive_bounds as ab


def generate(rng, n):
    # One or two unknown files. The missing cells do not necessarily appear
    # consecutively. Some new cycles predate a previous forecast's arrival.
    k = 1 + n % 2
    tasks = dict(a=dict(loss="absolute", scale=3))
    if n % 4 != 0:
        tasks["b"] = dict(loss="squared", scale=7)
    gaps = set(rng.sample(range(4), k))
    files = {str(i): [i, None if i in gaps else rng.randint(i, 8)] for i in range(4)}
    ts = []
    for j in range(2 + n % 3):
        x = rng.randint(0, 4)
        entries = {}
        for f, (_, u) in files.items():
            if rng.random() < 0.72:
                v = rng.randint(-2, 1)
                entries[f] = [v, v + rng.randint(0, 2)] if u is None else v
        ts.append(
            dict(
                id=str(j),
                task=list(tasks)[j % len(tasks)],
                y=x,
                backup=rng.randint(-1, 4),
                early=rng.randint(0, 2),
                late=rng.randint(3, 5),
                at=6 + j,
                versions=entries,
            )
        )
    rng.shuffle(ts)
    return dict(tasks=tasks, files=files, targets=ts)


def contributions(doc, slots, task, release):
    # Literal brute force over each independent cell's integer contents.
    # Take the full set of summed errors for this task, before extracting extremes.
    possible = {0}
    for z in doc["targets"]:
        if z["task"] != task:
            continue
        chosen = []
        for t in [z["early"], z["late"]]:
            available = []
            for f in z["versions"]:
                d = doc["files"][f][1]
                ready = release[slots.index(f)] if d is None else d
                if ready is not None and ready <= t:
                    available.append(f)
            chosen.append(max(available, key=lambda f: doc["files"][f][0], default=None))
        values = set(chosen)

        def candidates(f):
            if f is None:
                return [z["backup"]]
            v = z["versions"][f]
            if isinstance(v, list):
                return range(v[0], v[1] + 1)
            return [v]

        allowed = [candidates(f) for f in values]
        power = 1 if doc["tasks"][task]["loss"] == "absolute" else 2
        subtotal = set()
        for assignment in product(*allowed):
            lookup = dict(zip(values, assignment))
            e = [abs(lookup[f] - z["y"]) ** power for f in chosen]
            subtotal.add(e[1] - e[0])
        possible = {p + s for p in possible for s in subtotal}
    return min(possible), max(possible)


def exhaustive(doc, relax):
    slots = [f for f, (t, v) in doc["files"].items() if v is None]
    p = len(slots)
    k = len(doc["tasks"])
    releases = list(product(*[[None] + list(range(doc["files"][f][0], 6)) for f in slots]))
    scores = [{q: contributions(doc, slots, t, q) for q in releases} for t in doc["tasks"]]
    signs = list(product((-1, 1), repeat=k))
    true = {s: [set() for _ in range(p + 1)] for s in signs}
    joint = product(releases, repeat=k) if relax else ((q,) * k for q in releases)
    n = 0
    for times in joint:
        n += 1
        cost = sum(any(u is not None for u in z) for z in zip(*times))
        possible = [d[t] for d, t in zip(scores, times)]
        for s in signs:
            point = tuple(a * e[int(a == 1)] for a, e in zip(s, possible))
            true[s][cost].add(point)
    observed = ab.solve(doc, p, relax)
    checked = 0
    for s, seq in true.items():
        all_points = set()
        for b, v in enumerate(seq):
            all_points.update(v)
            expected = {
                x
                for x in all_points
                if not any(y != x and all(a >= c for a, c in zip(y, x)) for y in all_points)
            }
            got = {t for t, _ in observed[s][b]}
            if got != expected:
                raise ValueError(f"Frontier mismatch {s} {b} {expected} {got}")
            for q in observed[s][b]:
                if min(q[0]) > 0:
                    proof = ab.certificate(doc, s, q, relax)
                    ab.verify(doc, proof)
                    checked += 1
    return n, len(signs) * (p + 1), checked


def invalid(doc):
    count = 0
    for keys, v in [
        (["tasks", "field", "scale"], 0),
        (["targets", 0, "y"], 0.5),
        (["targets", 0, "late"], 1),
        (["targets", 0, "at"], 3),
        (["targets", 1, "id"], "A"),
        (["files", "measured", 1], 1),
        (["targets", 0, "versions", "absent"], [5, 3]),
        (["targets", 1, "versions", "absent"], 3),
        (["targets", 0, "versions", "measured"], [1, 3]),
        (["files", "absent", 0], 2),
        (["tasks", "event", "loss"], "other"),
    ]:
        trial = deepcopy(doc)
        dest = trial
        for j in keys[:-1]:
            dest = dest[j]
        dest[keys[-1]] = v
        try:
            ab.validate(trial)
        except ValueError:
            count += 1
        else:
            raise ValueError("Accepted invalid case")
    return count


def main(out):
    example = ab.read(ROOT / "examples/archive-timing/example.json")
    rng = Random(72041)
    configs = points = proofs = 0
    for doc in [example] + [generate(rng, i) for i in range(256)]:
        for detail in (False, True):
            a, b, c = exhaustive(doc, detail)
            configs += a
            points += b
            proofs += c
    for mode in [False, True]:
        r = ab.summarize(example, 1, mode)
        item = next(v for v in r["comparisons"] if v["signs"] == [1, -1])
        if item["minimum"] != (1 if mode else None):
            raise ValueError("Clock relaxation")
    result = dict(
        status="passed",
        seed=72041,
        panels=257,
        configs=configs,
        compared_frontiers=points,
        positive_proofs=proofs,
        rejected=invalid(example),
    )
    with out.open("x", encoding="utf8", newline="\n") as f:
        json.dump(result, f, indent=2)
        f.write("\n")
    print(result)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("out", type=Path)
    main(p.parse_args().out)
