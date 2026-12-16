"""Audit a user's dated forecasts. Build a ledger before reading any outcomes."""

from __future__ import annotations

import argparse
from collections import defaultdict
import csv
from datetime import datetime
import hashlib
import io
import itertools
import json
from pathlib import Path
import re
import sys

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parent))
from outages import (
    compile_choices,
    query,
    interval_rows,
    solve,
    additive,
    direct_damage,
)

SCHEMA = "ordered-forecasts/1"
SCHEDULE = "use,task,cutoff,target,reference,reference_at,reserve,reserve_at"
RELEASES = "release,issued,at_risk,task,target,forecast"
OUTCOMES = "task,target,verified,actual"


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def digest(b):
    return hashlib.sha256(b).hexdigest()


def jsonbytes(obj):
    return (
        json.dumps(obj, sort_keys=True, ensure_ascii=False, indent=2, allow_nan=False)
        + "\n"
    ).encode()


def rows(b, header):
    raw = csv.reader(io.StringIO(b.decode("utf-8-sig"), newline=""), strict=True)
    names = header.split(",")
    require(next(raw, None) == names, "expected header " + header)
    for i, line in enumerate(raw, 2):
        require(
            len(line) == len(names) and all(x.strip() == x and x for x in line),
            f"malformed fields on line {i}",
        )
        yield dict(zip(names, line, strict=True))


def ident(s):
    require(re.fullmatch("[A-Za-z0-9][A-Za-z0-9_.:-]{0,95}", s), "invalid identifier")
    return s


def integer(s):
    require(re.fullmatch(r"-?(0|[1-9][0-9]{0,12})", s), "supply scaled integer values")
    return int(s)


def utc(s):
    require(
        re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z", s),
        "UTC timestamp",
    )
    datetime.strptime(s, "%Y-%m-%dT%H:%M:%SZ")
    return s


def seal(schedule: bytes, releases: bytes):
    """Join by target and known publication time. No outcome argument."""
    batches = {}
    series = defaultdict(dict)
    for r in rows(releases, RELEASES):
        issue = ident(r["release"])
        t = utc(r["issued"])
        target = utc(r["target"])
        risk = r["at_risk"]
        require(risk in ("0", "1") and t < target, "invalid risk flag or non-forecast")
        info = (t, risk == "1")
        require(
            batches.setdefault(issue, info) == info,
            "mixed times or risk within release",
        )
        key = ident(r["task"]), target
        require(
            t not in series[key], "duplicate or ambiguous issue time for one target"
        )
        series[key][t] = (issue, integer(r["forecast"]))
    tasks = []
    keys = set()
    ids = set()
    reached = set()
    for r in rows(schedule, SCHEDULE):
        use = ident(r["use"])
        cutoff = utc(r["cutoff"])
        key = ident(r["task"]), utc(r["target"])
        require(use not in ids and (key, cutoff) not in keys, "duplicate scheduled use")
        ids.add(use)
        keys.add((key, cutoff))
        require(
            utc(r["reference_at"]) <= cutoff < key[1]
            and utc(r["reserve_at"]) <= cutoff,
            "as-of violation",
        )
        options = []
        terminal = integer(r["reserve"])
        for when, (k, v) in sorted(series.get(key, {}).items(), reverse=True):
            if when > cutoff:
                continue
            if not batches[k][1]:
                terminal = v
                break
            options.append([k, v])
            reached.add(k)
        tasks.append(
            dict(
                use=use,
                task=key[0],
                target=key[1],
                cutoff=cutoff,
                reference=integer(r["reference"]),
                terminal=terminal,
                options=options,
            )
        )
    require(tasks, "empty schedule")
    issued = sorted(
        [[t, k] for k, (t, risk) in batches.items() if risk and k in reached]
    )
    return dict(
        schema=SCHEMA,
        schedule_sha256=digest(schedule),
        releases_sha256=digest(releases),
        reached=issued,
        scheduled=tasks,
        unreached_at_risk=sum(v[1] for v in batches.values()) - len(issued),
    )


def curve(keys, coeff, limit):
    """Fast interval case. Refuse unsupported large non-interval cases."""
    n = len(keys)
    if n == 0:
        return "constant", [0], lambda k: []
    selected = None
    if n <= 14:
        engine = "subsets"
        values = [0]
        hits = [[]]
        for i in range(1, limit + 1):
            row = values[-1]
            best = hits[-1]
            for s in itertools.combinations(keys, i):
                val = query((0, coeff), s)
                if val > row:
                    best = list(s)
                    row = val
            hits.append(best)
            values.append(row)
        selected = hits.__getitem__
    else:
        mult = interval_rows(keys, coeff)
        env = solve(mult, limit, True)
        engine = "interval"
        values = list(env.damage)

        def selected(k):
            hit = env.witness(k)
            require(direct_damage(mult, hit) == values[k], "invalid witness")
            return [keys[i] for i in hit]

    return engine, values, selected


