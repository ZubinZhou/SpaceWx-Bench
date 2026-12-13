"""Rebuild the printed rows of the SpaceWx-Bench main tables from a completed CPU replay.

Use --paper to check an Overleaf ZIP without extracting or executing it. The two
event counts can be checked with --sep and --cme from the separate event replays.
"""

import argparse
import csv
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
TASKS = {
    "wind": ("wind-field-grid", "D1 Wind", "Ridge96 / Field Ridge"),
    "dst": ("dst-grid", "D2 Dst", "Tree / Dst Ridge"),
    "solo": ("psp-to-solo-grid", "D3 Solar Orbiter", "AR / Median12"),
    "psp": ("solo-to-psp-grid", "D3 PSP", "AR / Median12"),
}
FALLBACKS = {
    "wind": (
        ("persistence", "Last field"),
        ("field-ridge", "Field Ridge"),
        ("training-mean", "Training mean"),
    ),
    "dst": (("persistence", "Last Dst"), ("submitted", "Dst Ridge")),
    "solo": (("fixed-400", "400 km/s"), ("last-then-400", "Last speed")),
    "psp": (("fixed-400", "400 km/s"), ("last-then-400", "Last speed")),
}
SOURCES = {
    "dataset-overview": ["calendar/summary.csv", "fitted/checks.json", "transfer/scores.csv"],
    "calendar": ["study/summary.csv"],
    "models": ["study/summary.csv", "study/comparisons.json"],
    "bridge": ["calendar + v1.1.0 via experiments/archive-transfer/transfer.py"],
    "time": ["wind-history/summary.csv", "dst-history/summary.csv", "transfer/scores.csv"],
    "choices": ["transfer/joint-winners.csv"],
    "loader": ["fitted/checks.json"],
    "decisions": ["decision/summary.csv"],
}
FILES = {
    "calendar": "calendar-table.tex",
    "models": "model-table.tex",
    "time": "temporal-table.tex",
    "dataset-overview": "dataset-overview.tex",
}


def check(ok, message):
    if not ok:
        raise ValueError(message)


def read(p):
    return json.loads(p.read_bytes())


def digest(p):
    return sha256(p.read_bytes()).hexdigest()


def rows(p):
    with p.open(encoding="utf-8", newline="") as fp:
        return list(csv.DictReader(fp, strict=True))


def pick(data, **keys):
    found = [x for x in data if all(x[k] == v for k, v in keys.items())]
    check(len(found) == 1, f"Expected a unique row for {keys}, got {len(found)}")
    return found[0]


def integer(x):
    return f"{int(x):,}"


def signed(x, n):
    return f"{float(x):+.{n}f}"


def ci(row, n, lo="low", hi="high"):
    return f"[{signed(row[lo], n)},{signed(row[hi], n)}]"


def estimate(row, n, k="gap", lo="lo", h="hi"):
    val = signed(row[k], n)
    return val + " " + ci(row, n, lo, h) if row[lo] or row[h] else val


def verify_files(run):
    paper = read(run / "paper-verification.json")
    check(paper["status"] == "passed" and paper["tables"] == 75, "Use a completed 75-table replay")
    for name, h in paper["proofs"].items():
        check((run / name).resolve().is_relative_to(run.resolve()), "Path outside run")
        check(digest(run / name) == h, "Stale receipt " + name)
    report = read(run / "paper-comparison.json")
    check(report["status"] == "passed", "Unverified inputs")
    for k in {x for vv in SOURCES.values() for x in vv if x.endswith((".csv", ".json"))}:
        if k != "fitted/checks.json":
            check(digest(run / k) == report["files"][k]["sha256"], "Stale table " + k)
    actual = digest(run / "fitted/checks.json")
    check(
        read(run / "verification.json")["proofs"]["fitted/checks.json"] == actual, "Stale fold report"
    )
    fitted = read(run / "fitted/checks.json")
    check(fitted["status"] == "passed", "Check the fitted example")
    return fitted["tasks"]


