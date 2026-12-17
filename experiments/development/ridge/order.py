"""Exact full-order and large-margin checks. Use Python 3.11, NumPy and a C++17 compiler."""

import argparse
import itertools
import os
import shutil
import subprocess
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import verify as entry
from entrant import PANELS
from common import HERE, need, np, read, write, load, sha
from compile_scores import compiled
from metrics import panel, outcomes, cutoff, scores, alert_fields, runs
from scan import execute, expand
from seventh import add
from small import toy

ROOT = Path(__file__).resolve().parent
CUTS = (0, 0.1, 0.25)


def build(a):
    cc = a.cxx or next((r for r in ("g++", "clang++", "cl") if shutil.which(r)), None)
    need(cc is not None, "supply a C++17 compiler")
    src = ROOT / "order.cpp"
    exe = (a.out / ("order.exe" if os.name == "nt" else "order")).resolve()
    args = (
        ["/nologo", "/O2", "/std:c++17", "/EHsc", "/Fe:" + str(exe), src]
        if Path(cc).stem.lower() == "cl"
        else ["-O3", "-std=c++17", src, "-o", exe]
    )
    subprocess.run([cc, *args], check=True, cwd=a.out)
    return exe


def direct(d, q, mask):
    b, den, v = scores(d, mask)
    z = alert_fields(d, v, q, combined=True)
    order = np.sign(b[:, None] - b[None, :])
    return order, b, den, np.stack((z.miss[0], z.alarms[0], z.hours[0] // 3), axis=1)


def replay(d, q, raw):
    base, b0, den, y = direct(d, q, [])
    old = int(b0.argmin())
    cache = {}

    def check(code):
        if code not in cache:
            idx = expand(code)
            need(len(idx) <= d.cap and runs(d, set(idx)) <= 2, "list")
            cache[code] = direct(d, q, idx)
        return cache[code]

    fixed = []
    switch = []
    for r in raw:
        need(None not in r and None not in r.values(), "raw fields")
        j = int(r["model"])
        if r["kind"] == "switch":
            z = dict(
                delta=CUTS[j],
                **{
                    k: int(r[k])
                    for k in ["lists", "fewer", "more", "prior_better", "winner_better"]
                },
            )
            for m, label in enumerate(["miss", "starts", "bins"]):
                for key in ["min_" + label, "max_" + label]:
                    code = r[key + "_id"]
                    z[key] = r[key]
                    z[key + "_id"] = code
                    if not code:
                        need(not z["lists"], "no switches")
                        continue
                    order, b, den, t = check(code)
                    winner = int(b.argmin())
                    need(
                        winner != old
                        and (sorted(b)[1] - b[winner]) / den > CUTS[j]
                        and t[winner, m] - t[old, m] == int(r[key]),
                        "winning margin and metrics",
                    )
            switch.append(z)
        else:
            maxid = r["max_miss_id"]
            z = dict(
                criterion=r["kind"],
                model=d.models[j],
                leader=d.models[old],
                lists=int(r["lists"]),
                fewer=int(r["fewer"]),
                max_loss=int(r["max_miss"]),
                first_one=int(r["first_one"]),
                first_two=int(r["first_two"]),
            )
            for code in [maxid, r["one_id"], r["two_id"]]:
                ord1, b, den, t = check(code)
                need(np.array_equal(base, ord1), "order")
                if r["kind"] == "burden":
                    need((t[j, 1:] >= y[j, 1:]).all(), "false burden")
            for i, k in enumerate(["one", "two"], 1):
                code = r[k + "_id"]
                if z["first_" + k] >= 0:
                    need(
                        check(code)[-1][j, 0] - y[j, 0] >= i
                        and len(expand(code)) == z["first_" + k],
                        "shortest",
                    )
                z[k + "_ids"] = " ".join(map(str, expand(code)))
            t = check(maxid)[-1]
            nevents = alert_fields(d, d.p[:, 0], q, combined=True).n
            need(t[j, 0] - y[j, 0] == z["max_loss"], "gap")
            z.update(
                events=nevents,
                original=int(nevents - y[j, 0]),
                minimum=int(nevents - t[j, 0]),
                starts0=int(y[j, 1]),
                starts1=int(t[j, 1]),
                hours0=3 * int(y[j, 2]),
                hours1=3 * int(t[j, 2]),
                worst_ids=" ".join(map(str, expand(maxid))),
            )
            fixed.append(z)
    return fixed, switch


def small(a, seed):
    d = toy(np.random.default_rng(7821 + seed), seed)
    q = np.full((2, d.m), 0.42)
    c = compiled(d, q, combined=True)
    raw, _ = execute(c, d, a.exe, a.out / "toys", str(seed))
    fixed, changes = replay(d, q, raw)
    o0, b0, den, m0 = direct(d, q, [])
    old = int(b0.argmin())
    vals = []
    for k in range(d.cap + 1):
        for mask in itertools.combinations(range(d.n), k):
            if runs(d, set(mask)) > 2:
                continue
            o, b, den, m = direct(d, q, mask)
            win = int(b.argmin())
            gap = (sorted(b)[1] - b[win]) / den if win != old else 0
            vals.append((k, np.array_equal(o0, o), m - m0, gap, m[win] - m[old]))
    for r in fixed:
        i = d.models.index(r["model"])
        pairs = [
            (k, v[i, 0])
            for k, same, v, g, u in vals
            if same and (r["criterion"] == "order" or (v[i, 1:] >= 0).all())
        ]
        need(
            len(pairs) == r["lists"]
            and sum(x > 0 for k, x in pairs) == r["fewer"]
            and max(x for k, x in pairs) == r["max_loss"],
            "direct order counts",
        )
        for n, label in [(1, "one"), (2, "two")]:
            need(
                min((k for k, x in pairs if x >= n), default=-1) == r["first_" + label],
                "direct shortest",
            )
    for r in changes:
        ds = [u for k, s, v, g, u in vals if g > r["delta"]]
        need(
            len(ds) == r["lists"]
            and sum(x[0] > 0 for x in ds) == r["fewer"]
            and sum(x[0] < 0 for x in ds) == r["more"]
            and sum((x >= 0).all() and (x > 0).any() for x in ds) == r["prior_better"]
            and sum((x <= 0).all() and (x < 0).any() for x in ds) == r["winner_better"],
            "switch counts",
        )
        if ds:
            for i, label in enumerate(["miss", "starts", "bins"]):
                need(
                    int(r["min_" + label]) == min(x[i] for x in ds)
                    and int(r["max_" + label]) == max(x[i] for x in ds),
                    "direct extremes",
                )
    return len(vals)


def job(a, task):
    tag, d, q = task
    c = compiled(d, q, combined=True)
    raw, _ = execute(c, d, a.exe, a.out / "raw", tag + "_" + d.name)
    fixed, changes = replay(d, q, raw)
    if tag in ["six", "frequency"]:
        baseline = read(
            HERE / "results" / ("front.csv" if tag == "six" else "seventh.csv")
        )
    else:
        baseline = [r for r in read(ROOT / "results/front.csv") if r["test"] == tag]
    roster = [
        r
        for r in baseline
        if r["panel"] == d.name
        and int(r["roster"]) == d.m
        and r["clock_rule"] == "strict"
        and r["score"] == "brier"
    ]
    need(len(roster) == d.m, "matched result")
    leader = min(roster, key=lambda r: float(r["nominal"]))["model"]
    for k, field in enumerate(["wins", "gt10", "gt25"]):
        need(
            sum(int(r[field]) for r in roster if r["model"] != leader)
            == changes[k]["lists"],
            "margin counts",
        )
    print(tag, d.name, "done", flush=True)
    return [
        [dict(test=tag, panel=d.name, **r) for r in table] for table in [fixed, changes]
    ]


def tasks(a):
    v = load(HERE / "results/seal.json")["fixed"]["thresholds"]["5"]
    cases = []
    for tag in ["six", "frequency", "logit", "ridge", "both"]:
        if tag in ("six", "frequency"):
            panels = [panel(entry.BANK, k) for k in PANELS]
            if tag == "frequency":
                for d in panels:
                    add(d)
                    d.models[-1] = "frequency"
        else:
            m = "logit" if tag == "both" else tag
            panels, pin = entry.issue(a.out / (m + ".csv"))
            need(pin == entry.PINS[m], "entry")
            for d in panels:
                d.models[-1] = m
                if tag == "both":
                    h = add(panel(entry.BANK, d.name))
                    d.p = np.concatenate((d.p, h.p[:, :, -1:]), 2)
                    d.m += 1
                    d.models.append("frequency")
        q = cutoff(outcomes(panels[0]))
        need(np.array_equal(q[:, :6], v), "fixed threshold")
        for d in panels[1:]:
            cases.append((tag, outcomes(d), q))
    return cases


def main(a):
    start = time.perf_counter()
    a.out.mkdir(parents=True, exist_ok=False)
    a.exe = build(a)
    with ThreadPoolExecutor(a.jobs) as pool:
        checks = list(pool.map(lambda x: small(a, x), range(40)))
        print("Small calendars and lists", len(checks), sum(checks), flush=True)
        if a.small:
            return
        entry.rebuild(a.out)
        results = list(pool.map(lambda j: job(a, j), tasks(a)))
    for name, tables in zip(["order", "large"], zip(*results)):
        file = a.out / (name + ".csv")
        write(file, (r for t in tables for r in t))
        ref = ROOT / "results" / file.name
        if ref.exists():
            need(sha(file) == sha(ref), "check " + name)
        print(name, sha(file))
    print("Elapsed", round(time.perf_counter() - start, 2), "s")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--jobs", type=int, choices=[1, 2, 3], default=1)
    p.add_argument("--cxx")
    p.add_argument("--small", action="store_true")
    main(p.parse_args())
