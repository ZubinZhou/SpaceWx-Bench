"""Rebuild the update-study LaTeX tables and optionally verify their exact inclusion in the paper."""

import argparse
import csv
from hashlib import sha256
import json
from pathlib import Path
from zipfile import ZipFile


ERAS = {"early": "1975--84", "historical": "1997--2009", "recent": "2023--25"}
PHASES = {"kp": "2023--25", "kp-2026": "2026"}
CORE = {"Wind": r"D1 Wind $|B|$", "Dst": "D2 Dst", "psp": "D3 PSP", "solo": "D3 Solar Orbiter"}
LEADS = (24, 48, 72)


def need(test, why):
    if not test:
        raise ValueError(why)


class Reader:
    def __init__(self, root):
        self.root = root
        self.tables = {}
        self.sources = set()

    def all(self, key, **filters):
        self.sources.add(key)
        if key not in self.tables:
            with (self.root / (key + ".csv")).open(encoding="utf8", newline="") as f:
                self.tables[key] = list(csv.DictReader(f, strict=True))
        return [r for r in self.tables[key] if all(r[k] == str(v) for k, v in filters.items())]

    def one(self, key, **filters):
        hits = self.all(key, **filters)
        need(len(hits) == 1, f"Ambiguous result {key} {filters}")
        return hits[0]


def signed(value, d=3):
    return f"{float(value):+.{d}f}"


def interval(r, d=3, start="low", end="high"):
    return f"$[{signed(r[start], d)},{signed(r[end], d)}]$"


def count(x):
    return f"{int(x):,}"


def number(x, d):
    return f"{float(x):.{d}f}"


def line(cells):
    return " & ".join(str(x) for x in cells) + r"\\"


def table(tag, caption, cols, heading, body, wide=False):
    suffix = "*" if wide else ""
    width = r"\textwidth" if wide else r"\columnwidth"
    rows = [
        r"\begin{table" + suffix + "}[t]",
        r"\caption{" + caption + "}",
        r"\label{tab:" + tag + "}",
        r"\centering",
        r"\footnotesize",
        r"\setlength{\tabcolsep}{2pt}",
        r"\begin{tabular*}{" + width + r"}{@{\extracolsep{\fill}}" + cols + r"@{}}",
        r"\toprule",
        heading,
        r"\midrule",
        *body,
        r"\bottomrule",
        r"\end{tabular*}",
        r"\end{table" + suffix + "}",
    ]
    return ("\n".join(rows) + "\n").encode(), sum(r.endswith(r"\\") for r in body)


def grid(r):
    rows = []
    for task, name in CORE.items():
        line1 = [name, {"Wind": "48 h", "Dst": "3 h", "psp": "24 h", "solo": "24 h"}[task]]
        for h in LEADS:
            key = dict(task=task, lead=h, subset="all")
            a = r.one("registered/horizons", **key, method="strict")
            b = r.one("registered/horizons", **key, method="direct")
            need(a["observed"] == b["n"], "Unfilled service")
            line1.extend(
                [
                    count(a["scheduled"]) + " / " + count(a["observed"]),
                    count(a["n"]),
                    number(b["rmse_a"], 2),
                ]
            )
        rows.append(line(line1))
    rows.append(r"\midrule")
    for task, desc in [("Dst", "Dst"), ("Kp", "Kp"), ("entry", "Entry")]:
        line1 = ["D2 " + desc + " (rolling)", "3 h"]
        for h in LEADS:
            col = dict(era="recent", task=task, lead=h)
            a = r.one("rolling/horizons", **col, method="strict")
            b = r.one("rolling/horizons", **col, method="native")
            line1.extend(
                [
                    count(a["scheduled"]) + " / " + count(b["n"]),
                    count(a["n"]),
                    number(b["brier"], 4)
                    if task == "entry"
                    else number(b["rmse"], 3 if task == "Kp" else 2),
                ]
            )
        rows.append(line(line1))
    header = (
        r" & & \multicolumn{3}{c}{24 h} & \multicolumn{3}{c}{48 h} & \multicolumn{3}{c}{72 h}\\"
        + "\n"
        + r"\cmidrule(lr){3-5}\cmidrule(lr){6-8}\cmidrule(l){9-11}"
        + "\n"
        + line(["Task", "Stride"] + ["Due / obs.", "Both", "Loss"] * 3)
    )
    return table(
        "grid",
        r"Schedules at three leads. Due / obs.\ counts eligible issues and measured targets. Both requires a measurement and a strict forecast. Loss uses \emph{every measured target}, with persistence on D1 and D2 and 400~km/s on D3 as backups for the strict models above the line. Below it, rolling trees use native routing for gaps in 2023--25. Loss is RMSE (Wind and Dst in nT, speed in km/s, Kp in index units) or Brier score for entry windows ending at the stated lead. D4 uses different clocks (Table~\ref{tab:bulletins}).",
        "ll" + "rrr" * 3,
        header,
        rows,
        True,
    )


def backups(r):
    rows = []
    for task, name in CORE.items():
        info = r.one("registered/coverage", task=task, scope="aligned")
        d = r.one(
            "registered/services", task=task, scope="aligned", a="carry", b="direct", subset="total"
        )
        used = sum(int(info["verified" + str(k)]) for k in [48, 72])
        need(d["n"] == info["observed"], "Unequal support")
        rows.append(
            line(
                [
                    name.replace("D3 Solar Orbiter", "D3 SolO"),
                    count(info["n"]),
                    count(d["n"]),
                    count(used),
                    "$" + signed(d["delta"]) + "$",
                    interval(d, 2),
                ]
            )
        )
    return table(
        "reuse",
        r"Does the earlier forecast help? Compare reuse to an immediate fallback on measured targets due at $+24$~h. Used counts measured replacements. Negative RMSE changes favor reuse. Units and backups follow Table~\ref{tab:grid}.",
        "lrrrrr",
        line(["Task", "Aligned", "Obs.", "Used", r"$\Delta$", "95\\% blocks"]),
        rows,
    )


def bulletins(r):
    rows = []
    for phase, period in PHASES.items():
        if len(rows):
            rows.append(r"\midrule")
        for mode, title in [
            ("ncei", "NCEI"),
            ("restored", "Filled"),
            ("iem", "IEM"),
            ("wmo", "WMO"),
            ("wmo_5m", "WMO +5"),
        ]:
            q = dict(phase=phase, mode=mode, new=3, old=2)
            p = r.one("wire/updates", **q, cohort="paired")
            c = r.one("wire/updates", **q, cohort="complete")
            no_pairs = int(p["n"]) == 0
            show = lambda v: "$" + signed(1000 * float(v), 1) + "$"
            short = "--" if no_pairs else show(p["delta"])
            rows.append(
                line(
                    [
                        period if mode == "ncei" else "",
                        title,
                        count(p["n"]),
                        short,
                        show(c["delta"]),
                        interval({k: 1000 * float(c[k]) for k in ["low", "high"]}, 1),
                    ]
                )
            )
    return table(
        "bulletins",
        r"D4 last minus penultimate MAE, in thousandths of Kp. Pair requires both direct forecasts ($n$ bins). Full uses 8,768 or 2,184 bins. Filled restores NCEI gaps from IEM. The first three rules use printed issue times. WMO also enforces the message timestamp, with zero or five minutes of grace. Intervals refer to Full. The 2026 panel ends on 30 September.",
        "llrrrr",
        line(["Period", "Rule", "$n$", "Pair", "Full", "Full 95\\%"]),
        rows,
    )


