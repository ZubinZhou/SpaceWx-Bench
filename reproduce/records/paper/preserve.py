"""Which forecast values must a curator retain? Python 3.11, standard library."""

import argparse
from collections import defaultdict
import csv
from datetime import datetime
import hashlib
import io
import json
from pathlib import Path
import re
import sys


def check(v, why):
    if not v:
        raise ValueError(why)


def clock(value):
    check(re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ", value), "UTC time")
    datetime.strptime(value, "%Y-%m-%dT%H:%M:%SZ")
    return value


def ident(s):
    check(re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.:-]{0,95}", s), "ID")
    return s


def whole(v):
    check(type(v) is int and abs(v) < 10**13, "scaled integer")


def load(data, pin):
    """Accept only a pinned lossbook seal. Clocks on protected inputs were checked there."""
    check(hashlib.sha256(data).hexdigest() == pin, "ledger hash mismatch")
    book = json.loads(data)
    check(book["schema"] == "ordered-forecasts/1", "ledger version")
    ids = {ident(k): clock(t) for t, k in book["reached"]}
    check(len(ids) == len(book["reached"]), "duplicate release")
    used = set()
    uses = set()
    seen = set()
    known = {}
    check(book["scheduled"], "empty calendar")
    for r in book["scheduled"]:
        u = ident(r["use"])
        task = ident(r["task"])
        target = clock(r["target"])
        when = clock(r["cutoff"])
        key = task, target, when
        check(when < target and u not in uses and key not in seen, "schedule")
        uses.add(u)
        seen.add(key)
        whole(r["terminal"])
        whole(r["reference"])
        before = None
        for k, v in r["options"]:
            whole(v)
            check(k in ids and ids[k] <= when, "late or unknown release")
            check(not before or ids[k] < before, "repeated or unordered release")
            before = ids[k]
            check(known.setdefault((task, target, k), v) == v, "inconsistent forecast")
            used.add(k)
    check(used == set(ids), "release roster")
    return book


def plan(book, budget, keep=2):
    """Keep keys and option order, reference, terminal, and first keep offers per use.
    Find the union of still required input values, before any verification.
    """
    check(0 <= budget <= len(book["reached"]) and keep >= 0, "budget or saved depth")
    saved = set()
    needed = {}
    all_keys = set()
    for r in book["scheduled"]:
        for depth, (k, v) in enumerate(r["options"]):
            key = r["task"], r["target"], k
            all_keys.add(key)
            if depth < keep:
                saved.add(key)
            if depth <= budget:
                needed[key] = v
    absent = needed.keys() - saved
    sample = None
    for r in book["scheduled"]:
        for depth, (k, v) in enumerate(r["options"][: budget + 1]):
            if (r["task"], r["target"], k) in absent:
                case = dict(
                    use=r["use"],
                    missing_value=[r["task"], r["target"], k],
                    lost=[item[0] for item in r["options"][:depth]],
                )
                if sample is None or (len(case["lost"]), case["use"]) < (
                    len(sample["lost"]),
                    sample["use"],
                ):
                    sample = case
                break
    result = dict(
        uses=len(book["scheduled"]),
        releases=len(book["reached"]),
        budget=budget,
        saved_depth=keep,
        exposed_keys=len(all_keys),
        saved_keys=len(saved),
        needed_keys=len(needed),
        additional_keys=len(absent),
        can_restore_values=not absent,
        example=sample,
    )
    changes = [(*k, needed[k]) for k in sorted(absent)]
    return result, changes


def outcomes(raw):
    rows = csv.reader(io.StringIO(raw.decode("utf-8-sig"), newline=""), strict=True)
    check(next(rows, None) == ["task", "target", "verified", "actual"], "truth header")
    out = {}
    for task, target, when, s in rows:
        k = ident(task), clock(target)
        check(k not in out and target <= clock(when), "repeated or premature outcome")
        check(re.fullmatch(r"-?(0|[1-9]\d{0,12})", s), "scaled outcome")
        out[k] = int(s)
    return out


def compare(a, b, budget, truth):
    """Compare total absolute-error gains for every named set of up to budget losses.
    The order, protected fields, release universe and schedule must agree.
    """
    check(a["reached"] == b["reached"], "release mismatch")
    check(0 <= budget <= len(a["reached"]), "budget")
    scores = []
    inc = defaultdict(int)
    for x, y in zip(a["scheduled"], b["scheduled"], strict=True):
        for k in ("use", "task", "target", "cutoff", "reference", "terminal"):
            check(x[k] == y[k], "changed calendar or protected field")
        check(
            [j[0] for j in x["options"]] == [j[0] for j in y["options"]],
            "changed order",
        )
        t = x["task"], x["target"]
        if t not in truth:
            continue
        v = truth[t]
        ref = abs(x["reference"] - v)
        scores.append((x, y, ref, v))
        past = None
        prefix = []
        for (key, xx), (_, yy) in zip(
            x["options"] + [[None, x["terminal"]]],
            y["options"] + [[None, y["terminal"]]],
            strict=True,
        ):
            gap = abs(yy - v) - abs(xx - v)
            inc[tuple(prefix)] += gap - (past if past is not None else 0)
            if key is None or len(prefix) == budget:
                break
            prefix.append(key)
            past = gap
    check(scores, "no verification")
    first = min(
        (s for s, g in inc.items() if g), key=lambda s: (len(s), s), default=None
    )
    result = dict(
        budget=budget,
        verified=len(scores),
        same_gains=first is None,
        different_terms=sum(v != 0 for v in inc.values()),
        witness=None,
    )
    if first is not None:
        gone = set(first)

        def gain(r, ref, v):
            pred = next((f for k, f in r["options"] if k not in gone), r["terminal"])
            return ref - abs(pred - v)

        g = sum(gain(x, ref, v) for x, _, ref, v in scores)
        h = sum(gain(y, ref, v) for _, y, ref, v in scores)
        check(g - h == inc[first], "witness check")
        result["witness"] = dict(lost=first, first_total_gain=g, second_total_gain=h)
    return result


def main():
    p = argparse.ArgumentParser(description=__doc__)
    cmds = p.add_subparsers(dest="op", required=True)
    c = cmds.add_parser(
        "plan", help="before scoring, find which released values need to be kept"
    )
    c.add_argument(
        "--keep",
        type=int,
        default=2,
        help="number of newest exposed options already saved per use",
    )
    c.add_argument(
        "--add",
        type=Path,
        help="write the additional (task,target,release) values to a new CSV",
    )
    d = cmds.add_parser(
        "compare", help="after scoring, compare two versions on one fixed calendar"
    )
    for cmd in (c, d):
        cmd.add_argument("ledger", type=Path)
        cmd.add_argument("pin", help="SHA-256 of the sealed ledger")
        cmd.add_argument("--budget", type=int, required=True)
    d.add_argument("other", type=Path)
    d.add_argument("other_pin")
    d.add_argument("truth", type=Path)
    args = p.parse_args()
    try:
        book = load(args.ledger.read_bytes(), args.pin)
        if args.op == "plan":
            answer, extra = plan(book, args.budget, args.keep)
            if args.add:
                with args.add.open("x", encoding="utf8", newline="") as f:
                    w = csv.writer(f, lineterminator="\n")
                    w.writerow(["task", "target", "release", "forecast"])
                    w.writerows(extra)
        else:
            alt = load(args.other.read_bytes(), args.other_pin)
            raw = args.truth.read_bytes()
            answer = compare(book, alt, args.budget, outcomes(raw))
            answer.update(
                other_pin=args.other_pin, truth_sha256=hashlib.sha256(raw).hexdigest()
            )
        answer.update(pin=args.pin)
        sys.stdout.buffer.write(
            (json.dumps(answer, indent=2, sort_keys=True) + "\n").encode()
        )
    except (
        ValueError,
        TypeError,
        OSError,
        KeyError,
        IndexError,
        csv.Error,
        OverflowError,
    ) as exc:
        p.error(str(exc))


if __name__ == "__main__":
    main()
