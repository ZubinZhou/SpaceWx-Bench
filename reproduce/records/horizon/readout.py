"""Derive counts and paired effects from the full tables, without numerical libraries."""

from collections import Counter
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import json
from protocol import (
    SCOPES,
    HERE,
    require,
    csv_in,
    dump,
    number,
    sha,
    archive,
    locked,
    observations,
)


def select(rows, **where):
    return [r for r in rows if all(r[k] == str(v) for k, v in where.items())]


def count(items):
    return dict(Counter(items))


def sign(v):
    return "better" if v > 0 else "worse" if v < 0 else "tied"


def signs(rows, axis):
    return count(
        sign(int(r["change"]) if axis == "change" else float(r[axis])) for r in rows
    )


def bin_counts(grid, pairs):
    return dict(
        cells=len(grid),
        status=count(r["status"] for r in grid),
        sensitive_to_joint_mask=sum(
            int(r["total"]) > 0 >= sum(map(int, r["individual"].split("/")))
            for r in grid
        ),
        critical=count(r["critical"] for r in grid if r["critical"]),
        pairs=len(pairs),
        short_first=count(r["actual"] for r in pairs),
        equal_allowance=count(r["equalized"] for r in pairs),
        short_smaller_initial=sum(float(r["initial_gap"]) < 0 for r in pairs),
        short_smaller_damage=sum(
            float(r["damage_gap"]) < 0 for r in pairs if r["damage_gap"]
        ),
        initial_positive=sum(r["all_start_positive"] == "1" for r in pairs),
    )


def masks(t):
    """Conservative sensitivity for unverified demand, always using the full denominator."""

    def as_int(r, name):
        return list(map(int, r[name].split("/")))

    out = []
    for r in t["demand/grid"]:
        miss = select(
            t["demand/peaks"], **{q: r[q] for q in ("scope", "rule", "contract")}
        )
        by = Counter()
        for z in miss:
            by[int(z["lead"])] += int(
                z["nominal_range2"] if r["percent"] == "0" else z["range2"]
            )
        m = as_int(r, "leads")
        require(
            int(r["uses"]) + len(miss) == int(r["reports"]) * len(m), "missing ledger"
        )
        den = 2 * int(r["reports"])
        a = int(r["total"])
        v = as_int(r, "individual")
        low = a - sum(by.values())
        high = a + sum(by.values())
        o = [i + by[h] for h, i in zip(m, v, strict=True)]
        u = [i - by[h] for h, i in zip(m, v, strict=True)]
        out.append(
            dict(
                scope=r["scope"],
                contract=r["contract"],
                rule=r["rule"],
                percent=r["percent"],
                budget=r["k"],
                max_unknown2=sum(by.values()),
                lower=number(low, den * len(m)),
                upper=number(high, den * len(m)),
                lead_lower=number(min(u), den),
                lead_upper=number(min(o), den),
                weak=m[o.index(min(o))],
                forced_mixed=bool(low > 0 >= min(o)),
            )
        )
    return out


def replay(t):
    """Reconstruct the US 21 h boundary straight from the issued CSV and truth."""
    (w,) = select(
        t["solar/witnesses"],
        panel="N24",
        reference="x",
        rule="direction",
        scope="triples",
        lead=21,
        percent=10,
        contract="P",
    )
    base, truth = observations(["N24-base", "target"])
    y = {r["day"]: 2 * int(r["flux"]) for r in truth if r["flux"]}
    have = Counter(r["day"] for r in base if r["target"] in y and r["active"] == "1")
    dates = {r["day"] for r in base if have[r["day"]] == 3}
    ids = {r["forecast"]: r["day"] for r in base if r["active"] == "1"}
    gone = set(w["dates"].split("|"))
    require(
        gone <= dates and len(gone) == 98 and len(dates) == 981, "witness release dates"
    )
    earned = [0] * 3
    for r in base:
        if r["day"] in dates - gone:
            a = int(r["mid"] if ids.get(r["history"]) in gone else r["direction"])
            target = y[r["target"]]
            earned[int(r["step"]) - 1] += abs(target - int(r["x"])) - abs(target - a)
    a, b, c = earned
    require(
        earned == [-494, 353, 866] and a * 1219 + (b + c) * 494 == 0,
        "independent named-set tie",
    )
    return dict(
        report_count=len(gone),
        guarantee_at_boundary=False,
        integer_gains=earned,
        weights=[1219, 494, 494],
    )