def clock(r):
    rows = []
    for phase, period in PHASES.items():
        if rows:
            rows.append(r"\midrule")
        for j in range(4):
            a = r.one(phase + "/coverage", mode="header", cycle=j)
            b = r.one("wire/coverage", phase=phase, mode="wmo", cycle=j)
            c = r.one("wait/cycles", phase=phase, subset="all", cycle=j, minutes=1)
            rows.append(
                line(
                    [
                        period if j == 0 else "",
                        j,
                        a["hours_to_day"],
                        count(a["slots"]),
                        count(a["issued"]),
                        count(a["from_older"]),
                        count(a["constant"]),
                        count(b["issued"]),
                        count(c["direct"]),
                        count(c["new_source"]),
                        count(c["changed"]),
                        "$" + signed(c["delta"], 4) + "$",
                        interval(c, 4),
                    ]
                )
            )
    header = line(
        [
            "Panel",
            "$j$",
            "Hours",
            "Due",
            "Direct",
            "Earlier",
            "Kp 2",
            "WMO",
            "$+1$",
            "Source",
            "Value",
            r"$\Delta$",
            "95\\% interval",
        ]
    )
    return table(
        "clock",
        r"D4 cycles in time order. Hours count back from the UTC day boundary. Direct, Earlier and Kp 2 partition the NCEI service under the header rule. WMO and $+1$ count eligible IEM direct forecasts at zero and one minute of grace. Source and Value count changes from this one-minute extension. $\Delta$ is the resulting change in full-service MAE, with pointwise intervals.",
        "l" + "r" * 12,
        header,
        rows,
        True,
    )


def restoration(r):
    rows = []
    for phase, period in PHASES.items():
        if rows:
            rows.append(r"\midrule")
        for k, radius in enumerate([9, 2, 1]):
            q = dict(model="delayed", new=3, old=2, radius=radius)
            baseline = r.one(phase + "/availability", **q, budget=0)
            n = int(baseline["missing_files"])
            full = r.one(phase + "/availability", **q, budget=n)
            m = baseline["min_strict_reversal"]
            rows.append(
                line(
                    [
                        period if k == 0 else "",
                        n if k == 0 else "",
                        str(radius) if k else "All",
                        "$" + signed(full["lower"], 4) + "$",
                        "$" + signed(full["upper"], 4) + "$",
                        int(float(m)) if m else "--",
                    ]
                )
            )
    return table(
        "file-ranges",
        r"D4 gap after allowing any number of missing NCEI files to return. The radius limits each missing number around its original service at the scheduled slot. All permits $[0,9]$. Flip is the minimum number of files that could strictly reverse the full-service MAE sign, or a dash if impossible.",
        "lrrrrr",
        line(["Panel", "Gaps", "Radius", "Minimum", "Maximum", "Flip"]),
        rows,
    )


def rolling(r):
    rows = []
    for era, era_name in ERAS.items():
        if rows:
            rows.append(r"\midrule")
        for j, task in enumerate(["Dst", "Kp", "entry"]):
            v = r.one("rolling/coverage", era=era, task=task)
            out = [
                era_name if j == 0 else "",
                task.capitalize() if j == 2 else task,
                count(v["aligned"]),
                count(v["absent"]),
                count(v["from48"]),
                count(v["from72"]),
                count(v["unresolved"]),
            ]
            for i in ("persistence" if j == 0 else "climate", "native"):
                record = r.one(
                    "rolling/contrasts", era=era, task=task, a="reuse_" + i, b="now_" + i
                )
                d = (3, 4, 5)[j]
                out.extend(
                    [
                        "$" + signed(record["delta"], d) + "$",
                        interval(record, d, "block_lo", "block_hi"),
                    ]
                )
            rows.append(line(out))
    return table(
        "epochs",
        r"Rolling comparisons aligned at the newest decision. Gaps are strict abstentions. The next two columns give recoveries at each earlier lead. Left counts gaps requiring the common final fallback. Change is reuse minus no reuse. The simple fallback is persistence for Dst and the training mean for Kp or entry. Native uses the same tree with missing-value routing. Scores are RMSE or Brier. Intervals use 28-day blocks.",
        "ll" + "r" * 9,
        line(
            [
                "Years",
                "Task",
                "Aligned",
                "Gaps",
                "48 h",
                "72 h",
                "Left",
                "Simple",
                "95\\% interval",
                "Native",
                "95\\% interval",
            ]
        ),
        rows,
        True,
    )


def neural(r):
    rows = []
    for era, period in ERAS.items():
        if rows:
            rows.append(r"\midrule")
        for j, task in enumerate(["Dst", "Kp", "entry"]):
            domain = dict(era=era, task=task, lead=24, subset="aligned")
            s = [period if j == 0 else "", task if j != 2 else "Entry"]
            for method in ("conv72", "patch72"):
                key = "conv24" if method == "conv72" else "patch24"
                z = r.one("neural/contrasts", **domain, a=method, b=key)
                d = (3, 4, 5)[j]
                s.extend(
                    [
                        number(z["b_score"], d),
                        number(z["a_score"], d),
                        interval(z, d, "block_lo", "block_hi"),
                    ]
                )
            for b in ("native", "inclusive", "earlier_first"):
                a = r.one("neural/contrasts", **domain, a="conv72", b=b)
                s.append(number(a["b_score"], d))
            rows.append(line(s))
    header = (
        r" & & \multicolumn{3}{c}{Temporal convolution} & \multicolumn{3}{c}{Patched Transformer} & \multicolumn{3}{c}{Trees}\\"
        + "\n"
        + r"\cmidrule(lr){3-5}\cmidrule(lr){6-8}\cmidrule(l){9-11}"
        + "\n"
        + line(
            [
                "Years",
                "Target",
                "24 h",
                "72 h",
                r"95\% for change",
                "24 h",
                "72 h",
                r"95\% for change",
                "Native",
                "Inclusive",
                "Reuse",
            ]
        )
    )
    return table(
        "context",
        r"Does a longer history help at the same decision? The 24 and 72 h columns refer to \emph{input histories}. Each network averages three seeds. Intervals are for longer minus shorter. All use the aligned $+24$ targets (RMSE in nT or Kp units, Brier for entry). Inclusive adds incomplete training histories. Reuse tries earlier strict forecasts before native routing.",
        "ll" + "r" * 9,
        header,
        rows,
        True,
    )


def products(r):
    lines = []
    for phase, title in PHASES.items():
        q = r.one(
            "products/estimates", phase=phase, clock="header", cohort="complete", new=3, old=2
        )
        v = r.one("products/envelopes", phase=phase, new=3, old=2, budget=0)
        for name, display in [("gfz", "GFZ"), ("dgd", "NOAA")]:
            k = v[name + "_files_to_reverse"]
            lines.append(
                line(
                    [
                        title if name == "gfz" else "",
                        display,
                        "$" + signed(q[name + "_delta"], 4) + "$",
                        interval(q, 4, name + "_low", name + "_high"),
                        int(float(k)) if k else "--",
                    ]
                )
            )
    return table(
        "products",
        r"Same forecasts, two Kp products. Printed-time service MAE difference for the final update. Flip counts unrestricted missing files needed for a strict reversal at fixed verification. A dash means even all missing files cannot reverse the sign.",
        "llrrr",
        line(["Panel", "Index", "Gap", r"95\% interval", "Flip"]),
        lines,
    )