def overview(run, fitted):
    cal = rows(run / "calendar/summary.csv")
    tr = rows(run / "transfer/scores.csv")
    data = read(ROOT / "benchmark/datasets.json")["datasets"]
    summary = []
    loader = []
    total = issued = 0
    for key, (task, label, _) in TASKS.items():
        row = pick(cal, task=task, analysis="primary")
        entry = data[row["dataset"]]
        spec = entry["tasks"][task]
        lead = int(row["lead_hours"])
        check(
            lead == entry["lead_hours"]
            and int(row["verified"]) == spec["verified"]
            and int(row["eligible"]) == spec["scheduled"],
            task + " calendar",
        )
        nfolds = len(fitted[task]["folds"])
        size = integer(row["eligible"]) + " / " + integer(row["verified"])
        check(nfolds == len(spec["folds"]), task + " fold count")
        if key in ("solo", "psp"):
            g = pick(tr, panel=key, phase="00", contrast="control")["groups"]
            check(spec["folds"][0]["test_orbits"] == int(g), task + " test orbits")
            names = {"psp": "PSP", "solo": "Solar Orbiter"}
            size = (
                names[spec["train_source"]]
                + " -> "
                + names[spec["test_source"]]
                + " "
                + size
                + ", "
                + g
                + " orbits"
            )
        else:
            size += f", {nfolds} annual folds"
        summary.append([row["dataset"], str(lead), size])
        for fold, catalog in zip(fitted[task]["folds"], spec["folds"], strict=True):
            n = fold["test"]
            check(
                n == catalog["scheduled"]
                and fold["train"] == catalog["training"]
                and fold["fold"] == catalog["fold"],
                task + " split",
            )
            if nfolds > 1:
                check(fitted[task]["issued"] == fitted[task]["test_n"], "Annual abstentions")
                name = label + " " + fold["fold"]
                sent = n
            else:
                name = "D3 to " + label[3:]
                sent = fitted[task]["issued"]
            total += n
            issued += sent
            loader.append([name, integer(fold["train"]), integer(n), integer(sent)])
    loader.append(["All test calls", "", integer(total), integer(issued)])
    return summary, loader


def comparisons(run):
    scores = rows(run / "study/summary.csv")
    gaps = read(run / "study/comparisons.json")
    control = []
    models = []
    for k, (_, label, pair) in TASKS.items():
        n = 2 if k in ("solo", "psp") else 3
        for j, (code, title) in enumerate(FALLBACKS[k]):
            r = pick(scores, task=k, contrast="control", fallback=code)
            change = estimate(r, n, "change", "change_low", "change_high") if j else "--"
            control.append(
                [
                    label if j == 0 else "",
                    title,
                    integer(r["common"]),
                    integer(r["measured"]),
                    f"{float(r['rmse_a']):.{n}f}",
                    f"{float(r['rmse_b']):.{n}f}",
                    signed(r["delta"], n),
                    ci(r, n),
                    change,
                ]
            )
        policy = FALLBACKS[k][0][0]
        r = pick(scores, task=k, contrast="models", fallback=policy)
        split = gaps[k + "_models"]["policies"][policy]["cells"]
        counts = [split[c]["observed"] for c in ("both", "a_only", "b_only", "neither")]
        check(
            counts[0] == int(r["common"]) and sum(counts) == int(r["measured"]), k + " measured cells"
        )
        models.append(
            [
                label,
                pair,
                *map(integer, counts),
                estimate(r, n, "common_difference", "common_low", "common_high"),
                estimate(r, n, "delta", "low", "high"),
            ]
        )
    return control, models


def bridge(run, out):
    src = run / "calendar"
    dest = out / "archive"
    subprocess.run(
        [
            sys.executable,
            "-B",
            ROOT / "experiments/archive-transfer/transfer.py",
            "--kit",
            src / "artifacts/AlphaSolar-Bench-v1.1.0.zip",
            "--run",
            src,
            "--out",
            dest,
        ],
        check=True,
    )
    data = rows(dest / "transfer.csv")
    results = []
    for k, (name, label, _) in TASKS.items():
        n = 2 if k in ("solo", "psp") else 3
        r = pick(data, task=name)
        results.append(
            [
                label[3:],
                signed(r["paired_delta"], n),
                signed(r["original_policy_delta"], n),
                signed(r["policy_delta"], n),
                ci(r, n, "policy_lower95", "policy_upper95"),
            ]
        )
    return results


