"""Check the new tables, selected claims and inherited anchors against the archived evidence.

This is a reproducibility test. Phrase checks cannot certify scientific interpretation.
"""

import csv
import json
from collections import Counter
from fractions import Fraction
from hashlib import sha256
from io import BytesIO, StringIO
from zipfile import ZipFile

from rebuild import HERE, NEW, PREVIOUS, SOURCE, TABLES, WEB, digest, need

import clock
import check_history

PANELS = ["N96", "B01", "B13", "N15", "N24"]
CAPTIONS = [
    "US 1996--2012",
    "Belgium 2001--12",
    "Belgium 2013--26",
    "US 2015--22",
    "US 2024--26",
]
DATES = [
    "Jan 1996--Dec 2012",
    "Jun 2001--Dec 2012",
    "Jan 2013--Sep 2026",
    "Jan 2015--29 Dec 2022",
    "Jan 2024--Sep 2026",
]
FROZEN = "12ece7f96176a31ff7a6745a8bf742b557c5f9589a8375611b06883d3f825ab9"


def data(path):
    with ZipFile(path) as z:
        need(len(set(z.namelist())) == len(z.namelist()), "Duplicate inputs")
        return {k: z.read(k) for k in z.namelist()}


def tables():
    with ZipFile(HERE / NEW) as archive:
        reference = archive.read("transfer/expected.json")
    need(sha256(reference).hexdigest() == FROZEN, "Study version")
    report = json.loads(reference)
    need(len(report) == 153 and report[WEB] == digest(HERE / WEB), "Study outputs")
    base = data(HERE / TABLES)
    paths = {}
    for k, v in base.items():
        if k == "tables/curves.zip":
            for name, body in data(BytesIO(v)).items():
                paths[k + "!" + name] = sha256(body).hexdigest()
        elif k in report:
            paths[k] = sha256(v).hexdigest()
    need(
        paths == {k: v for k, v in report.items() if k.startswith("tables/")},
        "Archived results",
    )
    cases = {
        k[7:-4]: list(csv.DictReader(StringIO(v.decode("utf8"))))
        for k, v in base.items()
        if k.endswith(".csv") and k.count("/") == 1
    }
    return cases, json.loads(base["tables/witness.json"]), len(paths)


def select(rows, **criteria):
    return [r for r in rows if all(r[k] == str(v) for k, v in criteria.items())]


def one(rows, **criteria):
    a = select(rows, **criteria)
    need(len(a) == 1, "Unexpected keys")
    return a[0]


def decimal(x, n=3):
    return f"{float(x):.{n}f}"


def tuple_text(entries):
    return "(" + ",".join(map(str, entries)) + ")"


def line(*fields):
    return " & ".join(map(str, fields)) + r"\\"


def bounds(r, lo="low", hi="high"):
    return "$[" + decimal(r[lo]) + "," + decimal(r[hi]) + "]$"