def stress(r):
    lines = []
    for radius in [9, 2, 1]:
        if lines:
            lines.append(r"\midrule")
        for i in range(3):
            v = r.one("products/stress", budget=i, radius=radius)
            need(v["denominator"] == "6552", "Stress units")
            cells = [("All" if radius == 9 else radius) if i == 0 else "", i]
            for k in [
                "gfz",
                "dgd",
                "once",
                "contiguous",
                "quarter",
                "month",
                "block",
                "daily",
                "bin",
            ]:
                cells.append("$" + str(int(v[k])) + "$")
            lines.append(line(cells + [int(float(v["min_days"])) if v["min_days"] else "--"]))
    return table(
        "stress",
        r"2026 upper bound on the last minus penultimate MAE. Divide entries from GFZ through Bin by 6,552 for Kp units. Radius constrains missing values, Files is the restoration budget. Once allows one product switch in either direction. Run allows a single contiguous interval of NOAA estimates within GFZ. The next five columns permit one choice per unit. Block uses 28 days from 1 January. Days is the fewest NOAA dates needed for a strict reversal with free daily choices.",
        "l" + "r" * 11,
        line(
            [
                "Radius",
                "Files",
                "GFZ",
                "NOAA",
                "Once",
                "Run",
                "Quarter",
                "Month",
                "Block",
                "Day",
                "Bin",
                "Days",
            ]
        ),
        lines,
        True,
    )


def probability(r):
    rows = []
    backups = []
    for later, group, year in [(False, "exceedance", "2025"), (True, "replication", "2026")]:
        defaults = set()
        for mode, name in [("header", "Printed"), ("modified", "Modified"), ("wmo", "WMO")]:
            if rows:
                rows.append(r"\midrule")
            for lead in LEADS:
                key = dict(clock=mode, lead=lead, **({"skip_days": 0} if later else {}))
                extra = {"fit": "update"} if later else {}
                cover = r.one(group + "/coverage", **key)
                both = r.one(
                    group + "/gaps", **key, scope="complete", **extra, a="joint", b="matched"
                )
                scores = [
                    r.one(group + "/scores", **key, scope="complete", **extra, method=m)
                    for m in ["matched", "bulletin_only", "joint"]
                ]
                need(
                    all(
                        t["n"] == cover["n"] and t["positive"] == cover["positive"] for t in scores
                    ),
                    "Cases",
                )
                row = [
                    year if lead == 24 and mode == "header" else "",
                    name if lead == 24 else "",
                    lead,
                    count(cover["fit_common"]),
                    count(cover["n"]),
                    count(cover["matched"]),
                    cover["positive"],
                ]
                if not int(cover["matched"]):
                    need(lead == 72, "Unpaired shorter lead")
                    defaults.update(t["brier"] for t in scores)
                row.extend(number(t["brier"], 5) if int(cover["matched"]) else "--" for t in scores)
                row.extend(
                    [
                        "$" + signed(both["delta"], 5) + "$" if both["low"] else "--",
                        interval(both, 5) if both["low"] else "--",
                        number(scores[2]["average_precision"], 3)
                        if int(cover["matched"])
                        else "--",
                    ]
                )
                rows.append(line(row))
        need(len(defaults) == 1, "The no-copy services must use the same backup")
        backups.append(number(defaults.pop(), 5))
    return table(
        "probability",
        r"Kp at least 5. February--December 2025 and January--September 2026. Base models update annually. Fit counts shared calibration cases, Due counts all test decisions, Copy counts decisions with an eligible bulletin and Pos.\ counts all verifying positives. Tree, Bulletin and Joint give full-service Brier scores under matched calibration and a common backup. Change is Joint minus Tree. AP gives joint average precision. At $+72$ no pairing is possible. All services default to the same all-target calibrated tree, scoring "
        + " and ".join(backups)
        + ", respectively.",
        "ll" + "r" * 11,
        line(
            [
                "Year",
                "Clock",
                "Lead",
                "Fit",
                "Due",
                "Copy",
                "Pos.",
                "Tree",
                "Bulletin",
                "Joint",
                "Change",
                r"95\% interval",
                "AP",
            ]
        ),
        rows,
        True,
    )


def transfer(r):
    body = []
    for clock, label in [("header", "Printed"), ("modified", "Modified"), ("wmo", "WMO")]:
        for k in (24, 48):
            kw = dict(clock=clock, lead=k, scope="complete")

            def gap(fit, skip=0, b="matched"):
                return r.one("replication/gaps", **kw, a="joint", b=b, fit=fit, skip_days=skip)

            full = gap("update")
            held = gap("hold")
            recent = gap("update", 3)
            msg = gap("update", b="bulletin_only")
            refit = r.one("replication/retraining", **kw, skip_days=0, method="joint_minus_matched")
            need(
                abs(float(full["delta"]) - float(held["delta"]) - float(refit["delta"])) < 2e-12,
                "Difference in differences",
            )
            need(int(full["n"]) - 24 == int(recent["n"]), "First three days")

            def pair(row):
                return [signed(row["delta"], 5), interval(row, 5)]

            body.append(
                line(
                    [
                        label if k == 24 else "",
                        k,
                        *pair(held),
                        *pair(refit),
                        *pair(recent),
                        *pair(msg),
                    ]
                )
            )
    return table(
        "transfer",
        r"January--September 2026. Brier differences and paired 95\% intervals over all issues. Held gives Joint minus Tree with the 2025 base models. Update effect is the same contrast with 2026 models minus Held on identical dates. From 4 Jan uses the updated models but excludes the first 24 issues at each lead. Against bulletin gives Joint minus Bulletin for updated models on the original dates. All use fixed February 2025 calibration. At 72 h each contrast is identically zero by construction.",
        "lrrcrcrcrc",
        line(
            [
                "Clock",
                "h",
                "Held",
                "Interval",
                "Update effect",
                "Interval",
                "From 4 Jan",
                "Interval",
                "Against bulletin",
                "Interval",
            ]
        ),
        body,
        True,
    )