def temporal(run):
    wind = rows(run / "wind-history/summary.csv")
    dst = rows(run / "dst-history/summary.csv")
    tr = rows(run / "transfer/scores.csv")
    out = []
    for target in ("D1 Wind", "D2 Dst"):
        for era in ("historical", "recent"):
            if target == "D1 Wind":
                a, b = [
                    pick(wind, era=era, period="all", contrast="control", fallback=k)
                    for k in ("persistence", "mean")
                ]
                scheduled = a["scheduled"]
                measured = a["measured"]
                alternate = "Mean"
                period = "2007--09"
            else:
                a, b = [
                    pick(
                        dst,
                        era=era,
                        subset="all",
                        aggregation="issue",
                        resample="28d",
                        contrast="native_strict_" + k,
                    )
                    for k in ("persistence", "ridge")
                ]
                measured = scheduled = a["n"]
                period = "1997--2009"
                alternate = "Ridge"
            out.append(
                [
                    target if era == "historical" else "",
                    period if era == "historical" else "2023--25",
                    integer(scheduled),
                    integer(measured),
                    integer(a["common"]),
                    "Last",
                    estimate(a, 3),
                    alternate,
                    estimate(b, 3),
                ]
            )
    for panel, label, period in (
        ("solo_later", "Solar Orbiter", "2026 arc"),
        ("pvo", "Pioneer Venus", "1987--91"),
    ):
        r = pick(tr, panel=panel, phase="00", contrast="control")
        out.append(
            [
                "D3 " + label,
                period,
                integer(r["scheduled"]),
                integer(r["measured"]),
                integer(r["common"]),
                "400",
                estimate(r, 3, "constant_gap", "constant_gap_lo", "constant_gap_hi"),
                "Last",
                estimate(r, 3, "last_gap", "last_gap_lo", "last_gap_hi"),
            ]
        )
    return out


def choices(run):
    data = rows(run / "transfer/joint-winners.csv")
    out = []
    for panel, label in (
        ("solo", "Solar Orbiter"),
        ("psp", "PSP"),
        ("solo_later", "Solar Orbiter 2026"),
        ("pvo", "Pioneer Venus"),
    ):
        selected = [
            r for r in data if r["panel"] == panel and (r["low"], r["high"]) == ("125", "1000")
        ]
        check(len(selected) == len(set(r["phase"] for r in selected)) == 25, "Phase count")
        counts = [
            sum(len(r[k].split()) for r in selected)
            for k in ("contenders", "possible", "removed", "beyond_pairs")
        ]
        check(counts[0] == counts[1] + counts[2], "Ranking totals")
        out.append([label, *map(str, counts)])
    out.append(["Total", *(str(sum(int(r[j]) for r in out)) for j in range(1, 5))])
    return out


def events(sep, cme):
    out = {}
    if sep:
        report = read(sep)
        check(
            report["registered_metrics_verified"]
            and report["source_sha256"].get("primary.csv")
            == "1486634ad7157eb509ecf07f9e0aca91995d6c7241e43528f07ba1261d8f1c66",
            "SEP replay incomplete",
        )
        c = report["coverage"]
        check(c["unknown_eligible"] == 0, "SEP observations missing")
        out["SEP"] = [c["frozen_issues"], c["eligible"], c["scorable_events"]]
    if cme:
        report = read(cme)
        check(
            report["requested_batches"]
            == report["exact_bytes"]
            == dict(IPS=27, WSAEnlilSimulations=27, notifications=27)
            and report["registered"] == report["resolved_events"]
            and not report["missing_batches"]
            and report["forecast_stream_sha256"]
            == "49b3897456176e588600e2cbfcb362103bf2feee80100774140d620d2c786051",
            "Use the original CME responses and all resolved events",
        )
        primary = report["primary_24h"]
        out["CME"] = [report["registered"], primary["n"], primary["changed_product"]]
    return out


