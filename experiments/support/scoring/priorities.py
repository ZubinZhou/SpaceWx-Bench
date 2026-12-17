"""Connect selected paper statements to exact entries in the checked outputs."""

from collections import Counter
import csv
from fractions import Fraction as Q
from hashlib import sha256
from io import StringIO
import json
from pathlib import Path
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parent
LABELS = {
    "N96": "US 1996--2012",
    "B01": "Belgium 2001--12",
    "B13": "Belgium 2013--26",
    "N15": "US 2015--22",
    "N24": "US 2024--26",
}
KEY = dict(scope="triples", contract="P", rule="direction", reference="x")


def need(ok, why):
    if not ok:
        raise ValueError(why)


def one(seq):
    (row,) = seq
    return row


def data(path, packed, expected):
    names = json.loads((ROOT / expected).read_bytes())
    if "tables" in names:
        names = names["tables"]
    if path is None:
        with ZipFile(ROOT / packed) as z:
            need(sorted(z.namelist()) == sorted(names), packed)
            b = {k: z.read(k) for k in names}
    else:
        b = {k: (path / k).read_bytes() for k in names}
    need({k: sha256(v).hexdigest() for k, v in b.items()} == names, "output hashes")
    return b


def choose(rows, **where):
    return [r for r in rows if all(str(v) == r[k] for k, v in where.items())]


def scores(nums):
    return list(map(int, nums.split("/")))


def signed(v, digits=3):
    return "$" + format(float(v), f"+.{digits}f") + "$" if v else "0"


def pct(q):
    return f"{float(q) * 100:.2f}" + r"\%"


def table(*values):
    return " & ".join(map(str, values)) + r"\\"


