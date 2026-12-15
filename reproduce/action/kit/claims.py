"""Reconstruct seven result tables and check scoped claims in the current TeX.

The checks on the two preceding releases run on their original material first.
Exact rows and prose anchors catch transcription errors. They cannot review an
argument, replace reading the limitations or establish population validity.
"""

from hashlib import sha256
from math import ceil, floor
import json
from evidence import table, one
from quick import need, PRIMARY, PAIRS

UPDATES = (
    "Add forecast to history",
    "Add forecast to offset",
    "Use published forecast",
    "Use midpoint",
    "Use augmented history",
    "Use augmented offset",
    "Use direction rule",
)
ERASE = ("file_erase", "same_roster_erase", "per_lead_erase")
LABELS = ("Dst (nT)", "Kp", "Entry", "Presence")
OBJECTIVES = ("Dst", "Kp", "entry", "occupancy")


def row(*cells):
    return " & ".join(map(str, cells)) + r"\\"


def signed(x, n=3):
    return "$" + (format(x, "+." + str(n) + "f") if x else "0") + "$"


def band(rec, n=3):
    lo, hi = (float(rec[k]) for k in ("lower", "upper"))
    return f"$[{lo:.{n}f},{hi:.{n}f}]$"


def rates(r):
    return [r[k] for k in ERASE]


def comparisons(data, info, demo, claim):
    q = info["recent"]
    need(q["toy"] == [0.5, -0.5], "Toy sign")
    claim("Two reports", "quick.toy", "2/4=0.5", "-2/4=-0.5", "both methods use the same backup")
    need(
        demo["small_panels"] == 1467
        and len(demo["rejected"]["inputs"]) == 14
        and len(demo["rejected"]["witness"]) == 10,
        "Enumeration or mutations",
    )
    for change, cost in ((PRIMARY, 200), ("x-to-direction", 120)):
        ex, case = demo["examples"][change], q["services"][change]
        a, b = case["complete_erase"][:2]
        need(
            ex["files"] == 981
            and ex["k"] == case["monthly_k"] == cost
            and ex["disagreement_budgets_inclusive"] == [b, a - 1],
            "Budget definition",
        )
        for j, name in enumerate(("linked", "anonymous")):
            test = ex[name]
            need(
                test["first_nonpositive"] == case["complete_erase"][j]
                and round(test["minimum_mean"], 9) == case["complete_means"][j],
                "Certificate",
            )
    x, y = q["services"][PRIMARY]["complete_means"][:2]
    claim(
        "Opening decision",
        "quick.ledger and verified monthly witnesses",
        "981 reports",
        "2,943 uses",
        f"worst gain of {x:.3f}",
        f"loss of {-y:.3f}~sfu",
        "up to 200 reports",
        "196 through 219",
        "1,467 small panels",
        "14 malformed inputs and ten corrupted proofs",
    )
    x, y = q["services"]["x-to-direction"]["complete_means"][:2]
    claim(
        "Alternative decision",
        "quick.curves",
        "131 files with recorded links and 107",
        f"At 120 files the minimum mean gains are {signed(x)} and {signed(y)}",
    )
    links = table(data, "links")
    for clock, n, linked, budgets in (
        ("recent", 981, 220, (192, 194, 196, 197, 195)),
        ("earlier", 2880, 365, (310,)),
    ):
        for group, test in zip(
            ("all", "year", "month", "28", "56") if clock == "recent" else ("month",),
            budgets,
            strict=True,
        ):
            d = one(links, clock=clock, change=PRIMARY, group=group)
            need(
                (int(d["files"]), int(d["given_erase"]), int(d["anonymous_erase"]))
                == (n, linked, test),
                "Links by group",
            )
    claim(
        "Earlier matching",
        "links.csv",
        "2,880 complete reports gives 365 and 310",
        "192 under one anonymous pool, 194 under within-year matching",
    )
    totals, bands = table(data, "gains"), table(data, "gains-56")
    rows = []
    for update, change in zip(UPDATES, PAIRS, strict=True):
        fields = [update]
        for clock in ("recent", "earlier"):
            g = one(totals, clock=clock, axis="all", change=change)
            b = one(bands, clock=clock, change=change, measure="gain")
            need(g["nominal"] == b["estimate"] and b["tests"] == "42", "Joint family")
            fields += ["$%.3f$" % float(g["nominal"]), band(b), *rates(g)]
        rows.append(row(*fields))
    claim("Table 2", "gains.csv and gains-56.csv", *rows)
    rows = []
    for lead in ("21", "45", "69"):
        x, f, h, hp, y, gain, fallback = q["actual"][lead]
        need(x == 136 and fallback == 146, "Dated example")
        rows.append(row(lead + " h", int(f), f"{h:.2f}", f"{hp:.2f}", int(y), signed(gain)))
    claim("Table 3", "1 January 2024, recent issued estimates and April DSD", *rows)
    x, f, h, hp = (q["mae"][k][0] for k in ("x", "f", "H", "H_plus"))
    claim(
        "Standalone and conditional",
        "quick.ledger",
        f"from {x:.2f} to {f:.2f}",
        f"from {h:.2f} to {hp:.2f}",
        "1,004 target days",
        "still above 7.71",
        "no initial advantage",
    )
    rows = []
    for clock, label in (
        ("recent", "Recent, archive"),
        ("printed", "Recent, printed"),
        ("earlier", "Earlier, printed"),
    ):
        d = one(totals, clock=clock, axis="all", change=PRIMARY)
        counts = [format(int(d[k]), ",") for k in ("keys", "days", "files", "mixed")]
        rows.append(
            row(label, *counts, f"{float(d['nominal']):.3f}", f"{float(d['gap']):.3f}", *rates(d))
        )
    claim("Table 7", "gains.csv", *rows)
    r = one(table(data, "curves"), clock="recent", axis="all", k=217, change=PRIMARY)
    j, m, p = [signed(float(r[k])) for k in ("file", "same_roster", "per_lead")]
    claim(
        "Distinct reports",
        "curves.csv",
        "at $k=217$",
        f"{j}, {m} and {p}",
        "limit on distinct files",
    )