def flares(r):
    rows = []
    for phase, name in [("2023-25", "2023--25"), ("2026", "2026")]:
        if rows:
            rows.append(r"\midrule")
        for mode, label in [
            ("wmo_5", "WMO +5"),
            ("wmo_0", "WMO"),
            ("header", "Printed"),
            ("modified_5", "Modified +5"),
        ]:
            s = dict(period=phase, clock=mode, new=3, old=2)
            shared = r.one("flare/changes", **s, backup="direct")
            all_days = r.one("flare/changes", **s, backup="0.05")
            bounds = r.one("flare/bounds", **s, backup="0.05")
            need(all_days["n"] == bounds["n"], "D5 roster")
            fmt = lambda row, a, b: interval(row, 5, a, b)
            rows.append(
                line(
                    [
                        name if mode == "wmo_5" else "",
                        label,
                        count(all_days["n"]),
                        all_days["positive"],
                        count(shared["n"]),
                        all_days["source_changes"],
                        all_days["changed"],
                        number(all_days["older"], 5),
                        number(all_days["newer"], 5),
                        "$" + signed(all_days["delta"], 5) + "$",
                        fmt(all_days, "low", "high"),
                        fmt(bounds, "minimum", "maximum"),
                    ]
                )
            )
    return table(
        "flares",
        r"D5. Probability of a day with an X1 or larger catalogued flare. Pos.\ counts such days. Pair counts days with both direct updates. Source and Value count changes between complete services. Old and New are complete Brier scores at the final two decisions, defaulting to 5\% if no copy is eligible. We contrast time-block sampling intervals with the range when one shared binary outcome can vary on each day with uncertain catalog evidence. Printed and Modified use NCEI. WMO uses IEM. A suffix of $+5$ allows five minutes.",
        "ll" + "r" * 10,
        line(
            [
                "Period",
                "Clock",
                "Days",
                "Pos.",
                "Pair",
                "Source",
                "Value",
                "Old",
                "New",
                "Change",
                r"95\% interval",
                "Catalog range",
            ]
        ),
        rows,
        True,
    )


def joint(r):
    rows = []
    for phase, year in [("2023-25", "2023--25"), ("2026", "2026")]:
        for label in ["gfz", "dgd"]:
            if rows:
                rows.append(r"\midrule")
            for j, i in [(1, 0), (2, 1), (3, 2), (3, 0)]:
                args = dict(period=phase, product=label, new=j, old=i)
                raw = r.one("shared/recovery", **args, domain="full")
                n = int(raw["n"])
                x, y = int(raw["kp_sum"]), int(raw["flare_sum"])
                need(x and y, "Nonzero baseline")
                cells = [
                    year,
                    label.upper(),
                    f"{j} vs {i}",
                    "$" + signed(x / (24 * n), 4) + "$",
                    "$" + signed(y / (10000 * n), 5) + "$",
                ]
                for domain in ("full", "restricted"):
                    query = dict(**args, domain=domain)
                    bounds = r.one(
                        "shared/joint",
                        **query,
                        kp_sign=-1 if x > 0 else 1,
                        flare_sign=-1 if y > 0 else 1,
                    )
                    need(bounds["shared_time"] == bounds["shared_set"], "Report extra timing cost")
                    for k in ("kp_only", "flare_only", "shared_time"):
                        v = bounds[k]
                        if v and k == "shared_time" and v != bounds["independent"]:
                            v = r"\textbf{" + v + "}"
                        cells.append(v or ("--" if phase == "2026" else "$>8$"))
                rows.append(line(cells))
    return table(
        "shared",
        r"Two tasks in one file. The first two gaps are the complete NCEI printed-time service contrasts. K and F are the minimum files needed to reverse the respective Kp MAE and flare Brier signs. Both requires both reversals in the same archive. Bold counts exceed the larger separate minimum. In 2026 dashes exclude reversals even with both absent files. Restricted values lie within one Kp unit or ten percentage points of the original service at that slot.",
        "lll" + "r" * 8,
        line(
            [
                "Period",
                "Kp",
                "Cycles",
                r"$\Delta$ MAE",
                r"$\Delta$ Brier",
                r"\multicolumn{3}{c}{Full domain}",
                r"\multicolumn{3}{c}{Restricted}",
            ]
        )
        + "\n"
        + r"\cmidrule(lr){6-8}\cmidrule(lr){9-11}"
        + "\n"
        + line(["", "", "", "", "", "K", "F", "Both", "K", "F", "Both"]),
        rows,
        True,
    )


def history(r):
    rows = []
    for task, label in (("D4", "gfz"), ("D5", "science")):
        if rows:
            rows.append(r"\midrule")
        for period in ("2025", "2026"):
            for mode, name in [("header", "Printed"), ("modified_5", "Modified")]:
                key = dict(task=task, labels=label, period=period, cycle=3, clock=mode)
                n = r.one("learning/coverage", **{k: v for k, v in key.items() if k != "labels"})
                cells = [task, period, name, count(n["scheduled"]), n["revised"]]
                for prefix in ("", "tree_"):
                    a, b = prefix + "history", prefix + "timing"
                    z = r.one("learning/comparisons", **key, first=a, second=b)
                    s = r.one("learning/scores", **key, method=b)
                    h = r.one("learning/scores", **key, method=a)
                    need(
                        z["scored"] == n["scheduled"]
                        and z["revised"] == n["revised"]
                        and abs(
                            float(z["brier_difference"]) - float(h["brier"]) + float(s["brier"])
                        )
                        < 1e-10,
                        "Matched history",
                    )
                    if not prefix:
                        cells.insert(4, s["positives"])
                    cells.extend(
                        [
                            number(s["brier"], 5),
                            "$" + signed(z["brier_difference"], 5) + "$",
                            interval(z, 5, "lower", "upper"),
                        ]
                    )
                rows.append(line(cells))
    return table(
        "history",
        r"Do archived numbers help beyond the latest value and availability? Final decision. D4 predicts Kp at least 5 against GFZ. D5 predicts a GOES X1+ day. Rev.\ counts targets with distinct eligible forecasts. Base is the timing model's Brier score. Changes are history minus timing with paired 95\% block intervals. Modified requires both printed and HTTP timestamps with five minutes of grace. Tests start on 3 February in 2025 and stop on 30 September in 2026.",
        "lll" + "r" * 9,
        line(
            [
                "Task",
                "Year",
                "Clock",
                "Cases",
                "Pos.",
                "Rev.",
                r"\multicolumn{3}{c}{Logistic regression}",
                r"\multicolumn{3}{c}{Histogram boosting}",
            ]
        )
        + "\n"
        + r"\cmidrule(lr){7-9}\cmidrule(lr){10-12}"
        + "\n"
        + line([""] * 6 + ["Base", "Change", r"95\% interval"] * 2),
        rows,
        True,
    )


def dispatch(r):
    rows = []
    for era, year in [("early", "2010--22"), ("middle", "2023--25"), ("late", "2026")]:
        if rows:
            rows.append(r"\midrule")
        for clock, name in (("2345", "23:45"), ("0000", "00:00")):
            key = dict(period=era, deadline=clock, backup="RSGA")
            t = r.one("dispatch/services", **key, days=1, clock="printed", subset="all")
            cells = [
                year,
                name,
                count(t["n"]),
                t["reused"],
                t["changed"],
                t["active"],
                number(t["rmse_immediate"], 3),
                "$" + signed(t["rmse_difference"], 3) + "$",
                interval(t, 3, "lower", "upper") if t["lower"] else "--",
            ]
            for m in (1, 5):
                z = r.one("dispatch/delays", **key, minutes=m, horizons=24)
                need(
                    z["n"] == t["n"] and int(t["net_squares"]) == int(z["base_sum"]),
                    "Unmatched service contrast",
                )
                cells.append(interval(z, 3, "lower", "upper"))
            rows.append(line(cells))
    return table(
        "dispatch",
        r"Daily Ap. Final decision, reuse of an older Australian forecast versus direct fallback to the US report. Used counts older predictions, Changed counts different values and Blocks counts affected time blocks. Base is direct fallback RMSE. Dashes indicate inadequate support for the sampling interval. The two rightmost columns bound the change in \emph{mean squared error} with extra delivery delay of up to one or five minutes per Australian dispatch.",
        "ll" + "r" * 9,
        line(
            [
                "Period",
                "UTC",
                "Days",
                "Used",
                "Changed",
                "Blocks",
                "Base",
                r"$\Delta$ RMSE",
                r"95\% interval",
                "1 min",
                "5 min",
            ]
        ),
        rows,
        True,
    )


