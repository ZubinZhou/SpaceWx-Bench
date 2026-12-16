"""Derive the new numerical displays directly from the record study's published tables."""

import csv
import io
import json
from zipfile import ZipFile

PANELS = dict(
    N96="US 1996--2012",
    B01="Belgium 2001--12",
    B13="Belgium 2013--26",
    N15="US 2015--22",
    N24="US 2024--26",
)
RATES = (0, 1, 5, 10, 25, 100)
GB = "GB12"


def check(v, tag):
    if not v:
        raise ValueError("evidence mismatch: " + str(tag))


def read_tables(where):
    with ZipFile(where / "tables.zip") as z:
        out = {
            k.rsplit("/", 1)[-1][:-4]: list(
                csv.DictReader(io.StringIO(z.read(k).decode("utf8")))
            )
            for k in z.namelist()
            if k.endswith(".csv")
            and not k.endswith(
                (
                    "/curves.csv",
                    "/field_curves.csv",
                    "/solar_curves.csv",
                    "/solar_terms.csv",
                )
            )
        }
        out["audit"] = json.loads(z.read("checks/audit.json"))
        return out


def find(t, name, **filters):
    return [r for r in t[name] if all(r[k] == str(v) for k, v in filters.items())]


def one(t, name, **filters):
    rows = find(t, name, **filters)
    check(len(rows) == 1, (name, filters))
    return rows[0]


def mean(v):
    return f"{float(v):,.2f}"


def signed(v):
    return "$" + format(float(v), "+,.2f") + "$" if float(v) else "$0.00$"


def row(*values):
    return " & ".join(str(v) for v in values) + r"\\"