def choices(data, info, claim):
    geomag = info["selection"]
    claim(
        "Table 4",
        "annual loss sums in the study input",
        *[
            row(title, format(n, ","), signed(a), signed(b))
            for title, (n, a, b) in zip(
                ("All", "Complete", "At least one gap"), geomag["coverage"], strict=True
            )
        ],
        f"{geomag['early_percent']:.1f}\\% of Dst's net advantage",
    )
    rows = []
    for label, name, scale in zip(LABELS, OBJECTIVES, (1, 1, 1000, 1000), strict=True):
        d = geomag["future"][name]
        rows.append(row(label, *d["types"], *(f"{v * scale:.3f}" for v in d["costs"])))
    claim("Table 5", "selection.audit, 1981 through 2025", *rows)
    k, e = [geomag["future"][key] for key in ("Kp", "entry")]
    need(
        k["different"] == e["different"] == 15
        and sum(k["types"][1:]) == 1
        and sum(e["types"][1:]) == 11,
        "Changed stream",
    )
    d = one(table(data, "d2-years"), old=48, new=24, target="occupancy", menu="all", year=1984)
    need(d["pick_scheduled"] == "tree_D" and d["pick_complete"] == "tree_W", "1984 example")
    claim(
        "Stream vs learner",
        "d2-years.csv",
        "only one changes the acquired stream",
        "For entry, eleven do",
        f"scores {float(d['scheduled']):.4f}",
        f"wind and scores {float(d['complete']):.4f}",
        "20 of 45 years",
    )
    data_rows = table(data, "d2-periods")
    rows = []
    for period, label in (
        ("1981-2025", "1981--2025"),
        ("1981-96", "1981--96"),
        ("1997-2025", "1997--2025"),
        ("2026", "2026 Q1--Q3"),
    ):
        fields = []
        for name, scale, n in zip(OBJECTIVES, (1, 1, 1000, 1000), (3, 5, 3, 3), strict=True):
            d = one(data_rows, old=48, new=24, target=name, menu="all", period=period)
            fields.append(signed(float(d["cost"]) * scale, n) + " (" + d["changes"] + ")")
        rows.append(row(label, format(int(d["keys"]), ","), *fields))
    claim("Table 8", "d2-periods.csv", *rows)
    for width in ("1", "2"):
        g = table(data, "d2-gate" + width)
        active = [r for r in g if r["lower"]]
        need(
            (len(g), len(active)) == (96, 93)
            and all(float(r["lower"]) <= 0 <= float(r["upper"]) for r in active),
            "Selector bands",
        )

    def bounds(name):
        return one(g, target=name, old=48, new=24, menu="all", left="scheduled", right="complete")

    claim(
        "Selector uncertainty",
        "d2-gate1.csv and d2-gate2.csv",
        band(bounds("Dst")),
        band(bounds("occupancy"), 4),
        "none of 93 active positions",
        "always agree for presence",
    )
    v = info["time"]
    a, b, c = (f"{s:.3f}" for s in v["earlier_mae"])
    claim(
        "Service selection",
        "choices/d6.csv and d6-policies.csv",
        f"MAE {a}, {b} and {c}",
        "There is no recent cost difference",
        f"pooled MAE {v['recent_mae']:.3f}",
        "This small archive provides no basis to recommend a tuned budget",
    )


