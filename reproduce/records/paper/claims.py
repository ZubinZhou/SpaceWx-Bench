"""Selected paper checks against retained numerical results. No judgment of interpretation."""

from collections import Counter
import csv
import hashlib
import io
import json
import re
from zipfile import ZipFile

import evidence as ev
from evidence import check, find, one, row

FIGURES = {
    "stream-choices": "51b8a33be2acced49e7564c738f92fe4b2bf920aa133348b8fd21ae8bad5e023",
    "two-days": "e66243207a2f99590bc03e62ef4832e57c1cee089dae6751fc5070fb85cd7fd1",
    "recovery": "fc4a975727074cef8624b68e437362661c23c133d415699b2561e5f5b7ea5ded",
}


def read_csvs(path, folder, names):
    with ZipFile(path) as z:
        return {
            k: list(
                csv.DictReader(
                    io.StringIO(z.read(folder + "/" + k + ".csv").decode("utf8"))
                )
            )
            for k in names.split()
        }


def old_checks(old, dirname, source, t, ans):
    parent = json.loads((dirname / "claims.json").read_bytes())
    check(parent["checks"] == 100, "earlier edition")
    past = parent["tests"]
    earlier = read_csvs(
        old / "Transfer-tables.zip", "tables", "mae linked products years grid"
    )
    action = read_csvs(
        dirname / "us-kit/Action-tables.zip",
        "results",
        "d2-periods d2-years d2-gate1 d2-gate2 confirmation gains all-ten",
    )
    with ZipFile(old / source.name) as archive:
        for k in "conditional-fusion conditional-simul joint-action value-event six-wind six-spacecraft six-path six-x".split():
            ans["earlier/table/" + k] = [
                archive.read(k + ".tex").decode("utf8").strip()
            ]
    ans["earlier/D2/inputs"] = past["previous/Table 4"][:3]
    d2 = []
    for task, label in (
        ("Dst", "Dst (nT)"),
        ("Kp", "Kp"),
        ("entry", "Entry"),
        ("occupancy", "Presence"),
    ):
        sel = dict(old=48, new=24, target=task, menu="all")
        s = one(action, "d2-periods", **sel, period="1981-2025")
        yrs = [
            r for r in find(action, "d2-years", **sel) if 1981 <= int(r["year"]) <= 2025
        ]
        changes = Counter()
        for r in yrs:
            a, b = r["pick_scheduled"].rsplit("_", 1)
            c, d = r["pick_complete"].rsplit("_", 1)
            changes[a != c, b != d] += 1
            if task == "occupancy" and int(r["year"]) >= 1997:
                check((a, b) == (c, d), "agreement after 1996")
        check(
            len(yrs) == 45 and sum(int(r["keys"]) for r in yrs) == 130408,
            "D2 test roster",
        )
        check(int(s["changes"]) == 45 - changes[False, False], "D2 changes")
        scale = 1000 if task in ("entry", "occupancy") else 1
        d2.append(
            row(
                label,
                changes[True, False],
                changes[False, True],
                changes[True, True],
                *[f"{float(s[k]) * scale:.3f}" for k in ("scheduled", "complete")],
            )
        )
    check(d2 == past["previous/Table 5"][:4], "selection table")
    ans["earlier/D2/years"] = d2
    for width in (1, 2):
        tt = action["d2-gate" + str(width)]
        active = [r for r in tt if r["lower"]]
        check(
            len(tt) == 96
            and len(active) == 93
            and all(float(r["lower"]) <= 0 <= float(r["upper"]) for r in active),
            "annual sensitivity",
        )
    ans["earlier/D2/bands"] = [
        "93 active contrasts",
        "96 excludes zero",
        "0.00470",
        "[-0.0020,0.0114]",
    ]
    years = find(earlier, "years", pair="direction", screen="base", partial=0)
    check(
        Counter(r["result"] for r in years)
        == dict(separated=30, nonpositive=10, tie=8),
        "annual populations",
    )
    check(
        len(earlier["grid"]) == 210
        and sum(int(r["conflict"]) for r in earlier["grid"]) == 3,
        "coarse grid",
    )
    ans["earlier/panels"] = [
        "30 of 48 full years",
        "Eight tie and ten lack a positive",
        "Of 210 cells",
        "three decisions depend",
    ]
    total = 0
    for k in ev.PANELS:
        m = one(
            earlier, "mae", screen="base", panel=k, pair="direction", scope="calendar"
        )
        total += int(m["scheduled"])
        h = one(t, "solar", panel=k, scope="calendar")
        for a, b in (
            ("gain", "nominal"),
            ("paired", "active_scored"),
            ("scored", "scored"),
            ("delta2", "initial2"),
        ):
            check(m[a] == h[b], "calendar from previous edition " + k)
        first = one(earlier, "linked", screen="base", panel=k, pair="direction")
        for method, field in (
            ("date", "file"),
            ("month", "month"),
            ("month_key", "month_x"),
        ):
            f = one(t, "fields", panel=k, summary=method)
            check(
                first[field] == f["first"]
                and first["files"] == f["files"]
                and first["total2"] == f["gain2"],
                "file totals " + k,
            )
        cap = one(earlier, "linked", screen="base", panel=k, pair="capped")
        check((cap["file"] == cap["month"]) == (k == "N24"), "clipped example")
    check(total == 58161 and cap["file"] == "147", "all solar schedules")
    clip = one(
        earlier, "mae", screen="base", panel="N24", pair="capped", scope="calendar"
    )
    ans["earlier/participant"] = [
        f"{total:,} uses across five periods",
        f"saves {float(clip['gain']):.3f}~sfu",
        "147 reports to erase it",
    ]
    change = one(
        earlier,
        "products",
        pair="direction",
        scope="calendar",
        step=0,
        screen="last",
        variant="both",
    )
    ans["earlier/products"] = [
        f"from {float(change['gain0']):.3f} to {float(change['gain1']):.3f}",
        "the gain is 0.578",
        "932 of the 1,161.5",
    ]
    for pair in ("H-to-H_plus", "x-to-direction"):
        v = one(action, "confirmation", clock="recent", change=pair)
        check((v["by_cut"], v["files"]) == ("3", "985"), "capture count")
        ans["earlier/confirm/" + pair] = [
            f"${float(v['lowest_assuming']):.3f}$~sfu",
            v["additional_needed"] + " additional confirmations",
        ]
    s = one(
        action, "gains", clock="recent", change="H-to-H_plus", axis="all", value="all"
    )
    check(
        [
            s[z]
            for z in (
                "keys",
                "files",
                "mixed",
                "file_erase",
                "same_roster_erase",
                "per_lead_erase",
            )
        ]
        == ["3012", "985", "404", "220", "216", "193"],
        "whole, selective and separate",
    )
    ans["earlier/fitted"] = [
        "from 9.74 to 8.52",
        "[0.478,1.972]",
        "404 help",
        "220 and 196",
        "365 and 310",
        "220 to 216",
        "lower it to 193",
    ]
    z = one(action, "all-ten", clock="recent", year="all", scale="relative")
    check(
        0.43126
        <= float(z["attained"])
        <= float(z["ceiling"])
        <= 0.43134
        < 0.5
        < float(z["separate"]),
        "relative reversal",
    )
    ans["earlier/unstable"] = [
        r"43.126\% and 43.134\%",
        "none of the eleven individual years",
        "bands for the three-lead margin include zero",
    ]
    for label, fields in [
        ("D1 coverage", ["0.592", "1.500", "0.062", "[-0.548,3.547]"]),
        ("D3 missing speeds", ["419", "349 of 818", "1,041"]),
        ("D4 timing", ["139 days reaching Kp", "39", "45.5"]),
        ("D5 scope", ["0.575", "0.692", "0.0000266"]),
    ]:
        check(
            all(v in " ".join(past["previous/" + label]) for v in fields),
            "previous evidence " + label,
        )
        ans["earlier/" + label] = fields