def summary(files):
    t = {k[:-4]: csv_in(v) for k, v in files.items() if k.endswith(".csv")}
    bins = {}
    for part in ("solar", "fitted", "demand"):
        for scope in ("full", "sparse", "cap2") if part == "demand" else SCOPES:
            for c in ("T",) if part == "fitted" else ("T", "P"):
                options = (
                    ["direction", "controls"]
                    if part == "solar"
                    else ["compare", "increment"]
                    if part == "fitted"
                    else ["13", "50"]
                )
                for option in options:

                    def filter_rows(name):
                        rows = select(t[part + "/" + name], scope=scope, contract=c)
                        if part == "solar":
                            return [
                                r
                                for r in rows
                                if (r["reference"] == "x" and r["rule"] == "direction")
                                == (option == "direction")
                            ]
                        if part == "demand":
                            return select(rows, rule=option)
                        return [
                            r
                            for r in rows
                            if (r["reference"] == "x") == (option == "compare")
                        ]

                    bins["/".join((part, scope, c, option))] = bin_counts(
                        filter_rows("grid"), filter_rows("mechanism")
                    )

    annual = {}
    for full in (0, 1):
        for mode in ("T", "P"):
            for part in ("only", "omit"):
                rows = select(
                    t["chronology/years"], full=full, contract=mode, subset=part
                )
                annual[f"{full}/{mode}/{part}"] = dict(
                    n=len(rows),
                    informative=sum(int(r["annual_triples"]) > 0 for r in rows),
                    short_smaller=sum(r["short_smallest"] == "1" for r in rows),
                    classification=count(r["order"] for r in rows),
                )
    bands = {
        unit: sum(
            float(r["upper"]) < 0 for r in select(t["chronology/bands"], unit=unit)
        )
        for unit in ("28", "56", "year")
    }
    focus = []
    for r in t["solar/witnesses"]:
        if r["reference"] == "x" and r["rule"] == "direction":
            focus.append({k: v for k, v in r.items() if k != "dates"})
    decisions = {}
    for domain in ("US", "GB"):
        tests = t[domain + "/test"]
        by = t[domain + "/leads"]
        for c in ("T",) if domain == "US" else ("T", "P"):
            for period in (
                ("all", "after_first")
                if domain == "US"
                else ("all", "omit2023", "omit2024", "omit2025")
            ):
                for key in ("ordinary", "uniform", "focused", "portfolio"):

                    def subset(rr):
                        return [
                            r
                            for r in select(rr, contract=c, period=period)
                            if r["selector"] == key
                            or (key == "focused" and r["selector"].startswith("h"))
                        ]

                    rows = subset(tests)
                    leads = [r for r in subset(by) if r["stated"] == "1"]
                    decisions["/".join((domain, c, period, key))] = dict(
                        n=len(rows),
                        changed_paths=sum(int(r["changed"]) > 0 for r in rows),
                        changed=sum(int(r["changed"]) for r in rows),
                        folds=sum(int(r["periods"]) for r in rows),
                        **{
                            axis: signs(rows, axis)
                            for axis in (
                                "weakest_delta",
                                "pooled_delta",
                                "ordinary_delta",
                                "same_min",
                                "same_max",
                            )
                        },
                        focused_signs=signs(leads, "change"),
                    )
    return dict(
        by_group=bins,
        annual=annual,
        negative_upper_bands=bands,
        boundaries=focus,
        demand_coverage=masks(t),
        selection=decisions,
        worked_example=replay(t),
    )


def check():
    locked()
    raw = (HERE / "tables.zip").read_bytes()
    pin = json.loads((HERE / "expected.json").read_bytes())
    require(sha(raw) == pin["tables_archive"], "evidence archive")
    with archive(raw) as z:
        require(sorted(z.namelist()) == sorted(pin["tables"]), "inventory")
        files = {k: z.read(k) for k in z.namelist()}
    require({k: sha(v) for k, v in files.items()} == pin["tables"], "output tables")
    require(dump(summary(files)) == (HERE / "summary.json").read_bytes(), "readout")
    from viewer import render

    require(render(files) == (HERE / "Weights.html").read_bytes(), "viewer")
    return pin


if __name__ == "__main__":
    pin = check()
    print(
        "Checked",
        len(pin["tables"]),
        "archived outputs, summary, dates of one exact tie and viewer",
    )
