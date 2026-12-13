"""Rebuild all manuscript figures from a verified replay and six hash-pinned inputs.

Use a separate plotting environment. No TeX installation is needed. A supplied
Overleaf ZIP is read without extraction. The checker never modifies the ZIP.
"""

import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import sys
import time
from urllib.error import URLError
from urllib.request import Request, urlopen
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
LOCK = json.loads((HERE / "figure-hashes.json").read_bytes())
EXPERIMENTS = ROOT / "experiments"


def need(condition, message):
    if not condition:
        raise ValueError(message)


def digest(x):
    return sha256(x.read_bytes()).hexdigest()


def read(x):
    return json.loads(x.read_bytes())


def acquire(url, target, expected, offline):
    if not target.exists():
        if offline:
            raise FileNotFoundError(target)
        request = Request(url, headers={"User-Agent": "SpaceWx-Bench figure replay"})
        for attempt in range(3):
            try:
                with urlopen(request, timeout=60) as stream:
                    data = stream.read(2_000_001)
                break
            except (URLError, OSError):
                if attempt == 2:
                    raise
                time.sleep(2 + attempt)
        need(sha256(data).hexdigest() == expected, "Source changed: " + url)
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open("xb") as f:
            f.write(data)
    need(digest(target) == expected, "Changed file: " + str(target))


def assets(cache, offline):
    img = LOCK["aia"]
    acquire(img["url"], cache / img["file"], img["sha256"], offline)
    github = "https://raw.githubusercontent.com/ZubinZhou/SpaceWx-Bench/" + LOCK["materials"] + "/"
    for name, h in LOCK["supplements"].items():
        acquire(github + name, cache / name, h, offline)


def verify_replay(run):
    receipt = read(run / "paper-verification.json")
    need(
        receipt["status"] == "passed" and receipt["tables"] == 75,
        "Complete the 75-table replay first",
    )

    def pinned(name, sha):
        need(digest(run / name) == sha, "Replay file changed: " + name)

    for name in ("paper-comparison.json", "verification.json"):
        pinned(name, receipt["proofs"][name])
    summary = read(run / "paper-comparison.json")
    need(summary["status"] == "passed", "Comparison failed")
    for name in (
        "transfer/joint.json",
        "transfer/scores.csv",
        "decision/quarterly.csv",
        "decision/summary.csv",
        "delivery/rotations.csv",
        "delivery/comparisons.csv",
        "review/summary.csv",
        "study/curve.csv",
        "study/crossings.json",
    ):
        pinned(name, summary["files"][name]["sha256"])
    pinned(
        "transfer/scoring.json", read(run / "verification.json")["proofs"]["transfer/scoring.json"]
    )
    pinned("transfer/forecast-seal.json", read(run / "transfer/scoring.json")["forecast_seal_sha256"])
    local = "pvo-issuance-local.csv"
    pinned("transfer/" + local, read(run / "transfer/forecast-seal.json")["files"][local])
    return digest(run / "paper-verification.json")


def render(run, inputs, cache, out, first_library):
    def draw(script, *args):
        environment = dict(os.environ, MPLBACKEND="Agg", PYTHONNOUSERSITE="1")
        environment.pop("PYTHONPATH", None)
        if first_library and script == "figures/observations":
            environment["PYTHONPATH"] = str(first_library.resolve(strict=True))
        subprocess.run(
            [sys.executable, "-B", EXPERIMENTS / (script + ".py"), *args],
            check=True,
            env=environment,
        )

    core = cache / "companions/time-transfer"
    # The observation renderer verifies each source file before opening the FITS.
    draw(
        "figures/observations",
        cache,
        out,
        "--omni-dir",
        run / "calendar/dst-grid/source/omni",
        "--coho-dir",
        inputs / "spacecraft",
    )
    cal = run / "calendar"
    draw(
        "calendar-selection/figure/plot",
        "--d1",
        cal / "input-grid/d1/scores.json",
        "--d2",
        cal / "dst-grid/study.json",
        "--d3",
        cal / "input-grid/d3/scores.json",
        "--out",
        out / "calendar",
    )
    draw(
        "time-transfer/plot",
        "--study",
        run / "transfer",
        "--cache",
        inputs / "transfer",
        "--out",
        out / "crossing",
    )
    draw("dst-history/decision/backup/plot", "--results", core / "backup", "--out", out)
    draw("dst-history/decision/plot", "--results", run / "decision", "--out", out)
    draw("dst-history/decision/delivery/plot", "--results", run / "delivery", "--out", out)
    draw("time-transfer/review/plot", "--results", run / "review", "--out", out)
    draw(
        "review-intervals/plot",
        "--summary",
        core / "review-intervals/summary.csv",
        "--controls",
        core / "review-intervals/controls/summary.csv",
        "--out",
        out / "possible",
    )
    draw("coverage-robustness/plot", "--study", run / "study", "--out", out / "fallback")
    draw("figures/coverage", "--run", run, "--out", out)
    draw(
        "coverage-masks/plot",
        "--manuscript",
        "--report",
        cache / "missingness/mask_report.json",
        "--out",
        out / "mask_effects.pdf",
    )