def assess(book: bytes, pin: str, truth: bytes, lost=(), budget=None):
    require(digest(book) == pin, "candidate hash mismatch")
    contents = json.loads(book)
    require(contents.get("schema") == SCHEMA, "ledger schema")
    labels = {}
    for r in rows(truth, OUTCOMES):
        k = ident(r["task"]), utc(r["target"])
        require(
            k not in labels and k[1] <= utc(r["verified"]),
            "duplicate or premature verification",
        )
        labels[k] = integer(r["actual"])
    ids = [z[1] for z in contents["reached"]]
    require(
        set(lost) <= set(ids) and len(set(lost)) == len(lost),
        "unknown or repeated release",
    )
    n = len(ids)
    rules = []
    base = missing = radius = empty = 0
    schedule = contents["scheduled"]

    def scenario(mask):
        gone = set(mask)
        cost = 0
        for options, terminal, w in rules:
            cost += next((v for key, v in options if key not in gone), terminal) * w
        return cost

    for r in schedule:
        t = (r["task"], r["target"])
        empty += not r["options"]
        ref = r["reference"]
        if t not in labels:
            missing += 1
            radius += max(
                [abs(r["terminal"] - ref), *[abs(v - ref) for _, v in r["options"]]]
            )
            continue
        y = labels[t]
        options = [(key, abs(value - y)) for key, value in r["options"]]
        rules.append((options, abs(r["terminal"] - y), 1))
        base += abs(ref - y)
    require(rules, "no verified uses")
    model = compile_choices(rules)
    cost = query(model, lost)
    require(cost == scenario(lost), "labelled replay")
    result = dict(
        scheduled=len(schedule),
        verified=len(rules),
        no_changeable_offer=empty,
        scored_release_roster=n,
        missing=missing,
        missing_radius=radius,
        unrepresented_at_risk=contents["unreached_at_risk"],
        pin=pin,
        truth_sha256=digest(truth),
        reference_loss=base,
        default_loss=model[0],
        default_gain=base - model[0],
        removed=list(lost),
        gain=base - cost,
        all_scheduled_gain_interval=[base - cost - radius, base - cost + radius],
        interactions_by_order={
            str(j): sum(len(a) == j for a in model[1])
            for j in sorted({len(a) for a in model[1]})
        },
    )
    if budget is not None:
        require(type(budget) is int and 0 <= budget <= n, "budget outside roster")
        singles = additive(model[1].get(frozenset([key]), 0) for key in ids)
        engine, damage, select = curve(ids, model[1], budget)
        gains = [base - model[0] - a for a in damage]
        first = next((k for k, g in enumerate(gains) if g <= 0), None)
        k = budget if first is None else first
        witness = select(k)
        require(
            len(witness) <= k and base - scenario(witness) == gains[k],
            "scenario verification",
        )
        result.update(
            engine=engine,
            first_nonpositive_within_budget=first,
            worst_gains=gains,
            using_only_singles=[base - model[0] - v for v in singles[: budget + 1]],
            witness_budget=k,
            witness=witness,
            witness_gain=gains[k],
        )
    return result


def main():
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest="mode", required=True)
    a = sub.add_parser("seal", help="write a candidate ledger without outcomes")
    a.add_argument("schedule", type=Path)
    a.add_argument("releases", type=Path)
    a.add_argument("ledger", type=Path)
    b = sub.add_parser(
        "score", help="read verification only after checking the pinned ledger"
    )
    b.add_argument("ledger", type=Path)
    b.add_argument("pin")
    b.add_argument("truth", type=Path)
    b.add_argument("--lost", action="append", default=[])
    b.add_argument("--budget", type=int)
    try:
        o = p.parse_args()
        if o.mode == "seal":
            data = jsonbytes(seal(o.schedule.read_bytes(), o.releases.read_bytes()))
            with o.ledger.open("xb") as fp:
                fp.write(data)
            print(digest(data))
        else:
            data = o.ledger.read_bytes()
            require(digest(data) == o.pin, "candidate hash mismatch")
            sys.stdout.buffer.write(
                jsonbytes(assess(data, o.pin, o.truth.read_bytes(), o.lost, o.budget))
            )
    except (
        OSError,
        ValueError,
        csv.Error,
        KeyError,
        TypeError,
        ImportError,
        OverflowError,
    ) as err:
        p.error(str(err))


if __name__ == "__main__":
    main()
