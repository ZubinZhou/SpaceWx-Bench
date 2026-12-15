"""Reproduce the late-history check with two implementations and no network.

CPython 3.11 standard library. The two input paths are the untouched public
transfer and tables ZIPs. See PLAN.md, README.md and the provider notices.
"""

import csv
import io
import json
import sqlite3
import sys
from argparse import ArgumentParser
from collections import defaultdict
from datetime import date, timedelta
from hashlib import sha256
from itertools import groupby
from pathlib import Path
from unittest.mock import patch
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
PANELS = {
    "N96": ("1996-01-01", "2012-12-31"),
    "B01": ("2001-06-01", "2012-12-31"),
    "B13": ("2013-01-01", "2026-09-30"),
    "N15": ("2015-01-01", "2022-12-29"),
    "N24": ("2024-01-01", "2026-09-30"),
}
SEALED = {
    "N96": "expire",
    "B01": "expire",
    "B13": "expire",
    "N15": "asof",
    "N24": "asof",
    "split": "asof",
}
RULES = ("expire", "asof")
PAIRS = (("N96", "B01"), ("N15", "B13"), ("N24", "B13"))
ONE = timedelta(days=1)
PUBLIC = "7bf9ef6263d9b26c83a1bbad9423673c5539b22b2e1849d261b309790db2c5d0"
TABLES = "0a4ceb6ed23f88101f349389311463c3ac569cdd1ca2afbae322675d63ef2e0a"
LOCK = "e4ac6643d6e86a845b953170de679c688cd09d54af5d6cf3826179cf205df0ac"
COLS = "day target step deadline active observation forecast history prior backup x raw mid trend capped direction".split()


def need(ok, why):
    if not ok:
        raise ValueError(why)


def sha(raw):
    return sha256(raw).hexdigest()


def data(blob):
    return list(csv.DictReader(io.StringIO(blob.decode("utf8"))))


def table(rows):
    rows = list(rows)
    out = io.StringIO()
    w = csv.DictWriter(out, list(rows[0]), lineterminator="\n")
    w.writeheader()
    w.writerows(rows)
    return out.getvalue().encode()


def encoded(x):
    return (
        json.dumps(x, sort_keys=True, ensure_ascii=True, indent=2, allow_nan=False)
        + "\n"
    ).encode()


def unique(options, split=False):
    if not options:
        return None

    def rank(r):
        if split:
            return (r["stamp"], r["second"])
        return max(r["stamp"], r["second"])

    best = max(rank(r) for r in options)
    tied = [r for r in options if rank(r) == best]
    vals = {tuple(r[k] for k in ("x", "f1", "f2", "f3")) for r in tied}
    need(len(vals) == 1, "conflicting messages at last timestamp")
    return min(tied, key=lambda r: r["key"])


def index_events(blob):
    col = defaultdict(list)
    for r in data(blob):
        if r["status"] != "ready":
            continue
        ch = r["group"]
        d = r["day"]
        if ch == "N24" and r["stamp"] < d + "T20:00:00Z":
            continue
        if ch in ("DAYPRE", "3HRCON"):
            need(d == r["stamp"][:10] == r["second"][:10], "split-day alignment")
        col[ch, d].append(r)
    return col


def access(index, ch, when, deadline):
    stamp = str(when)
    need(stamp <= deadline[:10], "future issue")
    options = [
        r
        for r in index.get((ch, stamp), [])
        if max(r["stamp"], r["second"]) <= deadline
    ]
    return unique(options, ch in ("DAYPRE", "3HRCON"))