def compare(out, paper):
    expected = LOCK["pdf_sha256"]
    actual = {p.name: digest(p) for p in sorted(out.glob("*.pdf"))}
    need(set(expected) == set(actual) and len(actual) == 11, "Missing or extra figure")
    if paper:
        need(digest(paper) == LOCK["archive_sha256"], "Use the Overleaf ZIP specified in FIGURES.md")
        with ZipFile(paper) as z:
            figures = {n: sha256(z.read("figures/" + n)).hexdigest() for n in expected}
        need(figures == expected, "Unexpected source figures")
    exact = [n for n, h in actual.items() if h == expected[n]]
    different = [n for n in actual if n not in exact]
    # A variant qualifies only by its complete file digest. See FIGURES.md for
    # the separate pixel and PDF object checks of these four exact files.
    known = [n for n in different if actual[n] in LOCK["checked_variants"].get(n, [])]
    unknown = [n for n in different if n not in known]
    return dict(rendered=actual, byte_identical=exact, checked_variants=known, unrecognized=unknown)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--run", type=Path, required=True, help="Completed replay_paper.py directory")
    ap.add_argument("--inputs", type=Path, help="Original replay cache if separate")
    ap.add_argument(
        "--assets", type=Path, required=True, help="Separate cache for five reports and one FITS file"
    )
    ap.add_argument("--out", type=Path, required=True, help="New output directory")
    ap.add_argument("--paper", type=Path, help="Check the registered Overleaf ZIP too")
    ap.add_argument("--offline", action="store_true", help="Require all six extra inputs locally")
    ap.add_argument(
        "--first-library",
        type=Path,
        help="Optional trusted directory installed from first-figure.lock for the observations figure",
    )
    ap.add_argument(
        "--require-exact",
        action="store_true",
        help="Fail if any regenerated PDF differs byte for byte",
    )
    args = ap.parse_args()
    if args.out.exists():
        ap.error("Use a new output directory")
    if args.first_library:
        need(
            (args.first_library / "matplotlib-3.10.8.dist-info/METADATA").is_file(),
            "Install first-figure.lock in a dedicated folder",
        )
    inputs = args.inputs or args.run / "inputs"
    proof = verify_replay(args.run)
    assets(args.assets, args.offline)
    args.out.mkdir(parents=True, exist_ok=False)
    render(args.run, inputs, args.assets, args.out, args.first_library)
    comparison = compare(args.out, args.paper)
    known, unknown = comparison["checked_variants"], comparison["unrecognized"]
    status = "unrecognized" if unknown else "checked_variants" if known else "byte_exact"
    report = dict(
        status=status,
        separate_first_library=bool(args.first_library),
        replay_sha256=proof,
        paper_sha256=digest(args.paper) if args.paper else None,
        lock_sha256=digest(HERE / "figure-hashes.json"),
        **comparison,
    )
    (args.out / "figure-check.json").write_bytes((json.dumps(report, indent=2) + "\n").encode())
    print(
        "Generated 11 PDFs.",
        len(comparison["byte_identical"]),
        "byte-identical to the published figures.",
    )
    if known:
        print("Previously checked render variants:", *known)
    if unknown:
        print("Unrecognized PDFs:", *unknown)
    if unknown or (args.require_exact and known):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