def decisions(run):
    report = rows(run / "decision/summary.csv")
    data = [pick(report, era=e) for e in ("early", "historical", "recent")]
    out = []
    for label, key in [
        ("Scheduled issues", "n"),
        ("Missed by tree", "incomplete"),
        ("Quarters", "quarters"),
        ("Choices differ", "disagreements"),
        ("Issues affected", "affected"),
        ("Service wins when different", "service_wins"),
    ]:
        out.append([label, *(integer(r[key]) for r in data)])
    for label, key in [
        ("Common", "common"),
        ("Service", "service"),
        ("Own", "own"),
        ("Fixed tree", "always_t"),
        ("Fixed Ridge", "always_r"),
        ("Hindsight", "oracle"),
    ]:
        out.append([label, *(f"{float(r[key]):.3f}" for r in data)])
    return out


def followups(args):
    """Use the same local inputs. Keep the 75-table replay immutable."""
    src = ROOT / "experiments"
    dest = args.out / "backup"
    options = ["--run", args.run, "--out", dest]
    if args.inputs:
        options.extend(["--inputs", args.inputs])
    if args.expected:
        options.extend(["--expected", args.expected])
    code = src / "dst-history/decision/backup"
    subprocess.run([sys.executable, "-B", code / "run.py", "all", *options], check=True)
    subprocess.run([sys.executable, "-B", code / "check.py", *options], check=True)
    data = rows(dest / "summary.csv")
    out = []
    for era, years in (("early", "1976--84"), ("historical", "1998--2009"), ("recent", "2024--25")):
        for key, name in (("P", "Last"), ("R", "Ridge"), ("N", "Native"), ("V", "V")):
            r = pick(data, era=era, plan=key)
            scores = [f"{float(r[k]):.3f}" for k in ("common", "service", "tree")]
            d = float(r["gap"])
            out.append(
                [
                    years if key == "P" else "",
                    name,
                    r["disagreements"],
                    *scores,
                    signed(d, 3) if d else "0.000",
                ]
            )
    mix = src / "time-transfer/orbit-mix"
    path = args.out / "orbit-mix"
    subprocess.run(
        [sys.executable, "-B", mix / "run.py", "--input", args.run / "transfer", "--out", path],
        check=True,
    )
    check(
        digest(path / "summary.csv")
        == "d96b15c0d1cb9dc69f72092122b980a9d796a13757afd5906ee66b96e440f901",
        "Orbit summary",
    )
    return out


def normalize(s):
    return " ".join(s.replace("$", "").split())


def extract_rows(tex, table):
    """Check only this draft's tabular layout. Ignore spacing and math delimiters."""
    label = "\\label{tab:" + table + "}"
    check(tex.count(label) == 1, "Missing or duplicate " + label)
    body = tex.split(label, 1)[1].split("\\midrule", 1)[1].split("\\bottomrule", 1)[0]
    out = []
    for line in body.splitlines():
        if not line.strip() or line.strip().startswith(("\\addlinespace", "\\midrule")):
            continue
        check(line.endswith("\\\\"), "Unexpected row in " + table)
        out.append([normalize(x) for x in line[:-2].split("&")])
    return out