def temporal(data, info, claim):
    active = [
        t for t in table(data, "leave-block") if t["mode"] == "primary" and t["clock"] != "printed"
    ]
    years = info["time"]["annual"]
    need(
        len(active) == 230 and ("2018", 208, 364) in years and ("2022", 9, 359) in years,
        "Primary omissions and calendar examples",
    )
    gains = table(data, "gains")
    e, r = (one(gains, axis="omit_high", clock=k, change=PRIMARY) for k in ("earlier", "recent"))
    claim(
        "Time partitions",
        "leave-block.csv and gains.csv",
        f"each of {len(active)} single-block",
        "577 checks, some identical",
        "208 of 364",
        "nine of 359",
        f"gains of {float(e['nominal']):.3f} and {float(r['nominal']):.3f}",
    )
    gap = table(data, "gains-56")
    joint = [band(one(gap, clock=c, change=PRIMARY, measure="gap")) for c in ("recent", "earlier")]
    b = info["bounds"]
    for key, bound in b.items():
        need(
            (bound > 0)
            == (key.endswith("/5") or (key.startswith("within-") and "/recent/" in key)),
            "Sufficient margins",
        )
    claim(
        "Simultaneous sensitivity",
        "four gains and certificate families",
        *joint,
        "seven thresholds, five fractions and three clocks",
        r"5\% file budget in both periods",
        "would fail in 2022 alone",
        "only for the recent period when resampling within years",
        "cannot cover the choice of follow-up questions",
        "no blinded future test",
    )
    allten = [
        t for t in table(data, "all-ten") if t["scale"] == "relative" and t["clock"] != "printed"
    ]
    archive = one(allten, clock="recent", year="all")
    old = one(allten, clock="earlier", year="all")
    need(
        archive["half"] == "shared_fail"
        and float(old["attained"]) > 0.85
        and sum(t["half"] == "shared_fail" for t in allten) == 1
        and len(allten) == 13,
        "Time transfer",
    )
    lo = floor(float(archive["attained"]) * 100000) / 1000
    hi = ceil(float(archive["ceiling"]) * 100000) / 1000
    for width in ("28", "56"):
        rows = table(data, "all-ten-bands-" + width)
        for clock, scale, positive in (
            ("recent", "relative", False),
            ("recent", "sfu", True),
            ("earlier", "sfu", False),
        ):
            r = [x for x in rows if x["clock"] == clock and x["scale"] == scale]
            need(
                len(r) == 10 and (min(float(x["lower"]) for x in r) > 0) == positive,
                "Priced family",
            )
    claim(
        "Non-transfer",
        "all-ten.csv and two all-ten-bands families",
        f"{lo:.3f}\\% and {hi:.3f}\\%",
        "one of 39",
        "three of 20",
        "original three-lead margin include zero",
        "None of the eleven individual years",
        "The prices already used recent outcomes",
    )


