"""Regression tests on public artifacts, including independent direct enumeration."""

import argparse, tempfile, itertools
from pathlib import Path
from types import SimpleNamespace
from comparison import (
    BANK,
    BASE,
    Calendar,
    MODELS,
    Study,
    panel,
    fit,
    outcomes,
    public,
    need,
    np,
    write,
)
from common import read, load
from entrant import issue, query_id, schedule
from flare import source, Daily, thresholds, NAMES, queries, attach, day_links, options
from screen import calendar_lists
from calendar_test import Problem


def kp(folder, policy):
    def csv(m):
        for name in schedule(policy):
            d = panel(BANK, name)
            for i, j in zip(*np.nonzero(d.ids >= 0)):
                yield dict(id=query_id(name, d, i, j), p=d.p[i, j, m])

    p = folder / "a.csv"
    b = folder / "b.csv"
    write(p, list(csv(0))[::-1])
    write(b, [dict(id=r["id"], p=0.0) for r in csv(1)])

    def run(l, r, label):
        dest = folder / label
        args = SimpleNamespace(
            policy=policy,
            predictions=l,
            against=r,
            compare="linear",
            service="residual",
            rate=5,
            out=dest,
        )
        public(args, issue, schedule)
        return {(v["model"], v["panel"]): v for v in read(dest / "scores.csv")}, read(
            dest / "paired.csv"
        )

    original, _ = run(None, None, "original")
    a, diff = run(p, b, "forward")
    x, other = run(b, p, "reverse")
    for k, v in original.items():
        need(a[k] == x[k] == v, "changed built-in score")
    for d in schedule(policy)[1:]:
        need(dict(a["entry", d], model="linear") == original["linear", d], "duplicate")
        need(dict(x["other", d], model="entry") == a["entry", d], "permutation")
        need(dict(x["entry", d], model="other") == a["other", d], "constant entry")
    for u, v in zip(diff, other, strict=True):
        for key in ["hits", "false"]:
            for lo, hi in [("min", "max"), ("max", "min")]:
                need(int(u[key + "_" + lo]) == -int(v[key + "_" + hi]), "paired sign")
    print("Public scores unchanged", policy)


def days(path):
    data = source()
    rows = [dict(id=r["id"], p=p[0]) for r, p in queries(data)]
    write(path, rows[::-1])
    attach(data, path)
    v = data["panels"]["val"]
    q = thresholds(v, 5, 5)
    for year in ["2025", "2026"]:
        panel_days = data["panels"][year]
        d = Daily(year, panel_days, NAMES + ["entry"], q)
        r = d.summary()
        need(r[0] == dict(r[-1], model="latest"), "D5 round trip")
        for a in ["hits", "false"]:
            need(d.obj["entry"][a].terms == d.obj["latest"][a].terms, "D5 all lists")
        # Independently walk every singleton through all linked days.
        index = {f: i for i, f in enumerate(d.calendar.files)}
        for name in NAMES:
            for key in ["hits", "false"]:
                before = d.base[name][key]
                changes = np.zeros(d.calendar.n, dtype=int)
                j = NAMES.index(name)
                for day in panel_days.values():
                    if day["y"] != int(key == "hits"):
                        continue
                    intact = int((options(day, [], 5)[:, j] > q[j]).any())
                    for _, f in day_links(day):
                        changes[index[f]] += (
                            int((options(day, [f], 5)[:, j] > q[j]).any()) - intact
                        )
                need(np.array_equal(changes, -np.array(d.obj[name][key].singles())), "D5 singles")
    print("D5 round trip and singleton replays", len(rows))


def toy():
    from dependence import legal
    from datetime import datetime, timedelta

    origin = datetime(2024, 1, 1)
    slots = [(origin + timedelta(hours=12 * (i + (i >= 4)))).isoformat() + "Z" for i in range(9)]
    cal = Calendar(list(zip(slots, map(str, range(9)))))
    cal.cap = 4
    p = Problem(cal.files, 8, {(0, 1): 2, (2, 3, 4): 4, (1, 4): -2, (5,): 1, (6, 8): 3})
    masks = []
    for k in range(1, 5):
        ref = {v for v in itertools.combinations(range(9), k) if legal(cal, v)}
        gen = calendar_lists(cal, k)
        need(len(gen) == len(ref) and set(map(tuple, gen)) == ref, "lists or breaks")
        masks.extend(ref)
    values = [p.value(v) for v in masks + [()]]
    need(
        [cal.optimum(p, high)[0] for high in (False, True)] == [min(values), max(values)],
        "small extrema",
    )


if __name__ == "__main__":
    toy()
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        for key in ["fixed", "rolling"]:
            (root / key).mkdir()
            kp(root / key, key)
        days(root / "flare.csv")
    print("Public regression checks passed")