def checks(tables=None, joins=None):
    d = data(tables, "tables.zip", "expected.json")
    z = data(joins, "join/results.zip", "join/expected.json")

    def rows(key, **filters):
        source = z if key.startswith("join/") else d
        return choose(
            list(
                csv.DictReader(
                    StringIO(source[key.removeprefix("join/") + ".csv"].decode())
                )
            ),
            **filters,
        )

    evidence = {}
    # Recreate the five initial columns from integer gains rather than the displayed decimals.
    for panel, label in LABELS.items():
        p = one(rows("solar/grid", panel=panel, percent=0, **KEY))
        n = int(p["reports"])
        gains = [f"{t / (2 * n):.3f}" for t in scores(p["individual"])]
        crossing = rows("solar/crossings", panel=panel, **KEY)
        seq = [one(choose(crossing, lead=h)) for h in p["leads"].split("/")]
        cells = []
        for key in ("first", "equal_budget"):
            nums = [int(v[key]) for v in seq]
            cells.extend(
                [r"\textbf{" + str(v) + "}" if v == min(nums) else str(v) for v in nums]
            )
        evidence["priority/margins/" + panel] = [table(label, f"{n:,}", *gains, *cells)]
    # Every mapped sign region. The independent certification of the cuts is in the numerical study.
    maps = json.loads(d["guide/regions.json"])
    w = rows("solar/witnesses", rule="direction", reference="x")
    total = Counter()
    for roster in maps:
        status = Counter()
        for cell in roster["cells"].values():
            status[
                "none"
                if not cell["polygon"]
                else "all"
                if not cell["cuts"]
                else "mixed"
            ] += 1
        total.update(status)
    need(total == dict(none=68, mixed=16, all=36), "weight maps")
    evidence["priority/triangles"] = [
        f"{total['all']} entire triangles, {total['mixed']} mixed cases and {total['none']} with no strictly improving weights"
    ]
    c = rows("solar/grid", rule="direction", reference="x")
    groups = []
    for scope in ("triples", "calendar"):
        for contract in ("T", "P"):
            g = choose(c, scope=scope, contract=contract)
            t = Counter(r["status"] for r in g)
            need(t == dict(all=9, mixed=4, fails=17), "sign split")
            groups.append(
                {
                    (r["panel"], r["percent"], r["critical"])
                    for r in g
                    if r["status"] == "mixed"
                }
            )
    need(all(g == groups[0] for g in groups), "mixed rows")
    for panel, rate, lead in sorted(groups[0]):
        v = choose(w, panel=panel, percent=rate, lead=lead, critical=1)
        shares = [
            pct(Q(one(choose(v, scope=m, contract=p))["final_exact"]))
            for m in ("triples", "calendar")
            for p in ("T", "P")
        ]
        evidence["priority/boundaries/" + panel + "/" + rate] = [
            table(LABELS[panel], rate + r"\%", lead + " h", *shares)
        ]
    base = one(choose(c, panel="N24", contract="P", scope="triples", percent=10))
    n = int(base["reports"])
    vals = [Q(y, 2 * n) for y in scores(base["individual"])]
    pooled = Q(int(base["total"]), 6 * n)
    need(sum(vals) / 3 < 0 < pooled, "joint mask")
    evidence["priority/separate"] = [signed(v) for v in vals] + [
        signed(pooled),
        signed(sum(vals) / 3),
    ]
    selected = one(
        choose(w, panel="N24", contract="P", scope="triples", percent=10, critical=1)
    )
    a, b, c0 = scores(selected["witness_leads"])
    share = Q(selected["final_exact"])
    x, y = share.numerator, (share.denominator - share.numerator) // 2
    need(
        x * a + y * (b + c0) == 0
        and len(set(selected["dates"].split("|"))) == int(selected["k"]) == 98,
        "tie and dates",
    )
    evidence["priority/threshold"] = [
        f"({a},{b},{c0})",
        f"({x},{y},{y})",
        str(share),
        str(Q(selected["exact"])),
        str(pooled / (pooled - min(vals))),
    ]
    pairs = rows(
        "chronology/use", panel="N24", scope="triples", contract="P", percent=10
    )
    show = []
    for mult in (2, 3):
        r = one(choose(pairs, multiple=mult, subset="all"))
        show.append(signed(Q(int(r["integer"]), int(r["denominator"]))))
    need(
        int(one(choose(pairs, subset="omit", year=2025, multiple=3))["integer"]) > 0
        and int(one(choose(pairs, subset="omit", year=2024, multiple=3))["integer"]) < 0
        and int(one(choose(pairs, subset="omit", year=2026, multiple=2))["integer"])
        < 0,
        "year deletions",
    )
    evidence["priority/illustrations"] = show + [
        "Dropping 2025",
        "Dropping partial 2026",
    ]
    # Wider comparisons using all entries and all ties.
    for i, (domain, delivery, test, caption) in enumerate(
        [
            ("solar", "T", "main", r"Direction vs.\ persistence, next day"),
            ("solar", "P", "main", r"Direction vs.\ persistence, permanent"),
            ("solar", "T", "other", "Six other fixed comparisons, next day"),
            ("solar", "P", "other", "Six other fixed comparisons, permanent"),
            (
                "fitted",
                "T",
                "main",
                "Eight US fitted comparisons to persistence, next day",
            ),
            ("fitted", "T", "other", "Four US fitted feature contrasts, next day"),
        ]
    ):
        rows0 = rows(domain + "/grid", contract=delivery, scope="triples")
        items = [
            r
            for r in rows0
            if (
                (
                    r["reference"] == "x"
                    and (domain != "solar" or r["rule"] == "direction")
                )
                == (test == "main")
            )
        ]
        yes = [r for r in items if int(r["total"]) > 0]
        split = [r for r in yes if min(scores(r["individual"])) <= 0]
        earliest = sum(r["critical"] == r["leads"].split("/")[0] for r in split)
        lost = sum(sum(scores(r["individual"])) <= 0 for r in yes)
        evidence[f"priority/controls/{i}"] = [
            table(caption, len(items), len(yes), len(split), earliest, lost)
        ]
    mechanism = rows("solar/mechanism", **KEY)
    need(
        len(mechanism) == 10
        and all(
            r["actual"] == "short_first" and r["equalized"] == "long_first"
            for r in mechanism
        ),
        "equal amounts",
    )
    need(sum(float(r["damage_gap"]) < 0 for r in mechanism) == 9, "damage")
    evidence["priority/headroom"] = [
        "nine of ten pairwise comparisons",
        "longer lead crosses first in all ten comparisons",
    ]
    r = one(
        rows(
            "solar/allocation",
            scope="triples",
            panel="N24",
            rule="direction",
            reference="x",
            short=21,
            long=45,
        )
    )
    a, b, c0, g = (
        int(float(r[k]))
        for k in ("surplus_effect", "shape_effect", "history_effect", "P_gap")
    )
    need(a + b + c0 == g, "accounts")
    evidence["priority/components"] = [f"{a}+{b}{c0:+d}={g}"]
    annual = rows("chronology/years", full=1)
    counts = Counter(r["order"] for r in choose(annual, contract="P", subset="only"))
    need(
        counts == {"short_first": 24, "not_positive": 17, "earlier_elsewhere": 7},
        "annual",
    )
    need(
        len(choose(annual, contract="P", subset="omit", order="short_first")) == 47,
        "deletions",
    )
    bands = Counter(
        v["unit"] for v in rows("chronology/bands") if float(v["upper"]) < 0
    )
    need(sorted(bands.values()) == [8, 9, 10], "band counts")
    evidence["priority/years"] = [
        "48 full decision years",
        "17 start",
        "31 the shortest crosses first in 24",
        "47 short-first",
        "ten, nine or eight comparisons",
    ]
    for scope in ("full", "cap2"):
        tag = dict(rule=13, contract="P", scope=scope, percent=1)
        row = one(rows("demand/grid", **tag))
        at = scores(row["leads"]).index(12)
        n = scores(row["counts"])[at]
        pooled = Q(int(row["total"]), int(row["uses"]) * 2)
        ld = Q(scores(row["individual"])[at], 2 * n)
        peaks = rows("demand/peaks", rule=13, contract="P", scope=scope)
        miss = choose(peaks, lead=12)
        need(len(miss) == 4 and n + 4 == 1461, "peaks")
        low = Q(
            int(row["total"]) - sum(int(r["range2"]) for r in peaks),
            2 * (int(row["uses"]) + len(peaks)),
        )
        high = Q(
            scores(row["individual"])[at] + sum(int(r["range2"]) for r in miss),
            2 * (n + 4),
        )
        need(low > 0 > high, "conservative signs")
        ev = [signed(pooled, 2), signed(ld, 2)]
        if scope == "full":
            ev += [
                signed(low, 2),
                signed(high, 2),
                signed(Q(sum(scores(row["individual"])), int(row["uses"]) * 2), 2),
                pct(Q(one(rows("demand/witnesses", lead=12, **tag))["final_exact"])),
            ]
        evidence["priority/GB/" + scope] = ev
    us = rows("US/test", clock="recent", percent=5)
    for name, selector, source in [
        ("Pool", "pooled", "DSD"),
        ("Weakest lead", "uniform", "DSD"),
        ("Each lead (verification)", "portfolio", "DSD"),
        ("Each lead (bulletin)", "portfolio", "RSGA"),
        ("Fixed direction", "fixed-direction", "DSD"),
    ]:
        row = one(choose(us, selector=selector, source=source, period="all"))
        denom = int(row["uses"]) * int(row["scale"])
        score = [signed(Q(int(row[k]), denom)) for k in ("nominal", "pooled")]
        score.append(
            signed(
                min(
                    Q(v, n * int(row["scale"]))
                    for v, n in zip(
                        scores(row["individual"]), scores(row["counts"]), strict=True
                    )
                )
            )
        )
        evidence["priority/later/" + name] = [table(name, *score)]
    after = one(choose(us, source="DSD", period="after_first", selector="pooled"))
    need(
        int(after["k"]) == 31 and round(float(after["weakest"]), 3) == 0.023,
        "after initialization",
    )
    gb = rows("GB/test", period="all", percent=5)
    t = one(choose(gb, contract="T", selector="uniform"))
    p = one(choose(gb, contract="P", selector="fixed-50"))
    evidence["priority/GB/cost"] = [
        f"{abs(float(r[k])):.2f} MW"
        for r, k in [
            (t, "weakest_delta"),
            (t, "pooled_delta"),
            (p, "pooled_mean"),
            (p, "weakest"),
        ]
    ]
    for domain, delivery, label in [
        ("US", "T", "US next day"),
        ("GB", "T", "GB next day"),
        ("GB", "P", "GB permanent"),
    ]:
        rr = rows(domain + "/test", period="all", contract=delivery, selector="uniform")

        def signs(k):
            v = [Q(r[k]) for r in rr]
            return " / ".join(
                map(str, (sum(z > 0 for z in v), v.count(0), sum(z < 0 for z in v)))
            )

        change = "/".join(
            str(sum(int(r[k]) for r in rr)) for k in ("changed", "periods")
        )
        evidence["priority/selector/" + label] = [
            table(
                label,
                change,
                *map(signs, ["weakest_delta", "pooled_delta", "ordinary_delta"]),
            )
        ]
    # The post-layout study has its own lock, scripts and release ledger.
    ranges = rows("join/ranges")
    grid = rows("join/grid")
    values = {}
    for mode in ("gain", "errors", "reading"):

        def eligible(rr):
            return [
                r
                for r in rr
                if r["resolution"] == mode
                and r["multiple"] != "1"
                and r["fixed"] != r["emphasized"]
            ]

        r = eligible(ranges)
        g = eligible(grid)
        need(
            len(g) == 360 and all(not (int(v["low"]) <= 0 < int(v["high"])) for v in g),
            "grid",
        )
        need(len(r) == 60, "ambiguous scope")
        values[mode] = Counter(
            t["panel"] for t in r if t["lower_first"] != t["upper_first"]
        )
        b = one(
            rows(
                "join/bounds",
                resolution=mode,
                panel="N24",
                fixed=69,
                emphasized=21,
                rate=10,
            )
        )
        fractions = [Q(b[k]) for k in ("lower", "actual", "upper")]
        if mode == "reading":
            need(len(set(fractions)) == 1, "known weighting")
        else:
            evidence["join/" + mode] = [a for q in fractions for a in [str(q), pct(q)]]
    for panel, name in LABELS.items():
        evidence["join/ambiguity/" + panel] = [
            table(name, *(v[panel] for v in values.values()))
        ]
    evidence["join/summary"] = [
        table("All", *(sum(v.values()) for v in values.values())),
        "360 tests per format",
    ]
    audit = json.loads((ROOT / "audit.json").read_bytes())
    evidence["priority/volume"] = [
        f"{v:,} {title}"
        for title, v in [
            ("curves", audit["grids"]["objective curves"]),
            ("weight boundaries", audit["grids"]["exact boundary masks"]),
            ("later selection paths", audit["policies"]["scored paths"]),
        ]
    ]
    return evidence
