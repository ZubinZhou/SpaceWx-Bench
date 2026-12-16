"""Verify this article against the two preserved evidence sets, offline (Python 3.11)."""

import argparse
import csv
import hashlib
import io
import json
import re
from pathlib import Path
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parent
PDF = "SpaceWx-Bench-KDD-2027-preview.pdf"
SOURCE = "SpaceWx-Bench-KDD-2027-Overleaf.zip"
PINS = {
    PDF: "a18d519031c538e241a5ef2aff6601b21cde68746d023d1df6412a31cfbb89c9",
    SOURCE: "f3da343614b0642dea78ff4eb6add70f3c469be37067bb3718a46f9bc5306bc8",
    "claims.json": "07f5e494f9031767adacf8ded18a99935f6d4e25965d7a6552fd6004bc959935",
    "decisions.csv": "9ba0f3fa3d59e401ff9e4f6c7d056052e495d8351145d65f02c3348bb24d0a9e",
    "consequences.csv": "08a43d92b2293f2b7a5f66ad10d7b3f8541b14663313049bc2ef540780a3f2e4",
}
ORIGINAL = {
    "SpaceWx-Bench-KDD.zip": "943e9a9ffc233b24418c0df87a64d71c79881d98de459e96fc78821de385d1c2",
    "SpaceWx-Bench-Lead-Audit.zip": "be4d425ed8aacc529d130a7d94385eaba373608fc2f116c67017357b813b87ff",
}
PANELS = {
    "N96": "US 1996--2012",
    "B01": "Belgium 2001--12",
    "B13": "Belgium 2013--26",
    "N15": "US 2015--22",
    "N24": "US 2024--26",
}


def require(ok, item):
    if not ok:
        raise ValueError(item)


def checked(path, sha):
    data = path.read_bytes()
    require(hashlib.sha256(data).hexdigest() == sha, path.name)
    return data


def verify(text, expected):
    for group, phrases in expected.items():
        for phrase in phrases:
            require(phrase in text, group + " " + phrase[:56])


