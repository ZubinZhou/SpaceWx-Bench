"""Verify this article against the three numerical studies and the join audit, offline (Python 3.11)."""

import argparse
import csv
import hashlib
import io
import json
import re
from pathlib import Path
from zipfile import ZipFile

import sys

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
from priorities import checks  # noqa: E402

PDF = "SpaceWx-Bench-KDD-2027-preview.pdf"
SOURCE = "SpaceWx-Bench-KDD-2027-Overleaf.zip"
PINS = {
    **{'access/bands.csv': '563bf68c796077be8ba0810364b3a07f07f10456937cc77e5e9e0a6077fd60a5', 'access/coverage.csv': '7787351ba36a16dd9d8e1abcfc8b6e262c9c470559811bc4e5a5d930210f8e4f', 'access/mechanisms.csv': 'e1eb3849c207e1fa829f0ba2e7d4051ac377cbfc3c818870447e7165fc85c2f3', 'access/nesting.csv': 'bf7c7c76d814985e701d3e2603802b7f318ff705e323373853c7cc59770a88d1', 'access/paired.csv': '2ac49fa88b9f2543f83e6f1541841d200704ac750ac274dc768322d28ed2c40e', 'access/scores.csv': 'aebf9a4415fcb475c5fb3686f69bff2948e9c9237442c928af6ab825dfc79e98'},
    "tables.zip": "b816f12c841938bbb97d9445e126d7c141fcce89120acb72e4f3ba384b3a4c0a",
    "expected.json": "9c0028de179cf27926e0fe4b7ad844107f4cf8922d80380300b2555f315690bb",
    "audit.json": "39be3c1e4501bbe336aa0f3946216f2e914bfd5c064635ad9814a9dd0ea9d1c2",
    "priorities.py": "48a1f1a66bcdd255b785eff6e99f45b2155fe72623c2593327243a8ff6977196",
    "join/results.zip": "be401541ad2bf80d373a4ea72498787ee311113493acb4b0d9a6039b91ee0d73",
    "join/expected.json": "c6a048c5270e73899db2cc735d13ba532b95bd8082c1a5ed2ad7ba37c18c38ba",
    "join/attested.json": "86a18a81279031b7c66bf1ce3d5ec222222047ccd061cc1f8925a2b6a66b0679",
    "join/PLAN.md": "d84f6bc2fb59c21a600b1fbbad60a3c177667b040c99b62e61093db879fa56c3",
    "join/lock.json": "c292137d978e1285d38ad77dab8d3e004a34e022ff9079e66c274fb4d7666050",
    "join/rejoin.py": "f1d3c721003e3cbfd9aef40d0546f33d03f7c0c8d4ca2a8ee2dbc2b6e69586d1",
    "join/attest.py": "42eb01acdfc3bf155f25b1aa3da2f199808400b12d772334d2dd60d7401d138e",
    PDF: "a8d951d8be84edf33ebd6b98b45abb852a0d88038525e6fe17ba4ce10f26d403",
    SOURCE: "918ef22a5b198e3c5212dc600d787da943a1bddf57904ec337d5032b659509a5",
    "claims.json": "07f5e494f9031767adacf8ded18a99935f6d4e25965d7a6552fd6004bc959935",
    "decisions.csv": "9ba0f3fa3d59e401ff9e4f6c7d056052e495d8351145d65f02c3348bb24d0a9e",
    "consequences.csv": "08a43d92b2293f2b7a5f66ad10d7b3f8541b14663313049bc2ef540780a3f2e4",
}
ORIGINAL = {
    "SpaceWx-Bench-Horizons.zip": "124f04dc6562bafea60a5c5d8a050b111df64ba8e9645095b84e8595dcb42e58",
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


def update_claims(docs):
    def row(table, **keys):
        rows = csv.DictReader(io.StringIO(docs["access/"+table+".csv"].decode()))
        match, = [r for r in rows if all(r[k] == v for k,v in keys.items())]
        return match
    proof = {}
    a = row("coverage",period="all",trigger="Dst")
    proof["access/exposure"] = [f"{int(a['n']):,} midnight targets", f"{int(a['supported']):,} of {int(a['flagged']):,} Dst flags", *[format(float(a[k]),".1f")+r"\%" for k in ("gap_flag_pct","gap_other_pct","adjusted_flag_pct","adjusted_other_pct")]]
    for flag in ("Dst","Bz"):
        for kind in ("entry","occupancy"):
            z=row("mechanisms",period="all",trigger=flag,task=kind)
            b=row("bands",period="all",trigger=flag,years="1",task=kind)
            q=row("bands",period="all",trigger=flag,years="2",task=kind)
            require(abs(float(z["excess"])-float(b["estimate"]))<1e-8,"same excess")
            values=[format(float(z[k]),".3f")for k in ("triggered","uniform","excess")]
            fmt=lambda s:("$"+s+"$" if s.startswith("-")else s)
            label="Dst" if flag=="Dst" else "$B_z$"
            event="Entry"if kind=="entry"else "Presence"
            phrase=" & ".join([label,event,*map(fmt,values),"$["+format(float(b["lower"]),".3f")+","+format(float(b["upper"]),".3f")+"]$"])
            proof["access/"+flag+"/"+kind]=[phrase]
            if flag=="Dst" and kind=="occupancy" or flag=="Bz" and kind=="entry":
                proof["access/paired/"+flag]=["$["+format(float(q["lower"]),".3f")+","+format(float(q["upper"]),".3f")+"]$"]
    for model,name in [("mean","Patch mean"),("linear","Ridge"),("tree","Trees"),("attention","Channel attention")]:
        scores=row("scores",year="pooled",model=model)
        order=row("nesting",year="pooled",model=model)
        fmt=[f"{float(scores[k])*m:.3f}"for k,m in zip(("Dst","Kp","entry","occupancy"),(1,1,1000,1000))]
        proof["access/network/"+model]=[" & ".join([name,*fmt,f"{int(order['violations']):,}"])]
        if model=="mean":
            proof["access/order"]=[f"{int(scores['n']):,} scheduled wind updates",f"{int(order['violations']):,} times",f"entry worsens by {float(order['entry_change'])*1000:.3f}",f"presence improves by {-float(order['occupancy_change'])*1000:.3f}"]
    for L in ["28","56"]:
        r=row("paired",base="tree",task="occupancy",days=L)
        proof["access/patch/"+L]=[f"\u0024[{1000*float(r['lower']):.3f},{1000*float(r['upper']):.3f}]\u0024"]
    return proof


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--packages",
        type=Path,
        help="directory containing three unchanged numerical ZIPs",
    )
    parser.add_argument(
        "--claims",
        type=Path,
        help="claims.json regenerated by the combined numerical kit",
    )
    parser.add_argument(
        "--tables", type=Path, help="extracted or regenerated Horizons tables"
    )
    parser.add_argument(
        "--joins", type=Path, help="extracted or regenerated join study tables"
    )
    args = parser.parse_args()
    docs = {k: checked(ROOT / k, h) for k, h in PINS.items()}
    if args.packages:
        for k, h in ORIGINAL.items():
            checked(args.packages / k, h)
        with ZipFile(args.packages / "SpaceWx-Bench-Lead-Audit.zip") as z:
            for name in ("decisions.csv", "consequences.csv"):
                require(z.read(name) == docs[name], name)
        with ZipFile(args.packages / "SpaceWx-Bench-Horizons.zip") as z:
            for item in ("tables.zip", "expected.json", "audit.json", "decisions.csv"):
                require(z.read(item) == docs[item], item)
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
            "lead figure source",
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
    extended = checks(args.tables, args.joins)
    require(not set(extended).intersection(evidence), "duplicate evidence keys")
    evidence.update(extended)
    evidence.update(update_claims(docs))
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
        and len(citations) == 81,
        "citations",
    )
    print(
        json.dumps(
            dict(
                result="verified",
                selected_groups=len(evidence),
                priorities_and_join_groups=len(extended),
                horizon_tables_supplied=bool(args.tables),
                join_tables_supplied=bool(args.joins),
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