def displays(t):
    body = {}
    # Complete solar triples. Calendar and triple identifiers must not be mixed.
    for pid, label in PANELS.items():
        f = {r["summary"]: r for r in find(t, "fields", panel=pid)}
        h = one(t, "solar", panel=pid, scope="triples")
        dates = int(f["date"]["first"])
        check(
            all(
                int(f[k]["first"]) == dates and f[k]["differing_k"] == "0"
                for k in ("date", "release", "target_lead", "positive_totals")
            ),
            pid,
        )
        check(
            int(h["transient"]) == dates
            and f["date"]["files"] == h["batches"]
            and h["nominal"] == f["date"]["start"],
            pid,
        )
        body[pid] = row(
            label,
            format(int(h["batches"]), ","),
            format(float(h["nominal"]), ".3f"),
            *[f[k]["first"] for k in ("month", "week", "month_key", "date")],
            h["singles"],
            h["persistent"],
        )
    for key, label in [
        ("M", "Next day, month only"),
        ("T", "Next day, dated"),
        ("P", "Permanent, dated"),
        ("shared", "Permanent, shared losses"),
    ]:
        if key == "M":
            first = one(t, "fields", panel=GB, summary="month")["first"]
            gains = [
                one(t, "field_grid", panel=GB, summary="month", percent=v)["gain"]
                for v in (5, 10)
            ]
        else:
            first = one(t, "comparisons", panel=GB, scope="main")[key]
            gains = [
                one(t, "grid", panel=GB, scope="main", contract=key, percent=v)["mean"]
                for v in (5, 10)
            ]
        body["power_" + key] = row(label, first, *map(signed, gains))
    for key, label in [
        ("ordinary", "Ordinary MAE"),
        ("month", "Month only, next day"),
        ("T", "Dated, next day"),
        ("P", "Dated, permanent"),
        ("fixed50", "Always use midpoint"),
        ("fixed0", "Always keep earlier"),
    ]:
        r = one(t, "selection", percent=5, selection=key)
        body["decision_" + key] = row(
            label, *[mean(r[k]) for k in ("nominal", "T", "P")]
        )
    app = {}
    # Whole calendar results include the partial-report edges.
    sol = []
    for pid, label in PANELS.items():
        z = one(t, "solar", panel=pid, scope="calendar")
        active, scored = map(int, [z["active_scored"], z["scored"]])
        sol.append(
            row(
                label,
                format(scored, ","),
                format(active, ","),
                format(scored - active, ","),
                format(int(z["batches"]), ","),
                format(float(z["nominal"]), ".3f"),
                *[z[k] for k in ("transient", "singles", "persistent")],
            )
        )
    app["whole"] = "\n".join(sol)
    rates = []
    for pct in RATES:
        r = [
            one(t, "grid", scope="main", panel=panel, percent=pct, contract=contract)
            for panel in ("GB12", "GB3")
            for contract in ("T", "P", "shared")
        ]
        rates.append(
            row(
                str(pct) + r"\%",
                format(int(r[0]["k"]), ","),
                *[signed(z["mean"]) for z in r[:3]],
                signed(r[1]["iid"]),
                *[signed(z["mean"]) for z in r[3:]],
                signed(r[4]["iid"]),
            )
        )
    app["rates"] = "\n".join(rates)
    limits = []
    for h in range(2, 14):
        a, b = [
            one(t, "mechanisms", test="insured_depth", contract=c, last_lead=h)
            for c in ("T", "P")
        ]
        check(a["max_run"] == b["max_run"] == str(14 - h), "cap")
        limits.append(
            row(
                h,
                a["max_run"],
                format(int(a["uses"]), ","),
                a["first"],
                b["first"],
                *[
                    signed(int(z[k]) / (2 * int(z["uses"])))
                    for k in ("p5", "p10")
                    for z in (a, b)
                ],
            )
        )
    app["limits"] = "\n".join(limits)
    splits = []
    for scope in (
        "main",
        "2022",
        "2023",
        "2024",
        "2025",
        "omit2022",
        "omit2023",
        "omit2024",
        "omit2025",
    ):
        u = one(t, "same_loss", scope=scope, last_lead=12)
        c = one(t, "comparisons", scope=scope, panel=GB)
        check(int(u["exits"]) == 0 and u["chosen"] == u["k"], "no emergency")
        label = scope.replace("main", "Pooled").replace("omit", "Omit ")
        splits.append(
            row(
                label,
                c["T"],
                c["P"],
                c["shared"],
                format(int(u["scored"]), ","),
                u["k"],
                *[
                    signed(int(u[k]) / (2 * int(u["scored"])))
                    for k in ("T_low2", "T_here2", "P_here2")
                ],
            )
        )
    app["splits"] = "\n".join(splits)
    result = []
    for i, (key, label) in enumerate(
        [
            ("ordinary", "Ordinary"),
            ("month", "Month only"),
            ("T", "Temporary"),
            ("P", "Permanent"),
            ("fixed0", "Keep earlier"),
            ("fixed2", "Through day 2"),
            ("fixed4", "Through day 4"),
            ("fixed7", "Through day 7"),
            ("fixed10", "Through day 10"),
            ("fixed13", "Through day 13"),
            ("fixed50", "Midpoint"),
        ]
    ):
        if i == 4:
            result.append(r"\midrule")
        result.append(
            row(
                label,
                *[
                    mean(one(t, "selection", selection=key, percent=p)["P"])
                    for p in RATES
                ],
            )
        )
    app["select"] = "\n".join(result)
    pairs = []
    for p in RATES:
        a = one(t, "selection", selection="P", percent=p)
        b = one(t, "annual_choice", selection="P", percent=p)
        s = one(t, "sensitivity", percent=p)
        pairs.append(
            row(
                str(p) + r"\%",
                a["changed"],
                *[signed(a[k]) for k in ("delta_P", "paired_min", "paired_max")],
                signed(s["year_low"]),
                signed(s["year_high"]),
                b["changed"],
                signed(b["delta_P"]),
            )
        )
    app["paired"] = "\n".join(pairs)
    return body, app