def vintage(r):
    rows = []
    for task, dec in (("D4", 5), ("D5", 6)):
        for period in ("2023-25", "2026"):
            for a, b, arm in [
                ("dual", "first", "Dual $-$ first"),
                ("dual", "ncei", "Dual $-$ NCEI"),
                ("latest", "first", "Latest $-$ first"),
            ]:
                attrs = dict(task=task, period=period, minutes=5, cycle=3, a=a, b=b)
                s = r.one("vintages/contrasts", **attrs, support="complete")
                q = r.one("vintages/ranges", **attrs, omit="none")
                need(
                    s["n"] == q["scheduled"]
                    and s["changed_from_backup"] == q["extra"]
                    and abs(float(s["delta"]) - float(q["default"])) < 1e-13,
                    "Policy gap",
                )
                rows.append(
                    line(
                        [
                            task,
                            period.replace("-", "--"),
                            arm,
                            count(s["n"]),
                            count(s["changed_object"]),
                            count(s["changed_cycle"]),
                            count(q["extra"]),
                            count(s["changed_value"]),
                            s["active_blocks"],
                            "$" + signed(s["delta"], dec) + "$" if float(s["delta"]) else "0",
                            interval(s, dec) if s["low"] else "--",
                            f"{int(s['hits_delta']):+d}/{int(s['false_alarms_delta']):+d}"
                            if int(s["hits_delta"]) or int(s["false_alarms_delta"])
                            else "0/0",
                        ]
                    )
                )
    return table(
        "vintage",
        r"Two archives at the last decision with five minutes of grace. Object counts changes of file and Slot counts changes of nominal source, both including replacements of backup (Added). Value counts different predictions and Blocks counts 28-day blocks with changes. The gap is in Kp MAE (D4) or Brier score (D5). Dashes indicate too few blocks. H/FA gives changes in hits and false alarms at Kp 5 or probability 0.10.",
        "lll" + "r" * 9,
        line(
            [
                "Task",
                "Period",
                "Contrast",
                "Targets",
                "Object",
                "Slot",
                "Added",
                "Value",
                "Blocks",
                "Gap",
                r"95\% interval",
                "H/FA",
            ]
        ),
        rows,
        True,
    )


def warnings(r):
    rows = []
    eras = {"early": "1976--84", "historical": "1998--2009", "recent": "2024--25"}
    for era, label in eras.items():
        for h in LEADS:
            key = dict(era=era, end_h=h)

            def service(name="native", cooldown=24):
                return r.one("entry/services", **key, service=name, cooldown_h=cooldown)

            raw, now, reuse = service(cooldown=0), service(), service("reuse_native")
            pair = r.one(
                "entry/contrasts",
                **key,
                a="reuse_native",
                b="native",
                metric="recall_6h",
                a_cooldown=24,
                b_cooldown=24,
            )
            need(
                now["events"]
                == pair["n"]
                == raw["events"]
                == reuse["events"]
                == now["full_opportunity"],
                "Entry count",
            )
            if h == 72:
                need(
                    pair["changed"] == "0" and pair["low_27"] == pair["high_27"] == "",
                    "No earlier warning",
                )
            rows.append(
                line(
                    [
                        label,
                        h,
                        count(now["events"]),
                        count(raw["positive_messages"]),
                        count(raw["hits"]),
                        count(now["hits"]),
                        now["first_median"],
                        count(now["hits_6h"]),
                        count(now["false_alarms"]),
                        count(reuse["hits_6h"]),
                        count(reuse["false_alarms"]),
                        "$" + signed(pair["delta"]) + "$" if float(pair["delta"]) else "0",
                        interval(pair, 3, "low_27", "high_27") if pair["low_27"] else "---",
                    ]
                )
            )
    return table(
        "entry-alerts",
        r"Distinct Dst entries. Raw gives correctly flagged windows (W) and distinct hits (H) before suppression for the current native tree. The other columns use a 24 h cooldown. Lead is the median actual warning time in hours among hits. T counts entries with at least 6 h of warning and F counts false messages. $\Delta$ is reuse minus current T divided by entries with a paired 27-day block interval. At 72 h reuse is impossible.",
        "lrrrrrrrrrrrr",
        r" & & & \multicolumn{2}{c}{Raw} & \multicolumn{4}{c}{Current} & \multicolumn{2}{c}{Reuse} & \multicolumn{2}{c}{Timely recall}\\"
        "\n" + r"\cmidrule(lr){4-5}\cmidrule(lr){6-9}\cmidrule(lr){10-11}\cmidrule(lr){12-13}"
        "\n"
        + line(
            [
                "Test",
                "End (h)",
                "Entries",
                "W",
                "H",
                "H",
                "Lead",
                "T",
                "F",
                "T",
                "F",
                r"$\Delta$",
                "95\\% interval",
            ]
        ),
        rows,
        wide=True,
    )


def contribution(r):
    labels = dict(
        header="Printed",
        modified_5="Modified +5",
        wmo_0="WMO",
        wmo_1="WMO +1",
        wmo_5="WMO +5",
        wmo_60="WMO +60",
    )
    rows = []
    for j, period in enumerate(PHASES.values()):
        if j:
            rows.append(r"\midrule")
        for i, (clock, name) in enumerate(labels.items()):
            fields = [period if not i else "", name]
            for task, n in [("D4", 4), ("D5", 5)]:
                key = dict(task=task, period=period.replace("--", "-"), clock=clock, old=2, new=3)
                a, b, c = [
                    r.one("increment/effects", **key, effect=e)
                    for e in ("total", "late", "scheduled")
                ]
                need(
                    abs(float(a["delta"]) - float(b["delta"]) - float(c["delta"])) < 2e-12,
                    "Loss decomposition",
                )
                fields.extend(
                    [
                        "$" + signed(x["delta"], n) + "$" if float(x["delta"]) else "0"
                        for x in (a, b, c)
                    ]
                )
                fields.extend([interval(c, n) if c["low"] else "---", count(c["changed"])])
            rows.append(line(fields))
    group = line(
        ["", "", r"\multicolumn{5}{c}{D4 Kp MAE}", r"\multicolumn{5}{c}{D5 flare Brier score}"]
    )
    sub = line(["Period", "Clock"] + ["Total", "Late", "New", "95\\% for New", "Changed"] * 2)
    return table(
        "increment",
        r"Contribution of the final bulletin. Total compares consecutive services. Late admits earlier slots that became available between deadlines. New admits the final slot at the same deadline, after accepting these older reports. Changed counts numerical changes in this last step. We omit intervals when fewer than two blocks change value. WMO uses IEM. Printed and Modified use NCEI. A suffix gives minutes of grace.",
        "ll" + "r" * 10,
        group + "\n" + r"\cmidrule(lr){3-7}\cmidrule(lr){8-12}" + "\n" + sub,
        rows,
        wide=True,
    )