def delivery(data, info, claim):
    source = table(data, "third")
    labels = (
        "IEM transmission",
        "NCEI archive",
        r"\quad Also require same version",
        r"\quad Also require mirror time",
    )
    rows = []
    for tag, label in zip(("iem", "ncei", "matched_only", "also_modified"), labels, strict=True):
        a, b = (one(source, task=t, source=tag) for t in ("D4", "D5"))
        need(a["newest"] == b["newest"], "Shared bulletin")
        rows.append(
            row(label, a["newest"], signed(float(a["gain"]), 5), signed(float(b["gain"]) * 1000))
        )
    need(
        (a["different_slot"], a["different_prediction"], b["different_prediction"])
        == ("147", "9", "18"),
        "Mirror impact",
    )
    claim(
        "Table 6",
        "third.csv and third-ledger.csv",
        *rows,
        "on 147 days",
        "nine Kp profiles and 18",
        "721 match one of 319",
        "A file modification can occur long after transmission",
    )
    channels = table(data, "channel-ranges")
    for period in ("2023-25", "2026"):
        for t in ("D4", "D5"):
            h = one(channels, period=period, task=t, clock="end")
            need(
                float(h["upper"]) > 0 and (float(h["lower"]) > 0) == (period == "2026"),
                "Two channel endpoints",
            )
    claim(
        "Version sensitivity",
        "channel-ranges.csv and clock-impact.csv",
        "both ranges stay positive",
        "0.00672,0.00962",
        "0.00277",
        "one current pair per lead",
        "624 augmented history",
        "below 0.026~sfu at every lead",
    )
    d = info["clocks"]["recent"]
    captures = table(data, "matched")
    valid = [r for r in captures if r["member"]]
    need(
        len(captures) == 759 and len(valid) == 230 and len({r["sha256"] for r in valid}) == 216,
        "Successful capture entries",
    )
    need(
        d["by_cut"] == 3 and info["clocks"]["earlier"]["additional"] == 272,
        "Historical independent evidence",
    )
    claim(
        "Public captures",
        "matched.csv and confirmation.csv",
        "230 of 759",
        "216 documents",
        "gain of $%.3f$" % d["minimum"],
        f"at least {d['additional']} " + r"\emph{additional}",
        "three of the 985",
        "no evidence of non-delivery",
        "None establishes receipt by a subscriber",
        "at least 272 additional favorable confirmations",
    )
    c = json.loads(data["participant/capped/result.json"])
    checks = json.loads(data["checks.json"])
    need(rates(c) == [147] * 3, "False separation")
    claim(
        "Participant and verification",
        "participant/capped/result.json and checks.json",
        f"reading is {c['nominal']:.3f}",
        "require 147 files",
        "no recent cost difference",
        f"{checks['forecast']['predictions']:,} fitted predictions",
        f"{checks['geomagnetic']['annual_decisions']:,} annual choices",
        f"{checks['switch']['frontier_positions']:,} delay-curve positions",
        f"{checks['dynamic_program']:,} reported positions",
    )