def produce(panel, rule, index):
    """Reconstruct exactly the six sealed CSVs and six policy counterparts."""
    main = panel if panel != "split" else "N24"
    belgian = main.startswith("B")
    ch = "B" if belgian else main
    clock = "T13:00:00Z" if belgian else "T23:00:00Z"
    lo, hi = map(date.fromisoformat, PANELS[main])
    first = lo - (3 - int(belgian)) * ONE
    for j in range((hi - first).days + 1):
        day = first + j * ONE
        deadline = str(day) + clock

        def get_prior(i):
            prior = day - i * ONE
            limit = deadline if rule == "asof" else str(prior) + clock
            return access(index, ch, prior, limit)

        past = [get_prior(i) for i in range(1, 8)]
        backup = next((int(r["x"]) for r in past if r), 100)
        if panel == "split":
            obs = access(index, "3HRCON", day, deadline)
            forecast = access(index, "DAYPRE", day, deadline)
        else:
            obs = forecast = access(index, ch, day, deadline)
        for n in (1, 2, 3):
            target = day + (n - int(belgian)) * ONE
            if not lo <= target <= hi:
                continue
            h = past[n - 1]
            active = int(bool(obs and forecast))
            x = int(obs["x"]) if active else backup
            f = int(forecast["f" + str(n)]) if active else backup
            previous = int(h["x"]) if h else None
            dx = (x - previous) if h and active else 0
            move = f - x
            if not move or not dx:
                change = x + f
            elif (dx > 0) == (move > 0):
                change = 2 * f
            else:
                change = 2 * x
            yield dict(
                zip(
                    COLS,
                    [
                        str(day),
                        str(target),
                        n,
                        deadline,
                        active,
                        obs["key"] if obs else "",
                        forecast["key"] if forecast else "",
                        h["key"] if h else "",
                        previous if h else "",
                        backup,
                        2 * x,
                        2 * f,
                        x + f,
                        2 * x + dx,
                        2 * x + max(-3, min(3, move)),
                        change,
                    ],
                    strict=True,
                )
            )


def issued(events, db, seals):
    index = index_events(events)
    db.execute(
        "create table event(ch text,d text,id text,t1 text,t2 text,x int,f1 int,f2 int,f3 int)"
    )
    db.executemany(
        "insert into event values(?,?,?,?,?,?,?,?,?)",
        (
            [
                r[k]
                for k in (
                    "group",
                    "day",
                    "key",
                    "stamp",
                    "second",
                    "x",
                    "f1",
                    "f2",
                    "f3",
                )
            ]
            for r in reversed(data(events))
            if r["status"] == "ready"
        ),
    )
    db.executescript((HERE / "issue.sql").read_text("utf8"))
    estimates = {}
    hashes = {}
    for panel, original in SEALED.items():
        for rule in RULES:
            rows = sorted(
                produce(panel, rule, index), key=lambda r: (r["target"], r["step"])
            )
            checks = db.execute(
                """select d,u,n,cutoff,active,obs,msg,former,prior,backup,base2,f2,upd2
                    from issued where rule=? and p=? order by u,n""",
                (rule, panel),
            )
            for r, other in zip(rows, checks, strict=True):
                need(
                    tuple(r[k] for k in COLS[:12] + ["direction"]) == tuple(other),
                    f"SQL forecast {panel} {rule} {r['day']} {r['step']}",
                )
            h = sha(table(rows))
            if original == rule:
                name = "last-both.csv" if panel == "split" else panel + "-base.csv"
                need(h == seals[name], "sealed issuance " + panel)
            hashes[panel + "_" + rule] = h
            estimates[panel, rule] = rows
    return estimates, hashes


def erase(benefits):
    left = sum(benefits)
    if left <= 0:
        return 0
    for i, x in enumerate(sorted(benefits, reverse=True), 1):
        left -= x
        if left <= 0:
            return i
    raise ValueError("impossible positive remainder")


def columns(groups):
    return [
        sum(a)
        for files in groups.values()
        for a in zip(*(sorted(x) for x in zip(*files, strict=True)), strict=True)
    ]


def counts(triples):
    sums = []
    by_month = defaultdict(list)
    by_reading = defaultdict(list)
    for d, _, x, g in triples:
        sums.append(sum(g))
        by_month[d[:7]].append(g)
        by_reading[d[:7], x].append(g)
    a, b, c = map(erase, (sums, columns(by_month), columns(by_reading)))
    need(a >= c >= b, "nested erasing counts")
    return dict(
        files=len(triples),
        total2=sum(sums),
        file=a,
        month=b,
        refined=c,
        result="separated" if a > b else "tie" if a else "nonpositive",
    )


def score(rows, y):
    return [
        None
        if y[r["target"]] is None
        else abs(2 * y[r["target"]] - r["x"]) - abs(2 * y[r["target"]] - r["direction"])
        for r in rows
    ]


def triples(rows, gains):
    eligible = [
        (r, g)
        for r, g in zip(rows, gains, strict=True)
        if r["active"] and g is not None
    ]
    records = []
    for d, members in groupby(
        sorted(eligible, key=lambda it: (it[0]["day"], it[0]["step"])),
        key=lambda it: it[0]["day"],
    ):
        sub = list(members)
        if len(sub) != 3:
            continue
        need(
            len({(r["observation"], r["forecast"], r["x"]) for r, _ in sub}) == 1,
            "same current file",
        )
        dates = tuple(row["target"] for row, _ in sub)
        records.append((d, dates, sub[0][0]["x"], tuple(g for _, g in sub)))
    return records