def streams(r):
    body = []
    for segment, name in (("test_a", "2001--04"), ("test_b", "2011--13"), ("test_c", "2019--20")):
        common = dict(segment=segment, lead=24)
        row = r.one("streams/overlap", **common, feed_a="M45", feed_b="O", set="recoverable")
        score = r.one(
            "streams/contrasts",
            **common,
            feed_a="M45",
            feed_b="O",
            labels="MagNet",
            backup="native",
        )
        paired = r.one(
            "streams/contrasts",
            **common,
            feed_a="PM",
            feed_b="PO",
            labels="MagNet",
            backup="native",
        )
        one = r.one(
            "streams/contrasts", **common, feed_a="M1", feed_b="O", labels="MagNet", backup="native"
        )
        n, m, o, b, union = [int(row[k]) for k in ("n", "a", "b", "both", "either")]
        need(b + union == m + o and max(m + o - n, 0) <= b <= min(m, o), "Recovery sets")
        need(
            abs(float(score["change_a"]) - float(score["change_b"]) - float(score["gap"])) < 1e-10,
            "Feed difference",
        )
        body.append(
            line(
                [
                    name,
                    count(n),
                    count(m),
                    count(o),
                    count(b),
                    number(m * o / n, 1),
                    number(100 * b / union, 1),
                    *["$" + signed(score[k]) + "$" for k in ("change_a", "change_b", "gap")],
                    interval(score),
                    "$" + signed(paired["gap"]) + "$",
                    "$" + signed(one["gap"]) + "$",
                ]
            )
        )
    return table(
        "streams",
        r"Aligned $+24$ h Dst decisions. Counts M and O give the decisions on which an earlier forecast can replace a missing update with MagNet (45-minute rule) and OMNI2 inputs. Both counts the intersection. Ref. is its mean size over all circular shifts. $J$ is the intersection as a percentage of the union. $\Delta$ gives the RMSE change from reuse versus native routing in nT with challenge labels. The last two columns repeat the M minus O contrast using matched training dates or a one-minute admission rule for M.",
        "l" + "r" * 12,
        line(
            [
                "Test",
                "Issues",
                "M",
                "O",
                "Both",
                "Ref.",
                r"$J$ (\%)",
                r"$\Delta_\mathrm{M}$",
                r"$\Delta_\mathrm{O}$",
                "M $-$ O",
                r"95\% interval",
                "Matched",
                "1 min",
            ]
        ),
        body,
        wide=True,
    )


def mixing(r):
    body = []
    for era, phase in ERAS.items():
        for key, base in (("persistence", "Persist"), ("native", "Native")):
            filters = dict(era=era, task="Dst", base=key, a="aligned", weight="0.5")
            curve = r.one("blend/curves", era=era, task="Dst", base=key, a="aligned", b="now")
            row = [phase, base, count(curve["eligible"])]
            for baseline in ("now", "mean", "shifted"):
                contrast = r.one("blend/mixtures", **filters, b=baseline)
                row.extend(
                    [signed(contrast["delta"], 4), interval(contrast, 4, "block_lo", "block_hi")]
                )
            row.extend([signed(curve["left_limit"], 2), signed(curve["d"], 2)])
            body.append(line(row))
    return table(
        "mixing",
        r"Fixed mixtures on aligned rolling Dst targets. On $U$ use half the earlier forecast for this target and half the current fallback. Report service RMSE differences in nT against the unmodified fallback, an equal blend with the earlier training mean, and an equal blend with the same issue's forecast for a day earlier. Intervals use 28-day blocks. The last columns give limiting and full-weight squared-loss contrasts divided by weight (nT$^2$), relative to the unmodified fallback.",
        "llr" + "rr" * 4,
        line(
            [
                "Period",
                "Fallback",
                r"$|U|$",
                "Current",
                "Interval",
                "Mean",
                "Interval",
                "Shift",
                "Interval",
                r"$D-Q$",
                r"$D$",
            ]
        ),
        body,
        True,
    )


def eras(r):
    body = []
    for variant, task, precision in [("Kp", "Kp", 4), ("flux", "R3+", 5)]:
        for key, period in [
            ("2013-19", "2013--19"),
            ("2020-22", "2020--22"),
            ("2023-25", "2023--25"),
            ("2026Q1-Q3", "2026"),
        ]:
            m = dict(period=key, clock="wmo_5", old=2, new=3, variant=variant)
            pair = r.one("decade/changes", **m, effect="direct")
            full = r.one("decade/changes", **m, effect="total")
            slot = r.one("decade/changes", **m, effect="scheduled")
            alternative = r.one(
                "decade/changes",
                period=key,
                clock="wmo_5",
                old=2,
                new=3,
                variant=("integer" if variant == "Kp" else "scale"),
                effect="total",
            )
            row = [
                task,
                period,
                count(full["n"]),
                count(full["positive"]),
                count(pair["n"]),
                count(pair["changed"]),
                count(full["changed"]),
            ]
            if int(pair["n"]):
                row.extend(
                    [
                        signed(full["delta"], precision),
                        interval(full, precision),
                        signed(slot["delta"], precision),
                        count(alternative["changed"]),
                        signed(alternative["delta"], precision),
                    ]
                )
            else:
                need(int(full["changed"]) == 0, "Verify direct pairs")
                row.extend(["--"] * 5)
            body.append(line(row))
        if variant == "Kp":
            body.append(r"\midrule")
    return table(
        "eras",
        r"IEM coverage and sensitivity to product conventions. Use both stamps plus five minutes of grace for the final two decisions. For the first time series $n$ counts bins and loss is Kp MAE. For the second $n$ counts days and loss is Brier. Pos.\ uses the original outcome. Pairs have two timely issues. Rev.\ counts changed pairs. All counts complete-service changes. Gap compares complete services and Slot isolates the new issue at the same deadline. Alt.\ counts changes and gives the gap after rounding forecast Kp or rescaling older GOES peak fluxes. Dashes mark the period without IEM copies. In 2026 the calendar ends on 30 September.",
        "llrrrrrrrrrr",
        line(
            [
                "Task",
                "Period",
                r"$n$",
                "Pos.",
                "Pairs",
                "Rev.",
                "All",
                "Gap",
                "Interval",
                "Slot",
                "Alt.",
                "Alt. gap",
            ]
        ),
        body,
        True,
    )