def current(t, example, fast):
    main, supp = ev.displays(t)
    out = {"display/" + k: [v] for k, v in {**main, **supp}.items()}
    p = ev.GB
    f = fast["GB"]
    x = one(t, "same_loss", scope="main", last_lead=12)
    scores = [int(x[key]) / (2 * int(x["scored"])) for key in ("T_here2", "P_here2")]
    check(
        [round(v, 4) for v in scores] == f["same_days_MW"]
        and f["observed"] == int(x["scored"])
        and f["missing"] == int(x["scheduled"]) - int(x["scored"]),
        "two-day example",
    )
    check(
        len(set(x["dates"].split("/"))) == int(x["k"]) == 146 and x["exits"] == "0",
        "same losses",
    )
    out["results/common"] = [
        f"{scores[0]:.2f} MW",
        f"{-scores[1]:.2f} MW",
        "146 dates",
        f"{int(x['scored']):,} scored uses",
        f"{f['worst_MW'][0]:.2f} MW",
    ]
    check(
        all(v["coarse_TP"] == v["coarse_firstP"] == "0" for v in t["solar"]),
        "solar decisions",
    )
    check(
        all(
            v["persistent"] != v["transient"]
            and int(v["persistent"]) > int(v["singles"])
            for v in find(t, "solar", scope="triples")
        ),
        "solar thresholds",
    )
    out["results/negative"] = [
        "none of the six fixed rates",
        "No single failure fraction",
        "no clear benefit",
        "The results are retrospective",
    ]
    unknown = one(t, "unknown_peaks", last_lead=12, scope="main")
    lo = [int(unknown[k + "_nonnegative_lo2"]) for k in ("T", "P")]
    hi = [int(unknown[k + "_nonnegative_hi2"]) for k in ("T", "P")]
    den = 2 * int(unknown["scheduled"])
    check(lo[0] / den >= 18.88 and hi[1] / den <= -4.69, "completion signs")
    out["results/missing"] = [f"[{a},{b}]" for a, b in zip(lo, hi, strict=True)] + [
        "18.88 MW",
        "$-4.69$ MW",
    ]
    for q in find(t, "same_loss", last_lead=12):
        check(
            int(q["T_low2"]) > 0 and (int(q["P_here2"]) > 0) == (q["scope"] == "2023"),
            "partitions",
        )
        if q["scope"] == "2023":
            out["results/partition"] = [
                f"at least {int(q['P_here2']) / (2 * int(q['scored'])):.2f} MW",
                "three individual years",
            ]
    g = one(t, "stress", panel=p, scope="main", contract="P")
    check(int(g["initial2"]) == 1968816 and int(g["scheduled"]) == 17532, "dense gain")
    out["results/ordinary"] = [
        f"from {ev.mean(g['prior'])} to {ev.mean(g['new'])}",
        f"{int(g['scored']):,} verified uses",
        f"{int(g['interaction_pairs']):,} adjacent pairs",
    ]
    r = one(t, "path", k=17)
    check(
        int(r["emergency_damage"]) + int(r["archive_damage"]) == 1014762
        and int(r["remaining"]) == -30354,
        "holiday effect",
    )
    days = one(t, "sets", scope="main", panel=p, contract="P", k=17)["lost"].split("/")
    check(
        len(days) == 17 and days[0] == "2023-12-27" and days[-1] == "2024-01-12",
        "boundary example",
    )
    out["results/reserve"] = [
        f"{int(r['emergency_damage']):,} from emergency",
        f"{int(r['archive_damage']):,} comes from older forecasts",
        r"95\% of the damage",
        "27 December 2023 to 12 January 2024",
    ]
    out["results/iid"] = [
        ev.signed(one(t, "grid", panel=p, scope="main", contract="P", percent=5)["iid"])
        + " MW"
    ]
    for h in ("older", "seasonal"):
        r = one(t, "completions", panel="GB3", fill=h)
        d = one(t, "completions", panel=p, fill=h)
        check(
            d["reached"] == d["paired"]
            and d["diff_pairs"] == "0"
            and r["actual_first"] == "20",
            "restoring pairs",
        )
        out["results/completed/" + h] = [
            f"{int(r['paired']):,} of {int(r['reached']):,}",
            f"{int(r['diff_pairs']):,}",
            f"{int(d['reached']):,} archived",
            ("at " if h == "older" else "to ") + r["first"] + ".",
        ]
    ex = example["april"]
    w = ex["two_losses"]["witness"]
    check(
        ex["one_loss"]["same_gains"] and not ex["two_losses"]["same_gains"],
        "worked scenario",
    )
    out["results/hidden"] = [
        f"{int(ex['peak']):,} MW",
        "31,580 & 134",
        "$" + format(w["first_total_gain"], "+") + "$",
        "$" + format(w["second_total_gain"], "+") + "$",
        "April 2022 decision",
    ]
    grouped = example["deletion"]
    examples = grouped["records"]
    check(
        grouped["calendar_splits"] == len(examples) == 18
        and all(
            e["permanent"] < e["temporary"] == e["grouped_deletion"]
            and e["scores_left_at_crossing"] > 0
            for e in examples
        ),
        "deletion comparison",
    )
    dense0 = next(e for e in examples if e["panel"] == "GB12" and e["scope"] == "main")
    sparse0 = next(e for e in examples if e["panel"] == "GB3" and e["scope"] == "main")
    out["results/grouped"] = [
        "disjoint groups of uses",
        f"temporary loss ({dense0['temporary']})",
        f"permanent loss ({dense0['permanent']})",
        f"{grouped['calendar_splits']} overlapping schedules",
        f"{dense0['grouped_deletion']} deleted batches leaves {dense0['scores_left_at_crossing']:,} scored uses",
        f"the counts are {sparse0['temporary']} and {sparse0['permanent']}",
        "Every permanent-loss threshold is lower.",
    ]
    demonstration = example["envelopes"]
    tiny = demonstration["single"]
    span = demonstration["sparse"]
    curve = span["envelope"]
    for result in (tiny["envelope"], curve):
        check(
            not result["different_budgets"] and len(set(result["curve_sha256"])) == 1,
            "all minima",
        )
    delta = span["named_total_gains"][0] - span["named_total_gains"][1]
    check(delta == w["first_total_gain"] - w["second_total_gain"] == 280, "one entry")
    check(
        all(v > 0 for v in span["named_total_gains"])
        and curve["first_nonpositive"] == [20, 20],
        "sparse signs",
    )
    check(
        tiny["envelope"]["first_nonpositive"] == [0, 0]
        and tiny["named_cases"] == 2**13,
        "one use",
    )
    out["results/envelope"] = [
        f"{curve['budgets']:,} worst-case scores",
        f"{curve['verified']:,} verified sparse uses",
        f"{delta / curve['verified']:.3f} MW",
        "Both remain positive.",
        f"{span['named_total_gains'][0]:,} and {span['named_total_gains'][1]:,}",
    ]
    out["results/enumeration"] = [
        f"{tiny['named_changes']:,} disagreements among {tiny['named_cases']:,} named sets",
        f"costs {-tiny['envelope']['nominal_gains'][0]} MW",
        "First erasure remains 20.",
    ]
    for k in ("P", "fixed50"):
        z = one(t, "selection", percent=5, selection=k)
        out["results/cost/" + k] = [ev.mean(-float(z["delta_P"])) + " MW"]
    orig = one(t, "selection", percent=5, selection="ordinary")
    z = one(t, "selection", percent=5, selection="P")
    yr = one(t, "annual_choice", percent=5, selection="P")
    check(
        float(z["P"]) == float(one(t, "selection", percent=5, selection="fixed0")["P"]),
        "no policy advantage",
    )
    q5 = find(t, "choices", percent=5)
    check(
        len(q5) == 12
        and all(
            a["month"] == "50" and a["ordinary"] == "13" and a["P"] == "0" for a in q5
        ),
        "quarterly choices",
    )
    check(
        Counter(a["T"] for a in q5) == {"50": 10, "13": 2}, "two changes with recovery"
    )
    check(
        float(one(t, "selection", percent=5, selection="month")["T"])
        < float(one(t, "selection", percent=5, selection="T")["T"]),
        "next-day cost",
    )
    out["results/choice_sequence"] = [
        "the monthly rule picks the midpoint in all twelve quarters",
        "the midpoint ten times and all updates twice",
        "slightly raises next-day test error",
    ]
    out["results/selection"] = [
        ev.mean(float(z["nominal"]) - float(orig["nominal"])) + " MW",
        ev.signed(z["paired_max"]) + " MW",
        ev.mean(-float(yr["delta_P"])) + " MW",
        "1\\% quarterly limit rounds down to zero",
    ]
    a = t["audit"]["independent"]
    out["results/coverage"] = [
        f"{a['solar_budgets']:,} solar history positions",
        f"{a['stress_entries']:,} electricity stress positions",
        f"{a['validation_costs']:,} objectives",
        f"{a['frozen_choices']:,} winning choices",
    ]
    if "projection" in example:
        p = example["projection"]
        out["results/planning"] = [
            f"{p['sparse_two']['additional_keys']:,} more values",
            f"needs {p['sparse']['additional_keys']:,}",
            f"{p['dense']['saved_keys']:,} exposed keys",
        ]
    out["scope"] = [
        "15:09:54 UTC",
        "Use of Generative AI",
        "Actual delivery remains unknown.",
        "does not estimate a future risk",
        "No endorsement is implied.",
        "Retain this notice",
        "Elexon Limited copyright and database right 2026",
        "RWC Belgium, Royal Observatory of Belgium",
    ]
    return out