def summarize(estimates, outcomes):
    result = {}
    complete = {}
    totals = {}
    pairs = {}
    changes = {}
    for panel in SEALED:
        early = estimates[panel, "expire"]
        later = estimates[panel, "asof"]
        common = COLS[:7]
        change = dict(
            changed_history=0,
            changed_prior=0,
            changed_backup=0,
            changed_fallback=0,
            changed_active=0,
            changed_direction=0,
        )
        for a, b in zip(early, later, strict=True):
            need(all(a[k] == b[k] for k in common), "current records changed")
            change["changed_history"] += a["history"] != b["history"]
            change["changed_prior"] += a["prior"] != b["prior"]
            change["changed_backup"] += a["backup"] != b["backup"]
            change["changed_fallback"] += not a["active"] and a["x"] != b["x"]
            change["changed_active"] += a["active"] and a["direction"] != b["direction"]
            change["changed_direction"] += a["direction"] != b["direction"]
        changes[panel] = change
        for rule in RULES:
            k = panel, rule
            rows = estimates[k]
            gains = score(rows, outcomes)
            pairs[k] = gains
            total = sum(g for g in gains if g is not None)
            n = len(gains) - gains.count(None)
            totals[k] = dict(
                scheduled=len(gains),
                scored=n,
                active=sum(r["active"] for r in rows),
                gain2=total,
                gain=f"{total / (2 * n):.8f}",
            )
            if panel == "split":
                continue
            tr = triples(rows, gains)
            complete[k] = tr
            result[panel, rule, "all"] = counts(tr)
            lo, hi = rows[0]["target"], rows[-1]["target"]
            for year in range(int(lo[:4]) - 1, int(hi[:4]) + 1):
                year = str(year)
                have = sum(r["day"][:4] == year for r in rows)
                required = (
                    date(int(year), 12, 31) - date(int(year), 1, 1)
                ).days * 3 + 3
                if have == required:
                    result[panel, rule, year] = counts(
                        [item for item in tr if item[0][:4] == year]
                    )
    for rule in RULES:
        for a, b in PAIRS:
            shared = {e[1] for e in complete[a, rule]} & {
                e[1] for e in complete[b, rule]
            }
            for p in (a, b):
                ts = [e for e in complete[p, rule] if e[1] in shared]
                need(len(ts) == len(shared), "unique shared target triples")
                result[p, rule, a + "-" + b] = counts(ts)
    return result, totals, changes, pairs


def validate_sql(db, y, result, totals, changes):
    db.execute("create table truth(u text primary key,y int)")
    db.executemany("insert into truth values(?,?)", y.items())
    db.executescript((HERE / "score.sql").read_text("utf8"))
    rows = list(db.execute("select * from erasure"))
    need(len(rows) == 3 * len(result), "SQL cells")
    for rule, p, cell, method, n, total, hit in rows:
        v = result[p, rule, cell]
        need(
            (v["files"], v["total2"], v[method]) == (n, total, hit),
            "SQL threshold " + str((p, rule, cell, method)),
        )
    for panel, rule, n, scored, active, g in db.execute(
        "select p,rule,count(*),count(g),sum(active),sum(g) from scored group by p,rule"
    ):
        v = totals[panel, rule]
        need(
            (n, scored, active, g)
            == tuple(v[k] for k in ("scheduled", "scored", "active", "gain2")),
            "SQL totals",
        )
    sql = """select a.p,sum(a.former!=b.former),sum(a.prior!=b.prior),sum(a.backup!=b.backup),
           sum(a.active=0 and a.base2!=b.base2),sum(a.active=1 and a.upd2!=b.upd2),sum(a.upd2!=b.upd2)
           from issued a join issued b using(p,n,u) where a.rule='expire'and b.rule='asof' group by a.p"""
    for p, *values in db.execute(sql):
        need(list(changes[p].values()) == values, "SQL change counts")
    return len(rows)


