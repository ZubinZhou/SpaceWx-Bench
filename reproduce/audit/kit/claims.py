"""Connect arithmetic to the manuscript and reject silent edits to quantitative claims."""
from fractions import Fraction
from hashlib import sha256
import csv
import json
import re


def need(ok, description):
    if not ok:
        raise ValueError(description)


def load(path):
    return json.loads(path.read_bytes())


def rows(path):
    with path.open(encoding="utf8", newline="") as f:
        return list(csv.DictReader(f))


def compare(files, old, legacy, study, quick, labels, mode):
    inherited = set(old) - {"main.tex", "README.md", "figures/joint.pdf"}
    need(set(files) == inherited | {"main.tex", "README.md", *labels}, "Source inventory")
    need(all(files[key] == old[key] for key in inherited), "Inherited exhibit changed")
    need(set(labels) == {"audit-figure.tex", "audit-sizes.tex"}, "Exhibits")
    need(all(files[key] == labels[key] for key in labels), "New exhibit mismatch")
    main = files["main.tex"].decode()
    for chapter in ("Which observations help?", "How much of a revision survives uncertain verification?",
                    "Does more detail improve the service?"):
        marker = "\\section{" + chapter + "}"
        def body(s):
            return [line.rstrip() for line in s.split(marker)[1].split("\\section{")[0].strip().splitlines()]
        need(body(main) == body(old["main.tex"].decode()), "Existing analysis changed: " + chapter)
    need("figures/joint.pdf" not in main and all(main.count("\\input{" + name + "}") == 1 for name in labels),
         "Wrong file for the current display")
    verified = load(legacy / "article.json")["claims"]
    need(len(verified) == 25, "Check earlier claim groups")
    for tag, item in verified.items():
        need(all(anchor in main for anchor in item["anchors"]), "Lost earlier claim " + tag)
    need(quick["calendar"] == load(study / "why.json"), "Reader and small kit disagree")
    need(sha256((json.dumps(quick["reader"], sort_keys=True, indent=2)+"\n").encode()).hexdigest()
         == "78e63ffe21e968b98d7007adf634e9d89874df65b69b2d5c1bf3e7ef9cbe0f0d", "Six-task reader")
    checks = {}
    def check(key, source, *statements):
        need(key not in checks and statements, key)
        need(all(s and s in main for s in statements), "Claim mismatch " + key + " " +
             str([s for s in statements if s not in main]))
        checks[key] = dict(source=source, anchors=statements)

    def pretty(vec):
        return "(" + ",".join(map(str, vec)) + ")"
    toy = quick["synthetic"]
    for k, expected in (("opposed", None), ("aligned", 1)):
        need(toy[k]["joint"] == expected, k)
        check("two reports " + k, "quick.py", " and ".join("$"+pretty(v)+"$" for v in toy[k]["files"]))
    check("scope", "main by construction", "Only the file links changed.", "cannot support autonomous warnings.",
          "Public outcomes preclude enforced blindness.", "fixed", "archive evidence", "observed")
    data = quick["calendar"]
    check("H obstruction", "quick.py & why.json",
          f"{data['H_opposite_contributions']} dates", f"{float(data['H_best_shared_sum_sfu']):.3f}",
          f"{float(data['H_required_half_sfu']):.3f}", f"{float(data['H_sum_separate_maxima_sfu']):.3f}",
          f"{100*float(Fraction(data['individual_minimum_ratio'])):.2f}\\%")
    by = {(x["panel"], x["ratio"]): x for x in rows(study / "matched/comparison.csv")}
    need(len(by) == 75 and len(set(k[0] for k in by)) == 25, "Control grid")
    need(all(len({r[k+"_joint"] for k in ("all", "current", "zero")}) == 1 for r in by.values()),
         "Mechanism control")
    need(not any(int(v["uniform_reversal"]) for v in by.values()), "Uniform latency")
    fail = sum(not v["all_lower"] for v in by.values())
    possible = [v for v in by.values() if v["all_joint"]]
    runs = sum(int(v["successful"]) > 0 for v in possible)
    need((fail, len(possible), runs) == (31, 36, 17) and
         all(int(v["all_joint"]) > int(v["all_lower"]) for v in possible), "Settings")
    check("matched", "matched/comparison.csv", f"In {fail} of the {len(by)} settings", "Eight fail only jointly",
          f"{len(possible)} admit one history", f"Only {runs} permit", "No uniform delay suffices.",
          "225 checks share targets", "the same joint cost as full reselection")
    focus = "radio_3542_all10"
    sign = by[focus, "0.0"]
    half = by[focus, "0.5"]
    need(sign["all_joint"] == "230" and sign["all_lower"] == "209" and
         sign["uniform_best_ties"] == "10" and not int(sign["successful"]) and
         half["all_lower"] == "490" and half["all_joint"] == "", "D6 reversal")
    need(by["radio_3541_all10", "0.0"]["exposed"] == "9" and int(sign["exposed"]) == data["files"],
         "Proxy clock")
    check("strict and half", "matched/comparison.csv", f"{int(sign['ranges']):,} intervals",
          f"{half['all_lower']} late files", "only nine reports can miss", "Applying that delay uniformly gives ties.")
    first = [v for v in rows(legacy / "earlier/core/study/margins.csv") if v["scenario"] == "radio_3542_reverse_all10"]
    second = [v for v in rows(study / "matched/columns.csv") if v["key"] == focus + "_r0_all"]
    def smallest(table, key):
        need(len(table) == 10 and all(float(v["witness_gap"]) > 0 for v in table), "Unreversed witness")
        record = min(table, key=lambda v: float(v["witness_gap"]))
        return record[key], float(record["witness_gap"])
    a, b = smallest(first, "comparison"), smallest(second, "column")
    need((a[0], b[0]) == ("H21", "H45") and all(x["joint"] == "230" for x in second), "Witness labels")
    check("two minimum-cost witnesses", "earlier/core/study/margins.csv & matched/columns.csv",
          f"{a[1]:.5f} and {b[1]:.5f}", "H, 21~h", "tightest at H, 45~h")
    bounds = {(x["panel"], x["unit"]): x for x in rows(study / "size/limits.csv")}
    widths = [Fraction(v["upper_exact"]) - Fraction(v["lower_exact"]) for v in bounds.values()]
    need(len(widths) == 46 and min(widths) == 0 and max(widths) < Fraction(1, 1000), "Bracket widths")
    check("sizes", "size/limits.csv", f"Of {len(widths)} relative", f"{widths.count(0)} bounds coincide",
          "width below 0.001")
    rel, absolute = (bounds[focus, unit] for unit in ("relative", "sfu"))
    def out(v, scale):
        lower, upper = (Fraction(v[k+"_exact"]) * scale for k in ("lower", "upper"))
        return lower // 1, -((-upper) // 1)
    lo, hi = out(rel, 100000)
    need(rel["limited_by"] == "H45" and lo < hi < 50000 and
         round(100*float(rel["weakest_separate"]), 4) == round(100*float(Fraction(data["individual_minimum_ratio"])), 4),
         "Relative maximum")
    check("relative size", "size/limits.csv", f"{lo/1000:.3f}\\% and {hi/1000:.3f}\\%",
          f"{rel['files']} late files", "H at 45~h", "about 43\\%", "even with unlimited late files")
    lo, hi = out(absolute, 1000000)
    check("absolute size", "size/limits.csv", f"{lo/1e6:.6f}~sfu", f"{hi/1e6:.6f}~sfu",
          f"{float(absolute['weakest_separate']):.5f}~sfu")
    cont = load(study / "participant/exercise.json")
    panels = ["iem_2023-25", "ncei_2023-25", "iem_2026", "ncei_2026"]
    for p in panels:
        rec = bounds[p, "relative"]
        need(rec["feasible"] == rec["weakest_separate"] and rec["lower_exact"] == rec["upper_exact"],
             "Bulletin size")
    get = lambda k: {v["panel"]: v for v in cont[k]}
    need([get("coarse")[v]["joint"] for v in panels] == [4, 4, 8, 8] and
         [get("copy")[v]["joint"] for v in panels] == [4, 6, 7, 7] and
         all(get("constant")[v]["status"] == "nominal tie" for v in panels), "Participant checks")
    def total(k):
        return sum(v[k] for v in cont["coarse"])
    check("bulletins", "participant/exercise.json & size/limits.csv",
          f"{total('scheduled'):,} scheduled decisions", f"{total('candidates'):,} candidate rows",
          "Both rise from seven to eight", "lowers NCEI from six to four", "the largest fraction is unchanged",
          f"{len(cont['invalid'])} invalid inputs", f"{cont['toy_cases']} small problems")
    if mode == "replay":
        history = load(study / "stability/summary.json")
        editions = rows(study / "stability/editions.csv")
        need(len(editions) == 21 and min(float(v["minimum"]) for v in editions) > 0 and
             history["editions"] == history["positive_editions"] == 8192, "Recorded fields")
        check("editions", "stability/editions.csv & summary.json",
              f"{history['editions']:,} assignments", "quantitative optima need not be identical")
        drops = rows(study / "sensitivity/omissions.csv")
        match = [(d["first"], d["last"], d["separate"], d["shared"]) for d in drops if d["calendar"] == "fixed"
                 and (d["separate"] != "10" or d["shared"] != "0")]
        need(match == [("2024-08-12", "2024-09-08", "10", "1"), ("2024-08-12", "2024-10-06", "10", "1"),
                       ("2024-10-07", "2024-12-01", "10", "1"), ("2025-01-01", "2025-02-25", "9", "0")],
             "Omission exceptions")
        stats = load(study / "sensitivity/checks.json")["summary"]
        check("omissions", "sensitivity/omissions.csv & checks.json",
              *(f"{v['conflict']} of {v['units']}" for v in stats), "12 August--8 September 2024",
              "12 August--6 October and 7 October--1 December 2024", "1 January--25 February 2025")
        band = rows(study / "stability/bands.csv")
        for width in ("28", "56"):
            group = {v["margin"]: v for v in band if v["width"] == width}
            joint = group["joint_H"]
            includes = {key for key, v in group.items() if float(v["low"]) < 0 < float(v["high"])}
            need(len(group) == 21 and includes == {"joint_H", "separate_H21", "separate_H45", "separate_H69",
                                                  "separate_P21", "separate_P45"}, "Bands")
            check("uncertainty " + width, "stability/bands.csv", f"{float(joint['estimate']):.3f}~sfu",
                  f"[{float(joint['low']):.3f},{float(joint['high']):.3f}]", "For H and P all five separate")
        table = load(study / "intervals/summary.json")
        checkdata = load(study / "independent_stats.json")
        need([v["positions"] for v in table] == [104, 104, 150, 150, 174, 174] and
             all(v["supported"] == 154 for v in table[-2:]) and checkdata["original_hash_match"],
             "Block families")
        check("block summaries", "intervals/summary.json & independent_stats.json",
              f"{checkdata['block_rows']:,} rows", f"{checkdata['old_draws_total']:,} physical maxima",
              "104, 150 and 174", "154 support inference", "20 inactive",
              *(f"{v['critical']:.5f}" for v in table[-2:]))
        independent = load(study / "independent.json")
        need(independent["checked"] == 225 and independent["reconstructed_ridge_values"] == 24120 and
             independent["leaf_bounds"] == 1251, "Independent recovery")
    need(len(re.findall(r"\\bibitem\{", main)) == 68, "Bibliography")
    return dict(inherited_claims=len(verified), retained_inputs=len(inherited), tests=checks,
                numerical_sensitivity_checked=mode=="replay", mode=mode)


def probe(files, old, legacy, study, quick, labels, mode, doc):
    """Require detection of numerical, calendrical and scope changes before accepting a release."""
    edits = {tag: item["anchors"][0] for tag, item in doc["tests"].items()}
    edits["original"] = "The replacement contribution is identical by design."
    edits["regression"] = "Fixed saves 0.535"
    edits["joint"] = "We have no receiver log or prospective results."
    rejected = []
    for tag, phrase in edits.items():
        main = files["main.tex"].decode()
        need(phrase in main, tag)
        test = files | {"main.tex": main.replace(phrase, "ALTERED").encode()}
        try:
            compare(test, old, legacy, study, quick, labels, mode)
        except ValueError:
            rejected.append(tag)
        else:
            raise ValueError("Undetected change " + tag)
    for name in ["audit-figure.tex", "audit-sizes.tex", "conditional-fusion.tex"]:
        try:
            compare(files | {name: files[name]+b"x"}, old, legacy, study, quick, labels, mode)
        except ValueError:
            rejected.append(name)
        else:
            raise ValueError(name)
    return rejected