def check_overview(tex, data, ext):
    # D3 has a shared lead and two cohorts in the same cell.
    upper = tex.split("\\midrule", 1)[1].split("\\bottomrule", 1)[0].strip()
    pieces = [s.strip() for s in upper.split("\\addlinespace[2pt]")]
    check(len(pieces) == 3, "Expected three datasets")
    stack = "\\shortstack[l]{"
    for tag, section in zip(("D1", "D2", "D3"), pieces, strict=True):
        want = [r for r in data if r[0] == tag]
        check(section.startswith(tag + " &") and section.endswith("\\\\"), tag + " row")
        lead, cell = [s.strip() for s in section[:-2].rsplit("&", 2)[1:]]
        check(all(lead == r[1] + "\\,h" for r in want), tag + " lead")
        cohort = cell.removeprefix(stack).removesuffix("}")
        got = [normalize(s.replace("\\to", "->").replace(": ", " ")) for s in cohort.split("\\\\")]
        check(got == [r[2] for r in want], tag + " evaluation cohorts")
    lower = tex.rsplit("\\midrule", 1)[1].split("\\bottomrule", 1)[0]
    for key, counts in ext.items():
        n, e, k = counts
        label, expected = (
            ("SEP onset", f"{n} labeled days\\\\{e} eligible, {k} onsets")
            if key == "SEP"
            else ("CME arrival", f"{n} shocks, {e} timing pairs\\\\{k} updates")
        )
        lines = [s for s in lower.splitlines() if s.startswith(label + " &")]
        check(
            len(lines) == 1
            and normalize(lines[0].split("&")[-1]).replace("} \\\\", "}\\\\")
            == stack + expected + "}\\\\",
            key + " counts",
        )


def check_zip(path, tables, ext):
    with ZipFile(path) as z:
        source = {}
        for name in ["main.tex", *FILES.values()]:
            check(
                z.namelist().count(name) == 1 and z.getinfo(name).file_size < 2_000_000,
                "Invalid member " + name,
            )
            source[name] = z.read(name).decode("utf-8")
            if name != "main.tex":
                check("\\input{" + name + "}" in source["main.tex"], "No input for " + name)
        for label, want in tables.items():
            tex = source[FILES.get(label, "main.tex")]
            if label == "dataset-overview":
                check_overview(tex, want, ext)
                continue
            got = extract_rows(tex, label)
            check(len(got) == len(want), f"{label} row count")
            for i, (row, expected) in enumerate(zip(got, want), 1):
                check(row == expected, f"{label} row {i} printed {row}, expected {expected}")


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--run", required=True, type=Path, help="Completed replay_paper.py directory")
    ap.add_argument("--out", required=True, type=Path, help="New directory for the checks")
    ap.add_argument("--paper", type=Path, help="Optional root-level Overleaf ZIP to compare")
    ap.add_argument("--sep", type=Path, help="SEP replay summary.json")
    ap.add_argument("--cme", type=Path, help="CME replay summary.json")
    ap.add_argument(
        "--follow-ups",
        action="store_true",
        help="Also run and check backup and orbit sensitivity studies",
    )
    ap.add_argument("--inputs", type=Path, help="Input cache if separate, for the backup study")
    ap.add_argument(
        "--expected", type=Path, help="75 reference tables if separate, for the backup study"
    )
    args = ap.parse_args()
    run = args.run
    fitted = verify_files(run)
    summary, loader = overview(run, fitted)
    control, models = comparisons(run)
    ext = events(args.sep, args.cme)
    args.out.mkdir(parents=True, exist_ok=False)
    tables = {
        "dataset-overview": summary,
        "calendar": control,
        "models": models,
        "bridge": bridge(run, args.out),
        "time": temporal(run),
        "choices": choices(run),
        "decisions": decisions(run),
        "loader": loader,
    }
    sources = dict(SOURCES)
    if args.follow_ups:
        tables["backup"] = followups(args)
        sources["backup"] = ["backup/summary.csv"]
    if args.paper:
        check_zip(args.paper, tables, ext)
    report = dict(
        status="matched" if args.paper else "rebuilt",
        paper_sha256=digest(args.paper) if args.paper else None,
        follow_ups=args.follow_ups,
        source_tables=sources,
        rows=tables,
        extension_counts=ext,
        unchecked_events=[n for n in ("SEP", "CME") if n not in ext],
    )
    (args.out / "tables.json").write_bytes((json.dumps(report, indent=2) + "\n").encode())
    print(report["status"], sum(map(len, tables.values())), "rows plus", len(ext), "event cohorts")
    if report["unchecked_events"]:
        print("Event cohorts not checked:", ", ".join(report["unchecked_events"]))


if __name__ == "__main__":
    main()