def products(db, estimates, pairs):
    rows = []
    for rule in RULES:
        us = estimates["N24", rule]
        alt = estimates["split", rule]
        a = pairs["N24", rule]
        b = pairs["split", rule]
        for step in (0, 1, 2, 3):
            bucket = defaultdict(int)
            for u, v, g, h in zip(us, alt, a, b, strict=True):
                need(
                    (u["target"], u["step"], u["history"], u["backup"])
                    == (v["target"], v["step"], v["history"], v["backup"]),
                    "product pairing",
                )
                if step and u["step"] != step:
                    continue
                label = ("neither", "added", "lost", "common")[
                    2 * u["active"] + v["active"]
                ]
                bucket[label] += 1
                bucket[label + "2"] += h - g
                bucket["original2"] += g
                bucket["split2"] += h
            contrast = db.execute(
                """select a.active,b.active,count(*),sum(b.g-a.g),sum(a.g),sum(b.g)
                from scored a join scored b using(rule,u,n,d) where a.p='N24' and b.p='split'
                and rule=? and (?=0 or n=?) group by a.active,b.active order by a.active,b.active""",
                (rule, step, step),
            )
            original = split = 0
            for old, new, n, delta, g, h in contrast:
                label = ("neither", "added", "lost", "common")[2 * old + new]
                need(
                    (bucket[label], bucket[label + "2"]) == (n, delta), "SQL components"
                )
                original += g
                split += h
            need(
                (original, split) == (bucket["original2"], bucket["split2"]),
                "SQL product change",
            )
            count = sum(bucket[k] for k in ("lost", "added", "common", "neither"))
            need(count == (1004 if step else 3012), "calendar")
            rows.append(
                dict(
                    rule=rule,
                    step=step,
                    uses=count,
                    **{
                        k: bucket[k]
                        for k in (
                            "neither",
                            "added",
                            "lost",
                            "common",
                            "added2",
                            "lost2",
                            "common2",
                            "original2",
                            "split2",
                        )
                    },
                    change2=split - original,
                    change=f"{(split - original) / (2 * count):.8f}",
                )
            )
    return rows


def check_sealed(result, totals, product, archive):
    def get(tb):
        return data(archive.read("tables/" + tb + ".csv"))

    def same(v, expected, fields):
        need(
            all(v[k] == int(expected[k]) for k in fields),
            "sealed fields " + str(fields),
        )

    for r in get("metadata"):
        p = r["panel"]
        v = result[p, SEALED[p], "all"]
        need(
            [v[k] for k in ("files", "file", "month", "refined")]
            == [int(r[k]) for k in ("files", "linked", "monthly", "with_reading")],
            "archived counts",
        )
    for r in get("mae"):
        if (r["pair"], r["scope"], r["screen"]) == ("direction", "calendar", "base"):
            p = r["panel"]
            v = totals[p, SEALED[p]]
            same(v, r, ("scheduled", "scored", "active"))
            need(v["gain2"] == int(r["delta2"]), "archived sum")
    checks = set()
    for r in get("years"):
        if (r["pair"], r["screen"], r["partial"]) == ("direction", "base", "0"):
            p = r["panel"]
            v = result[p, SEALED[p], r["year"]]
            same(v, r, ("files", "total2", "file", "month"))
            need(v["result"] == r["result"], "annual result")
            checks.add((p, r["year"]))
    need(len(checks) == 48, "full years")
    for r in get("aligned"):
        if (r["pair"], r["scope"]) == ("direction", "shared"):
            p = r["panel"]
            v = result[p, SEALED[p], r["window"]]
            same(v, r, ("files", "total2", "file", "month"))
            checks.add((p, r["window"]))
    need(len(checks) == 54, "shared periods")
    v = next(
        q
        for q in get("availability")
        if (q["screen"], q["variant"]) == ("last", "both")
    )
    same(
        next(r for r in product if r["rule"] == "asof" and not r["step"]),
        v,
        ("lost", "added", "common", "neither"),
    )
    for q in get("products"):
        if (q["screen"], q["variant"], q["scope"], q["pair"]) == (
            "last",
            "both",
            "calendar",
            "direction",
        ):
            a = next(
                r
                for r in product
                if r["rule"] == "asof" and r["step"] == int(q["step"])
            )
            same(a, q, ("uses", "added2", "lost2"))
            need(
                (a["common2"], a["change2"]) == (int(q["values2"]), int(q["delta2"])),
                "product values",
            )