def verify(tex, cases, witness, prior, timing, retained):
    hits = {}

    def claim(key, *strings):
        need(key not in hits, "Repeated claim")
        for string in strings:
            need(string in tex, f"Mismatch in {key}: {string[:110]}")
        hits[key] = list(strings)

    # The earlier package runs its own evidence tests first. Require every
    # earlier numerical anchor in the present article, allowing table renumbering.
    inherited = prior["tests"]
    need(
        len(inherited) == 27
        and sum(len(v["anchors"]) for v in inherited.values()) == 135,
        "Inherited roster",
    )
    for name, entry in inherited.items():
        claim("previous/" + name, *entry["anchors"])
    intervals = []
    widths = []
    statuses = Counter()
    for p, title, span in zip(PANELS, CAPTIONS, DATES, strict=True):
        controls = dict(screen="base", pair="direction", panel=p)
        scheduled = one(cases["mae"], **controls, scope="calendar")
        k = one(cases["linked"], **controls)
        n = int(k["files"])
        a, b, c = map(int, [k["month"], k["file"], k["month_x"]])
        need(0 < a <= c <= b <= n and a < b, "Confirmed threshold order")
        intervals.append((Fraction(a, n), Fraction(b, n)))
        widths.append(float(one(cases["margins"], panel=p, pair="direction")["widest"]))
        estimate = int(scheduled["delta2"]) / (2 * int(scheduled["scored"]))
        claim("main/transfer/" + p, line(title, decimal(estimate), f"{n:,}", b, a, c))
        years = select(cases["years"], **controls, partial=0)
        annual = Counter(y["result"] for y in years)
        statuses.update(annual)
        count, scored, active = [
            int(scheduled[j]) for j in ["scheduled", "scored", "active"]
        ]
        claim(
            "appendix/roster/" + p,
            line(
                title.split()[0],
                span,
                *[f"{j:,}" for j in [count, scored, active, count - active, n]],
                *[annual[s] for s in ("separated", "tie", "nonpositive")],
            ),
        )
        fixed = [
            one(cases["means"], panel=p, pair="direction", months=j) for j in (1, 3)
        ]
        sensitivity = [
            one(
                cases["year_mix"], panel=p, pair="direction", family_name="gain", days=j
            )
            for j in (28, 56, 366)
        ]
        need(
            all(
                r["family"] == "35" and r["reps"] == "10000"
                for r in fixed + sensitivity
            ),
            "Simultaneous family",
        )
        claim("appendix/bands/" + p, line(title, *map(bounds, fixed + sensitivity)))
        for name, key in [
            ("linked", "mid"),
            ("linked", "capped"),
            ("later", "direction"),
        ]:
            d = one(cases[name], panel=p, pair=key, screen="base")
            claim(
                "thresholds/" + name + "/" + key + "/" + p, d["file"] + "/" + d["month"]
            )
    count = max(sum(a <= v < b for a, b in intervals) for v, _ in intervals)
    w = [float(b - a) * 100 for a, b in intervals]
    need(
        count == 2 and statuses == {"separated": 30, "tie": 8, "nonpositive": 10},
        "Annual/cross-panel statements",
    )
    claim(
        "main/transfer limits",
        f"{min(w):.2f}" + "--" + f"{max(w):.2f}" + r"\%",
        f"{min(widths):.3f} to {max(widths):.3f}~sfu",
        "30 of 48",
        "eight have tied counts",
        "ten lack a positive gain",
        "no single fraction falls inside more than two",
    )
    need(
        len(cases["delete"]) == 58
        and all(z["result"] == "separated" for z in cases["delete"]),
        "Year deletions",
    )
    need(
        len([r for r in select(cases["years"], pair="direction") if int(r["files"])])
        == 56,
        "Exposed years",
    )
    claim(
        "appendix/deletions",
        "58 deletion checks",
        "56 remove at least one complete report",
    )
    for window in ["N96-B01", "N15-B13", "N24-B13"]:
        first, second = select(
            cases["aligned"], window=window, pair="direction", scope="shared"
        )
        need(first["files"] == second["files"], "Matched panels")
        a, b = [" and ".join([r["file"], r["month"]]) for r in (first, second)]
        claim(
            "appendix/shared/" + window, f"{int(first['files']):,}", a + " versus " + b
        )
    cells = select(cases["grid"], conflict=1)
    need(
        len(cases["grid"]) == 210
        and len(cells) == 3
        and not any(r["pair"] == "direction" for r in cells),
        "Coarse rates",
    )
    for r in cells:
        claim(
            "grid/" + r["panel"],
            "$+"
            + decimal(r["linked"], 4)
            + "$ versus $"
            + decimal(r["unlinked"], 4)
            + "$",
        )
    claim("main/rate counts", "three of 210 cells", "0, 1, 5, 10, 25 and 100")
    for p in ("B01", "B13"):
        tests = select(cases["linked"], panel=p, pair="direction")
        for screen in ("early", "late", "table"):
            r = one(tests, screen=screen)
            claim(
                "appendix/times/" + p + "/" + screen,
                f"{int(r['files']):,}",
                r["file"] + "/" + r["month"],
            )
    late = select(cases["stability"], panel="N15")
    need(
        all(
            int(r["separated"]) == 10000
            for r in cases["stability"]
            if r["panel"] != "N15"
        ),
        "Resampling count",
    )
    claim(
        "appendix/resampling",
        " and ".join(f"{int(r['separated']):,}" for r in late) + " of 10,000",
    )
    versions = select(
        cases["products"], pair="direction", scope="calendar", variant="both"
    )
    for i, (label, screen) in enumerate(
        [
            ("Original RSGA", "last"),
            ("Latest eligible pair", "last"),
            ("First eligible pair", "first"),
            ("Exclude zeros", "nonzero"),
            ("Exclude below 40", "floor40"),
        ]
    ):
        estimates = []
        for step in (1, 2, 3, 0):
            r = one(versions, screen=screen, step=step)
            val = int(r["gain0_2" if i == 0 else "gain1_2"]) / (2 * int(r["uses"]))
            estimates.append("$" + decimal(val) + "$" if val < 0 else decimal(val))
        claim("main/product/" + label, line(label, *estimates))
    av = one(cases["availability"], screen="last", variant="both")
    claim(
        "appendix/coverage",
        f"{int(av['common']):,} uses have both, "
        + av["lost"]
        + " lose a pair, "
        + av["added"]
        + " gain one and "
        + av["neither"]
        + " have neither",
    )
    identity = one(cases["identity"], screen="last", complete=1)
    claim(
        "main/common reports",
        f"Of {identity['eligible']} complete reports, {identity['both']} have both replacements and {identity['same']} of those agree",
    )
    d = one(versions, screen="last", step=0)
    need(
        sum(int(d[k]) for k in ("lost2", "added2", "values2")) == int(d["delta2"]),
        "Contributions",
    )
    claim(
        "main/coverage split",
        *["$" + decimal(d[k]) + "$" for k in ("lost", "added", "values")],
    )
    for screen, scope in [
        ("last", "calendar"),
        ("last", "common"),
        ("floor40", "common"),
    ]:
        d1 = one(cases["editions"], pair="direction", screen=screen, scope=scope)
        if scope == "calendar":
            claim(
                "main/version range",
                bounds(d1, "lowest", "highest"),
                d1["available"] + " dates with a pair",
                "Of "
                + d1["multiple"]
                + " dates with multiple pairings, "
                + d1["different"],
            )
        else:
            claim(
                "appendix/conditional/" + screen,
                bounds(d1, "change_lo", "change_hi"),
                f"{int(d1['uses']):,}",
            )
    vm = [one(cases["bias"], pair="direction", panel="both", months=j) for j in (1, 3)]
    need(
        all(r["family"] == "21" and float(r["low"]) < 0 < float(r["high"]) for r in vm),
        "Bias family",
    )
    claim("appendix/product uncertainty", *map(bounds, vm))
    terms = select(cases["influence"], pair="direction", screen="last", variant="both")
    dates = ["2024-02-27", "2025-02-07", "2026-07-04", "2026-08-22"]
    v = [int(one(terms, day=day)["delta2"]) for day in dates]
    need(sum(int(r["delta2"]) for r in terms) == int(d["delta2"]), "Daily sum")
    claim(
        "main/influence",
        f"{sum(v) / int(d['delta2']) * 100:.0f}" + r"\% of the net drop",
    )
    claim(
        "appendix/influence",
        f"{-int(d['delta2']) / 2:,.1f}~sfu",
        f"Four dates account for {-sum(v) // 2}",
        *["$" + str(q // 2) + "$" for q in v],
    )
    claim(
        "main/table witness",
        f"{witness['rows']:,} identical keys",
        *[
            tuple_text(v)
            for v in witness["original_messages"]
            + [witness["first"], witness["second"]]
        ],
    )
    need(
        (witness["changed"], witness["issue_seconds"], witness["flux"]) == (8, 5, 3),
        "Witness count",
    )
    windows, cells = timing

    def check_at_one(panel, precision):
        item = one(
            cells, panel=panel, window="calendar", deadline="13:00:00", table=precision
        )
        n = windows[panel + "_calendar"]
        need(
            sum(item[k] for k in ["both", "text_only", "table_only", "neither"])
            == n["matched_days"],
            "Clock count",
        )
        return item

    left = windows["B01_calendar"]
    early = check_at_one("B01", "as_recorded")
    need(
        left["matched_days"] == left["table_exact_1230"]
        and early["neither"] == early["text_only"] == 0,
        "Early issue times",
    )
    claim(
        "main/clock",
        f"On {left['matched_days']:,} early Belgian dates",
        f"the table time would admit {early['table_only']} dates that fail the printed clocks",
        f"All {left['table_exact_1230']:,} table times equal 12:30, a documented default",
    )
    claim(
        "appendix/early clock",
        f"only {early['both']:,} pass both printed clocks",
        f"Only {left['same_minute']:,} have the same issue minute",
    )
    latest = check_at_one("B13", "as_recorded")
    rounded = check_at_one("B13", "minute_end")
    claim(
        "appendix/later clock",
        f"among {windows['B13_calendar']['matched_days']:,} matches, {latest['both']:,} dates pass both tests",
        f"{latest['table_only']} pass the table test alone, {latest['text_only']} pass the text test alone and {latest['neither']} pass neither",
        f"reduces {latest['table_only']} to {rounded['table_only']}",
    )
    claim(
        "limits",
        "None establishes receipt by a subscriber",
        "We have no receiver log or prospective results",
        "These local records cannot establish independent preregistration",
        "We make no correction.",
        "No single failure rate",
        "Commercial use requires prior written consent",
        r"\section*{Use of Generative AI}",
    )
    proof = check_history.verify(retained)
    annual = proof["full_years"]
    both = proof["transitions"]["separated_to_separated"]
    need(
        proof["transitions"]["separated_to_tie"] == 4
        and proof["transitions"]["tie_to_separated"] == 2,
        "Switches",
    )
    claim(
        "main/history",
        "Both US controls allow this",
        "All five pooled gaps survive both rules",
        f"Only {both} years show a gap under both",
    )
    claim(
        "appendix/US history",
        "Both US controls (2015--22 and 2024 onward)",
        "A report missing its own deadline can enter history once available in both controls",
    )
    need("N15-2018" in proof["switches"], "Earlier US change")
    claim(
        "appendix/2018",
        f"That changed {proof['changed_active']['N15']} active forecasts",
        "turned tied counts into a gap in 2018",
    )
    claim(
        "appendix/years",
        f"Discarding late history gives gaps in {annual['expire']['separated']} of 48 full years",
        f"Allowing it gives {annual['asof']['separated']}",
        "Four years lose the gap and two gain one",
    )
    summary = list(csv.DictReader(StringIO(retained["summary.csv"].decode("utf8"))))
    for panel in ("B01", "B13"):
        a, b = [one(summary, panel=panel, rule=r) for r in ("expire", "asof")]
        claim(
            "appendix/history/" + panel,
            f"from {a['file']} and {a['month']} to {b['file']} and {b['month']}",
        )
    changes = proof["product_deltas"]
    claim(
        "appendix/history/product",
        f"from ${decimal(changes['expire'])}$ to ${decimal(changes['asof'])}$~sfu",
        "The original bands do not cover them",
    )
    claim(
        "appendix/history/coverage",
        f"reconstruct {proof['rows']:,} scheduled uses",
        f"verify {proof['erasing_cells']:,} erasing counts",
    )
    return hits


def report(prior, history_dir):
    retained = {p.name: p.read_bytes() for p in history_dir.iterdir() if p.is_file()}
    manuscript = data(HERE / SOURCE)
    with ZipFile(HERE / PREVIOUS) as z:
        before = data(BytesIO(z.read(SOURCE)))
    need(set(before) == set(manuscript) and len(before) == 51, "Source files")
    equal = set(before) - {"main.tex", "README.md"}
    need(
        all(before[k] == manuscript[k] for k in equal),
        "Inherited tables, authors and figures",
    )
    tex = manuscript["main.tex"].decode("utf8")
    studies, witness, n = tables()
    with ZipFile(HERE / NEW) as z:
        timing = clock.compute(clock.read(BytesIO(z.read("transfer/inputs.zip"))))
    hits = verify(tex, studies, witness, prior, timing, retained)
    # Mutations are in memory and affect no input file.
    damage = {
        "gain": "0.464 & 6,072",
        "threshold": "292 & 250 & 289",
        "negative": "$-0.053$ & 0.758",
        "roster": "18,627 & 18,228",
        "uncertainty": "$[-0.040,0.692]$",
        "annual": "ten lack a positive gain",
        "prior": "loss of 0.020~sfu",
        "version": "$[0.565,0.599]$",
        "evidence": "(112,117,118)",
        "clock": "None establishes receipt by a subscriber",
        "clock exclusion": "664 dates",
        "clock inclusion": "37 pass the table test alone",
        "history intersection": "Only 27 years",
        "eligible editions": "once available in both controls",
        "history sensitivity": "31 of 48 full years",
        "active cases": "23 active forecasts",
        "history timing": "to 100 and 88",
        "history product": "$-0.382$ to $-0.386$",
    }
    for label, needle in damage.items():
        need(needle in tex, "Missing rejection control")
        try:
            verify(
                tex.replace(needle, "invalid"),
                studies,
                witness,
                prior,
                timing,
                retained,
            )
        except ValueError:
            continue
        raise ValueError("Missed alteration " + label)
    return dict(
        source=sha256(manuscript["main.tex"]).hexdigest(),
        unchanged_source_files=len(equal),
        table_files=n,
        inherited=len(prior["tests"]),
        tests=hits,
        checks=len(hits),
        negative_controls=sorted(damage),
    )