def verify(text, expected):
    for group, needles in expected.items():
        for v in needles:
            check(v in text, group + " " + v[:80])


def run(source, study, fast, example, prior=None, results=None):
    with ZipFile(source) as z:
        s = z.read("main.tex").decode("utf8")
        check(z.testzip() is None, "source CRC")
        for k, v in FIGURES.items():
            check(
                hashlib.sha256(z.read("figures/" + k + ".pdf")).hexdigest() == v,
                "figure " + k,
            )
    labels = re.findall(r"\\label\{(.*?)\}", s)
    check(
        len(labels) == len(set(labels))
        and set(re.findall(r"\\(?:eq)?ref\{(.*?)\}", s)) <= set(labels),
        "cross references",
    )
    cited = {k for item in re.findall(r"\\cite\{(.*?)\}", s) for k in item.split(",")}
    check(cited == set(re.findall(r"\\bibitem\{(.*?)\}", s)), "references")
    t = ev.read_tables(study)
    expected = current(t, example, fast)
    if prior is not None:
        old_checks(prior, results, source, t, expected)
    verify(s, expected)
    caught = []
    for key, needles in expected.items():
        missing = s.replace(needles[0], "[omitted]")
        try:
            verify(missing, {key: needles})
        except ValueError:
            caught.append(key)
        else:
            raise ValueError("omission undetected " + key)
    return dict(
        groups=len(expected),
        source=hashlib.sha256(s.encode()).hexdigest(),
        citations=len(cited),
        figures=FIGURES,
        expected=expected,
        omission_tests=len(caught),
    )