def output_rows(result, totals, changes):
    summary = []
    for p in SEALED:
        for rule in RULES:
            item = totals[p, rule]
            k = 2 * item["scored"]
            other = totals[p, "asof"]["gain2"] - totals[p, "expire"]["gain2"]
            all_counts = (
                result[p, rule, "all"]
                if p != "split"
                else dict.fromkeys(
                    ("files", "total2", "file", "month", "refined", "result"), ""
                )
            )
            summary.append(
                dict(
                    panel=p,
                    rule=rule,
                    sealed=int(SEALED[p] == rule),
                    **item,
                    asof_minus_expire=f"{other / k:.8f}",
                    **all_counts,
                    **changes[p],
                )
            )
    byyear = []
    bypair = []
    for (p, rule, cell), v in sorted(result.items()):
        if cell == "all":
            continue
        dest = byyear if cell.isdecimal() else bypair
        dest.append(
            dict(panel=p, rule=rule, cell=cell, sealed=int(rule == SEALED[p]), **v)
        )
    need(len(byyear) == 96 and len(bypair) == 12, "complete annual/shared denominator")
    return summary, byyear, bypair


def run(study, tables):
    need(
        sys.version_info[:2] == (3, 11) and sqlite3.sqlite_version_info >= (3, 25, 0),
        "CPython 3.11 with SQLite window support",
    )
    need(sha((HERE / "recorded.json").read_bytes()) == LOCK, "record")
    need(
        sha((HERE / "PLAN.md").read_bytes())
        == json.loads((HERE / "recorded.json").read_bytes())["plan"],
        "plan",
    )
    need(sha(study) == PUBLIC and sha(tables) == TABLES, "archive hashes")
    with ZipFile(io.BytesIO(study)) as package:
        inputs = package.read("transfer/inputs.zip")
        seals = json.loads(package.read("transfer/issued.json"))
    db = sqlite3.connect(":memory:")
    db.execute("pragma temp_store=MEMORY")
    with ZipFile(io.BytesIO(inputs)) as z:
        opener = ZipFile.open

        def gated(f, member, *args, **kwargs):
            need(
                getattr(member, "filename", member) != "target.csv",
                "target access before issuance",
            )
            return opener(f, member, *args, **kwargs)

        with patch.object(ZipFile, "open", gated):
            estimates, hashes = issued(z.read("events.csv"), db, seals)
        y = {
            v["day"]: int(v["flux"]) if v["flux"] else None
            for v in data(z.read("target.csv"))
        }
        credit = z.read("CREDIT.txt")
    need(
        len(y) == 11231 and [d for d, v in y.items() if v is None] == ["1996-02-22"],
        "outcome ledger",
    )
    result, totals, changes, pairs = summarize(estimates, y)
    hits = validate_sql(db, y, result, totals, changes)
    product = products(db, estimates, pairs)
    db.close()
    with ZipFile(io.BytesIO(tables)) as z:
        check_sealed(result, totals, product, z)
    summary, years, paired = output_rows(result, totals, changes)
    files = {
        "summary.csv": table(summary),
        "years.csv": table(years),
        "shared.csv": table(paired),
        "product.csv": table(product),
        "CREDIT.txt": credit,
    }
    annual = {}
    for mode in ("sealed", *RULES):
        selected = (
            [r for r in years if r["sealed"]]
            if mode == "sealed"
            else [r for r in years if r["rule"] == mode]
        )
        need(len(selected) == 48, "disjoint panel-year keys")
        annual[mode] = {
            label: sum(v["result"] == label for v in selected)
            for label in ("separated", "tie", "nonpositive")
        }
    verify = dict(
        status="verified",
        issuance=hashes,
        rows=sum(len(v) for v in estimates.values()),
        sealed_checks=6,
        sql_erasing_counts=hits,
        full_years=annual,
        files={k: sha(b) for k, b in files.items()},
        credit=credit.decode().strip(),
    )
    files["verification.json"] = encoded(verify)
    return files


def main():
    p = ArgumentParser(description=__doc__)
    p.add_argument("study", type=Path)
    p.add_argument("tables", type=Path)
    p.add_argument("fresh", type=Path)
    args = p.parse_args()
    need(not args.fresh.exists(), "Use a new output directory")
    files = run(args.study.read_bytes(), args.tables.read_bytes())
    args.fresh.mkdir(parents=True, exist_ok=False)
    for name, data in files.items():
        with (args.fresh / name).open("xb") as out:
            out.write(data)
    print(files["summary.csv"].decode(), end="")
    print(json.loads(files["verification.json"])["full_years"])
    print("verification.json", sha(files["verification.json"]))


if __name__ == "__main__":
    main()