def continuity(r):
    body = []
    focus = dict(task="Dst", fallback="native")
    for span in [
        "1980-84",
        "1985-96",
        "1997-2009",
        "2010-22",
        "2023-25",
        "2026",
        "added",
        "1980-2025",
    ]:
        if span == "added":
            body.append(r"\midrule")
        m = dict(**focus, period=span)
        row = r.one("continuity/contrasts", **m, a="both", b="learn_mean")
        old = r.one("continuity/contrasts", **m, a="replace", b="immediate")
        base = r.one("continuity/services", **m, method="immediate")
        col = lambda r: interval(r, 4) if r["low"] else "--"
        body.append(
            line(
                [
                    "Added" if span == "added" else span.replace("-", "--"),
                    count(row["n"]),
                    count(int(row["use48"]) + int(row["use72"])),
                    number(base["score"], 3),
                    signed(old["delta"], 4),
                    col(old),
                    row["active_years"] + "/" + row["years"],
                    signed(row["delta"], 4) if float(row["delta"]) else "0",
                    col(row),
                    interval(row, 4, "year_low", "year_high") if row["year_low"] else "--",
                ]
            )
        )
    return table(
        "continuous",
        r"D2 Dst at $+24$ h on triples contained within calendar years. The current service uses native routing. "
        r"Replace gives the RMSE change in nT for full substitution on $U$. Learned gives the change from allowing "
        r"past predictions in addition to the current service and the older fit's training mean. Active counts years "
        r"with a change in total loss for that comparison. Added pools the 1985--96 and 2010--22 tests. "
        r"Intervals resample 28-day blocks or whole years. The learned services coincide in 2023--25 and in January--September 2026.",
        "lrrr rcrrcc".replace(" ", ""),
        line(
            [
                "Tests",
                "Aligned",
                "$|U|$",
                "Current",
                "Replace",
                "Blocks",
                "Active",
                "Learned",
                "Blocks",
                "Years",
            ]
        ),
        body,
        True,
    )


def yearly(r):
    body = []
    for period, label in [("1975-2025", "1975--2025"), ("2026", "2026")]:
        if body:
            body.append(r"\midrule")
        for k in LEADS:
            kw = dict(period=period, lead=k)
            for t in ("Dst", "Kp", "entry"):

                def get(m):
                    return r.one("continuity/annual_leads", **kw, task=t, model=m)

                strict = get("strict")
                metric = "brier" if t == "entry" else "rmse"
                d = 5 if t == "entry" else 3
                body.append(
                    line(
                        [
                            label if k == 24 and t == "Dst" else "",
                            str(k),
                            t if t != "entry" else "Entry",
                            count(strict["scheduled"]),
                            count(strict["n"]),
                            number(strict[metric], d),
                            *[
                                number(get(m)[metric], d)
                                for m in ("native", "inclusive", "linear", "climate")
                            ],
                            count(get("native")["positive"]) if t == "entry" else "--",
                        ]
                    )
                )
            if k != 72:
                body.append(r"\midrule")
    return table(
        "yearly",
        r"Annual D2 experiments pooled across 1975--2025 and separately for January--September 2026 before aligning different issues. "
        r"Strict scores cover only issued forecasts. All other columns use every scheduled issue, including those with incomplete inputs. "
        r"Report Dst RMSE (nT), Kp RMSE and entry Brier score. The linear model sees Dst history alone. "
        r"Positive counts overlapping windows on the full grid. Entry leads refer to the end of the window.",
        "lrlrrrrrrrr",
        line(
            [
                "Period",
                "Lead",
                "Target",
                "Scheduled",
                "Issued",
                "Strict",
                "Native",
                "Inclusive",
                "Linear",
                "Mean",
                "Positive",
            ]
        ),
        body,
        True,
    )


def evenings(r):
    body = []
    for period in ("2023-25", "2026"):
        key = dict(clock="modified", period=period, task="Kp", evening=30)
        for c, name in [(3, "Two days"), (6, "One day")]:
            m = dict(**key, cycle=c)
            early = r.one("seven/changes", **m, effect="late")
            slot = r.one("seven/changes", **m, effect="scheduled")
            total = r.one("seven/changes", **m, effect="total")
            coarse = r.one(
                "seven/ap",
                period=period,
                clock="modified",
                evening=30,
                cycle=c,
                effect="coarsened_latest_minus_latest",
            )
            body.append(
                line(
                    [
                        period.replace("-", "--"),
                        name,
                        count(slot["n"]),
                        count(slot["switched"]),
                        count(slot["changed"]),
                        signed(total["delta"], 4),
                        signed(early["delta"], 4),
                        signed(slot["delta"], 4),
                        interval(slot, 4),
                        signed(coarse["delta"], 3),
                        interval(coarse),
                    ]
                )
            )
    return table(
        "evenings",
        r"Adding a 22:30 deadline to the twice-daily schedule. The evening check is one or two UTC dates before the target. "
        r"Both printed and modification times must pass. Total Kp MAE change from the afternoon comprises late reports "
        r"and the new evening issue (slot). Count changes of source and value due to this issue alone. "
        r"Last columns give the daily Ap MAE change from rounding each Kp prediction to an integer before conversion.",
        "llrrrrrrcrc",
        line(
            [
                "Period",
                "Issue",
                "Bins",
                "Source",
                "Value",
                "Total",
                "Late",
                "Slot",
                "Interval",
                "Ap",
                "Interval",
            ]
        ),
        body,
        True,
    )


def constraint(r):
    body = []
    for study, name in (
        ("daypre", "daypre"),
        ("RSGA", "RSGA"),
        ("paired_daypre", "Matched daypre"),
        ("paired_RSGA", "Matched RSGA"),
        ("missing", "Missing"),
    ):
        if study in ("paired_daypre", "missing"):
            body.append(r"\midrule")
        for p in ["2023-25", "2026", "combined"] if study in ("daypre", "RSGA") else ["combined"]:
            d = r.one("inverse/panels", period=p, study=study, lag="all")
            body.append(
                line(
                    [
                        name,
                        "Both" if p == "combined" else p.replace("-", "--"),
                        count(d["n"]),
                        count(d["coherent"]) if d["coherent"] else "--",
                        d["box_ordered"],
                        d["better"],
                        d["worse"],
                        d["ordered_targets"],
                        d["beyond_8"],
                        d["false_tie"] or "--",
                        d["false_reversed"] or "--",
                        d["alarm_yes"],
                        d["alarm_no"],
                    ]
                )
            )
    return table(
        "constraint",
        r"Conceal the evening Kp path, keeping a contemporaneous planetary Ap forecast from the 3-day Space Weather Predictions (daypre) or RSGA. "
        r"Fit counts exact aggregate matches. Box counts strict comparisons identified using independent per-bin projections. "
        r"Under the joint constraint count strict MAE gains, losses, distinct targets among them, and margins above $1/3$ Kp. "
        r"Errors are ties or opposite rankings after unmasking. Yes and No count days on which a forecast of Kp at least 5 in some bin is forced or impossible. "
        r"Matched rows use identical file dates and targets. Missing denotes actual gaps with the alternate daily forecast.",
        "llrrrrrrrrrrr",
        line(
            [
                "Source",
                "Years",
                "Paths",
                "Fit",
                "Box",
                "Gain",
                "Loss",
                "Dates",
                r"$>1/3$",
                "Ties",
                "Opp.",
                "Yes",
                "No",
            ]
        ),
        body,
        True,
    )