def compare(paper, prior, base, data, info, demo, mode):
    main = paper["main.tex"].decode("utf8")
    inherited = set(prior) - {"main.tex", "README.md"}
    extra = {
        "figures/" + k + ".pdf" for k in ("two-reports", "anonymous", "yearly", "stream-choices")
    }
    need(
        len(inherited) == 45
        and set(paper) == set(prior) | extra
        and all(paper[k] == prior[k] for k in inherited),
        "Source lineage",
    )
    need(all(k in main for k in extra), "Figure references")
    report = json.loads((base / "claims.json").read_bytes())
    previous = json.loads((base / "legacy/article.json").read_bytes())
    # The earlier numerical replay adds five independently checked groups.
    expected = {
        "H obstruction",
        "absolute size",
        "bulletins",
        "matched",
        "relative size",
        "scope",
        "sizes",
        "strict and half",
        "two minimum-cost witnesses",
        "two reports aligned",
        "two reports opposed",
    }
    if mode == "replay":
        expected.update(
            ("block summaries", "editions", "omissions", "uncertainty 28", "uncertainty 56")
        )
    need(
        mode in {"audit", "replay"}
        and report["mode"] == mode
        and report["numerical_sensitivity_checked"] == (mode == "replay")
        and set(report["tests"]) == expected
        and len(previous["claims"]) == report["inherited_claims"] == 25,
        "Earlier scope",
    )
    checked = {}

    def claim(name, source, *anchors):
        missing = [k for k in anchors if k not in main]
        need(not missing and name not in checked, f"{name}, unexpected or missing: {missing}")
        checked[name] = dict(source=source, anchors=list(anchors))

    comparisons(data, info, demo, claim)
    choices(data, info, claim)
    temporal(data, info, claim)
    delivery(data, info, claim)
    claim(
        "D1 coverage",
        "prior D1 first coverage and sampling",
        "42 gain a first complete forecast",
        "0.592 of the total reduction of 1.500",
        "contribute only 0.062",
        "[-0.548,3.547]",
    )
    claim(
        "D3 missing speeds",
        "prior D3 support and reading",
        "419 verified targets out of 522",
        "349 of 818",
        "as low as $-165$",
        "saves at least 1,041",
        "removes that guarantee",
    )
    claim(
        "D4 timing",
        "prior D4 profile and warnings",
        "139 days reaching Kp",
        "39 and the flat",
        "54 hits against a mean of 45.5",
        "[-0.326,-0.130]",
    )
    claim(
        "D5 scope",
        "prior D5 label sets and costs",
        "0.575 to 0.692",
        "0.0000266",
        "do not observe outages",
        "higher decision loss",
    )
    claim(
        "Edition and limitations",
        "scope",
        r"\section*{Use of Generative AI}",
        r"\verb|python -IBS check.py out|",
        r"\verb|python -IB check.py rerun --mode replay|",
        "15:09:54 UTC",
        "We omit restricted raw inputs",
        "We have no receiver log or prospective results.",
        "after seeing the errors",
        "do not justify automated warnings",
        "generated analysis and test code",
    )
    return dict(
        tests=checked,
        mode=mode,
        main=sha256(paper["main.tex"]).hexdigest(),
        retained_inputs=len(inherited),
        earlier_groups=[25, len(expected)],
        rows_in_regenerated_tables={2: 7, 3: 3, 4: 3, 5: 4, 6: 4, 7: 3, 8: 4},
        figure_hashes={k: sha256(paper[k]).hexdigest() for k in sorted(extra)},
    )


def probe(paper, prior, base, data, info, demo, mode):
    """Edit only in-memory copies. A passing manuscript alone is insufficient."""
    changes = [
        "loss of 0.020",
        "196 through 219",
        "147 files",
        "annual choices",
        "1,467 small panels",
        "0.650",
        "0.246 & 220",
        "0.118]",
        "none of 93",
        "0.0000266",
        "0.592 of the total",
        "saves at least 1,041",
        "39 and the flat",
        "721 match one of 319",
        "62 " + r"\emph{additional}",
        "We have no receiver log or prospective results.",
        "Only three of the 985",
        "None establishes receipt",
        "20 of 45 years",
        "The prices already used recent outcomes",
        "230 single-block",
        r"43.134\%",
        "1.708",
        "0.0961",
        "18.905",
        "80.253",
        "0.00414",
        "0.00133",
        "0.077",
        "0.590",
    ]
    main = paper["main.tex"]
    errors = {}

    def reject(name, inputs, tab):
        try:
            compare(inputs, prior, base, tab, info, demo, mode)
        except ValueError as exc:
            errors[name] = str(exc)
        else:
            raise ValueError("Changed evidence accepted: " + name)

    for anchor in changes:
        need(anchor.encode() in main, "Absent mutation " + anchor)
        reject(anchor, paper | {"main.tex": main.replace(anchor.encode(), b"[altered]")}, data)
    reject("earlier input", paper | {"six-path.tex": b"changed"}, data)
    reject("missing figure", {k: v for k, v in paper.items() if k != "figures/anonymous.pdf"}, data)
    for stem, before, after in (
        ("gains", b"1.483634520", b"1.383634520"),
        ("third", b"0.001164596", b"0.001364596"),
        ("d2-periods", b"-0.013229497", b"-0.014229497"),
        ("gains-56", b"0.360587056", b"0.660587056"),
    ):
        name = "results/" + stem + ".csv"
        need(before in data[name], "Absent numeric mutation")
        reject(name, paper, data | {name: data[name].replace(before, after)})
    return errors