def grid(records):
    rows = {
        (r["panel"], r["scope"], r["lead_h"], int(r["percent"])): r for r in records
    }
    require(len(rows) == len(records) == 240, "comparison keys")
    grids, recovery, approximation = [], set(), set()
    for panel, label in PANELS.items():
        for lead in (
            ["pooled", "7", "31", "55"]
            if panel.startswith("B")
            else ["pooled", "21", "45", "69"]
        ):
            fields = [label if lead in ("7", "21") else "", lead]
            notes = []
            for scope in ("triples", "calendar"):
                fixed, note = set(), []
                for rate in (0, 1, 5, 10, 25, 100):
                    row = rows[panel, scope, lead, rate]
                    n, count, budget = (
                        int(row[k]) for k in ("reports", "verified_uses", "max_losses")
                    )
                    require(budget == n * rate // 100, "report budget")
                    first = [int(row["first_nonpositive_" + i]) for i in "TPS"]
                    fixed.add((n, *first))
                    signs = []
                    for i, b in zip("TPS", first):
                        total = int(row[i + "_total_half_sfu"])
                        require(
                            abs(total / (2 * count) - float(row[i + "_sfu"])) < 5.01e-9,
                            "score",
                        )
                        require((budget < b) == (total > 0), "crossing")
                        signs.append(total > 0)
                    for i, (a, b) in zip("TP", zip(signs, signs[1:])):
                        key = (
                            "decision_changes"
                            if i == "T"
                            else "approximation_disagrees"
                        )
                        require(int(row[key]) == int(a != b), key)
                        if a != b:
                            require(a and not b, "direction of disagreement")
                            (recovery if i == "T" else approximation).add(
                                (scope, panel, lead, rate)
                            )
                            note.append(
                                ("T/P" if i == "T" else "P/S") + f" at {rate}" + r"\%"
                            )
                require(len(fixed) == 1, "crossings change with budget")
                fields.extend(f"{v:,}" for v in fixed.pop())
                notes.append(", ".join(note) or "None")
            require(notes[0] == notes[1], "calendar differences")
            if lead != "pooled":
                grids.append(" & ".join(fields + [notes[0]]) + r"\\")
    scopes = ("triples", "calendar")
    require(recovery == {(s, "N24", "45", 10) for s in scopes}, "recovery exceptions")
    require(
        approximation
        == {
            (s, p, h, r)
            for s in scopes
            for p, h, r in [("B13", "31", 5), ("B13", "55", 5), ("N24", "69", 10)]
        },
        "singleton exceptions",
    )
    return rows, grids


def extra(decisions, traces):
    rows, table = grid(decisions)

    def v(scope, lead, x, rate=10, panel="N24"):
        r = rows[panel, scope, lead, rate]
        return int(r[x + "_total_half_sfu"]) / (2 * int(r["verified_uses"]))

    expected = {"lead/crossings": table}
    for scope in ("triples", "calendar"):
        expected["lead/" + scope] = [
            f"\u0024{v(scope, '45', m):+.3f}\u0024" for m in "TP"
        ]
    require(len(traces) == 8, "discordant sets")
    case = next(
        t
        for t in traces
        if t["scope"] == "triples" and t["lead_h"] == "45" and t["panel"] == "N24"
    )
    n = int(case["verified_uses"])
    later, up, down, tie, delta = (
        int(case[k])
        for k in [
            "later_uses",
            "larger_error",
            "smaller_error",
            "unchanged",
            "net_error_increase_half_sfu",
        ]
    )
    require(
        n == 981 and later == up + down + tie == 92 and (up, down, tie) == (75, 10, 7),
        "later predictions",
    )
    permanent = v("triples", "45", "P")
    temporary = permanent + delta / (2 * n)
    require(
        abs(float(case["T_same_sfu"]) - temporary) < 5.01e-9
        and abs(float(case["P_same_sfu"]) - permanent) < 5.01e-9,
        "same dates",
    )
    require(
        temporary > v("triples", "45", "T") > 0 > permanent, "same vs different minima"
    )
    pooled = float(case["pooled_P_same_sfu"])
    require(
        round(pooled * (3 * n), 4) == 558 and pooled > v("triples", "pooled", "P") > 0,
        "pooled set",
    )
    expected["lead/same dates"] = [
        f"{temporary:.3f} solar flux",
        f"{pooled:.3f}~sfu",
        f"{delta / 2:.1f}/{n}={delta / (2 * n):.3f}",
        f"rises in {up} cases, falls in {down} and ties in {tie}",
    ]
    expected["lead/single effects"] = [
        f"\u0024{v('triples', lead, x, rate, panel):+.3f}\u0024"
        for panel, lead, rate in [("B13", "31", 5), ("B13", "55", 5), ("N24", "69", 10)]
        for x in "SP"
    ]
    require(
        f"{12.109 - v('calendar', '45', 'T', 0):.3f}" == "11.015", "nominal flux scale"
    )
    expected["lead/boundary"] = [
        "12.109 to 11.015",
        "one of 90",
        "none of 30",
        "after seeing the pooled results",
        "The calendars overlap.",
        "Actual delivery remains unknown.",
        "The solar trend rule uses a separate solver.",
    ]
    return expected


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--packages",
        type=Path,
        help="directory containing both unchanged numerical ZIPs",
    )
    parser.add_argument(
        "--claims",
        type=Path,
        help="claims.json regenerated by the combined numerical kit",
    )
    args = parser.parse_args()
    docs = {k: checked(ROOT / k, h) for k, h in PINS.items()}
    if args.packages:
        for k, h in ORIGINAL.items():
            checked(args.packages / k, h)
        with ZipFile(args.packages / "SpaceWx-Bench-Lead-Audit.zip") as z:
            for name in ("decisions.csv", "consequences.csv"):
                require(z.read(name) == docs[name], name)
    if args.claims:
        checked(args.claims, PINS["claims.json"])
    claims = json.loads(docs["claims.json"])
    with ZipFile(io.BytesIO(docs[SOURCE])) as z:
        require(z.testzip() is None, "source CRC")
        text = z.read("main.tex").decode()
        for name, h in claims["figures"].items():
            require(
                hashlib.sha256(z.read("figures/" + name + ".pdf")).hexdigest() == h,
                name,
            )
        require(
            PINS["decisions.csv"].encode() in z.read("figure-source/lead.py"),
            "opening figure source",
        )
    evidence = dict(claims["expected"])
    require(len(evidence) == 63, "original groups")
    evidence.update(
        extra(
            *(
                list(csv.DictReader(io.StringIO(docs[name].decode())))
                for name in ("decisions.csv", "consequences.csv")
            )
        )
    )
    verify(text, evidence)
    for group, phrases in evidence.items():
        try:
            verify(text.replace(phrases[0], "[omitted]"), {group: phrases})
        except ValueError:
            continue
        raise ValueError("omission accepted in " + group)
    labels = re.findall(r"\\label\{([^}]+)", text)
    require(
        len(set(labels)) == len(labels)
        and set(re.findall(r"\\(?:eq)?ref\{([^}]+)", text)) <= set(labels),
        "labels",
    )
    citations = {x for v in re.findall(r"\\cite\{([^}]+)", text) for x in v.split(",")}
    require(
        citations == set(re.findall(r"\\bibitem\{([^}]+)", text))
        and len(citations) == 75,
        "citations",
    )
    print(
        json.dumps(
            dict(
                result="verified",
                selected_groups=len(evidence),
                omission_tests=len(evidence),
                lead_rows=240,
                crossing_rows=15,
                original_packages_checked=bool(args.packages),
                regenerated_claims_checked=bool(args.claims),
                article_sha256=PINS[PDF],
            ),
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