def crossclock(r):
    body = []
    for period in ["2013-19", "2020-22", "2023-25", "2026"]:
        key = dict(product="DAYPRE", choice="first", period=period, skip=0)
        pair = [r.one("evening/cycles", **key, study="triple", slot=t) for t in ["E2", "M1"]]
        a, b = pair
        need(a["n"] == b["n"] and a["events"] == b["events"], "Unequal support")
        row = [period.replace("-", "--"), count(a["days"]), a["positive"], count(a["n"])]
        row += [v["changes"] if int(a["n"]) else "--" for v in pair]
        for h in LEADS:
            x = r.one("evening/midnight", **key, study="all-twice", slot=h)
            t = r.one("evening/coverage", **key, slot=f"twice-{h}")
            need(x["n"] == a["days"] == t["days"], "Incomplete schedule")

            def scale(k):
                return signed(1000 * float(x[k]), 2)

            row.append(f"${scale('delta')}\\ [{scale('low')},{scale('high')}]$")
        body.append(line(row))
    return table(
        "crossclock",
        r"D5 at seven issue times and three fixed deadlines, using the first DAYPRE. Count X1+ days and, on matched triples, numerical changes from afternoon to evening (E) and evening to next morning (M). "
        r"On all scheduled days compare the combined service to twice daily at each lead to the \emph{end} of the target day. Negative favors adding evenings. Brier gaps and paired intervals are multiplied by 1,000. The twice-daily service always uses 5\% at 72~h and also at 24 and 48~h in 2020--22.",
        "lrrrrrrrr",
        line(["Years", "Days", "X1+", "Triples", "E", "M", "24 h", "48 h", "72 h"]),
        body,
        True,
    )


def editions(r):
    body = []
    for scope, group in [("available", "Known"), ("gap", "Gap")]:
        for field, name in [("all", "All"), ("seen", "With"), ("new", "Without")]:
            if body:
                body.append(r"\midrule")
            for choice in ("first", "latest"):
                a = r.one(
                    "wire-constraints/selection",
                    period="all",
                    scope=scope,
                    field=field,
                    choice=choice,
                )
                body.append(
                    line(
                        [
                            group,
                            name,
                            choice,
                            count(a["n"]),
                            count(a["coherent"]) if a["coherent"] else "--",
                            a["box"],
                            a["better"],
                            a["worse"],
                            a["large"],
                            a["false"] or "--",
                            a["reversed"] or "--",
                            a["contradicted_files"] or "--",
                        ]
                    )
                )
    return table(
        "editions",
        r"Planetary Ap in the earliest or latest DAYPRE by 22:30. Stratify by whether NCEI also has daypre. "
        r"Fit counts paths satisfying the identity. Box, gains, losses and margins have the same meaning as in Table~\ref{tab:constraint}. Errors include ties and reversals (Rev.). Files counts distinct issues with at least one error. "
        r"For the 807 gaps the claimed orders depend on unverified assumptions. Even where counts match, the underlying ranges can differ.",
        "lllrrrrrrrrr",
        line(
            [
                "Path",
                "NCEI",
                "Copy",
                "Paths",
                "Fit",
                "Box",
                "Gain",
                "Loss",
                r"$>1/3$",
                "Errors",
                "Rev.",
                "Files",
            ]
        ),
        body,
        True,
    )


def daily_peak(r):
    body = []
    for p, text in [("2023-25", "2023--25"), ("2026", "2026"), ("2026-Jan28", "2026 (28 Jan+)")]:
        if body:
            body.append(r"\midrule")
        for h in (72, 48, 24):
            key = dict(period=p, lead_h=h, version="latest", truth="GFZ", support="service")
            x = {
                s: r.one("outlook/daily", policy=s, **key)
                for s in ("weekly", "short", "combined", "carry", "constant", "rounded")
            }
            c = x["combined"]
            a = r.one("outlook/deltas", reference="previous", **key) if h < 72 else None
            need(
                int(c["weekly"]) + int(x["short"]["direct"]) == int(c["n"]) == int(c["direct"]),
                "Peak coverage",
            )
            body.append(
                line(
                    [
                        text if h == 72 else "",
                        h,
                        count(c["n"]),
                        count(c["weekly"]),
                        count(x["short"]["direct"]),
                        *[
                            number(x[k]["mae"], 3)
                            for k in ("constant", "weekly", "short", "carry", "rounded", "combined")
                        ],
                        c["hits"],
                        c["false_alarms"],
                        c["misses"],
                        signed(a["delta"]) if a else "--",
                        interval(a) if a else "--",
                    ]
                )
            )
    return table(
        "peak",
        r"Maximum Kp over a UTC day. Leads are hours to its start. Of $N$ days the combined service uses the weekly outlook on $W$ and a shorter-range path on $S$. "
        r"MAE for constant 3, weekly only, short only (3 without a path), keeping the 72~h outlook as the only weekly backup, rounding combined to whole numbers, and combined. "
        r"Hits (H), false alarms (F), misses (M) at Kp at least 5 and successive MAE changes are for combined. Verification uses GFZ. The final group reuses part of 2026.",
        "l" + "r" * 14 + "c",
        line(
            [
                "Targets",
                "h",
                "$N$",
                "$W$",
                "$S$",
                "3",
                "Week",
                "Short",
                "Keep",
                "Round",
                "Both",
                "H",
                "F",
                "M",
                r"$\Delta$",
                r"95\% interval",
            ]
        ),
        body,
        True,
    )


def render(root, without_network=False):
    r = Reader(root)
    tables = {}
    for func in [
        grid,
        backups,
        bulletins,
        clock,
        restoration,
        rolling,
        probability,
        transfer,
        flares,
        products,
        stress,
        joint,
        history,
        dispatch,
        vintage,
        warnings,
        streams,
        contribution,
        mixing,
        eras,
        continuity,
        yearly,
        evenings,
        constraint,
        crossclock,
        editions,
        daily_peak,
    ] + ([] if without_network else [neural]):
        r.sources.clear()
        buf, count = func(r)
        filename = "update-" + func.__name__ + ".tex"
        tables[filename] = (
            buf,
            dict(rows=count, sha256=sha256(buf).hexdigest(), inputs=sorted(r.sources)),
        )
    return tables


def compare(paper, tables):
    with ZipFile(paper) as z:
        main = z.read("main.tex")
        for name, (data, _) in tables.items():
            need(z.namelist().count(name) == 1 and z.read(name) == data, "Mismatched table " + name)
            need(
                main.count(("\\input{" + name + "}").encode()) == 1,
                "Missing or repeated table " + name,
            )


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("outputs", type=Path)
    p.add_argument("--out", type=Path, help="New directory for generated TeX")
    p.add_argument("--paper", type=Path, help="Compare against a root-level paper ZIP")
    p.add_argument("--without-network", action="store_true")
    a = p.parse_args()
    tables = render(a.outputs, a.without_network)
    if a.out:
        a.out.mkdir(exist_ok=False, parents=True)
        for n, (data, meta) in tables.items():
            (a.out / n).write_bytes(data)
    if a.paper:
        compare(a.paper, tables)
    print(
        json.dumps(
            dict(
                status="matched" if a.paper else "built",
                tables={k: m for k, (_, m) in tables.items()},
                rows=sum(x[1]["rows"] for x in tables.values()),
                network=not a.without_network,
                paper_sha256=sha256(a.paper.read_bytes()).hexdigest() if a.paper else None,
            ),
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
