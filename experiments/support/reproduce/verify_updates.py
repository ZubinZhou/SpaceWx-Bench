"""Run the forecast-update paper checks, offline, in a fresh directory.

Default: 108 result tables from bulletins, frozen predictions and aggregates. Add --legacy for D1-D3 (including
network replay and event-level alerts), --ap-cache for daily Ap, and
--magnet plus --kyoto for the paired feeds. Use --require-all for 156 tables. Without --legacy, --entry-cache
enables just the D2 event checks. See UPDATES.md for provider inputs.
"""

import argparse
from collections import Counter
from hashlib import sha256
import os
from pathlib import Path
import shutil
import subprocess
import sys
from time import monotonic

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))
from get_updates import inventory, download, REVISION
from updates import compare, need, write, digest


def cache_for_warning(old, cache, out):
    """Link the three source folders logically. No symlinks, no provider requests."""
    recent = old / "calendar/dst-grid/source/omni"
    dest = out / "omni"
    dest.mkdir(parents=True)
    for sub, start, end in [("decision", 1975, 1984), ("early", 1997, 2009), ("omni", 2023, 2025)]:
        folder = out / sub
        folder.mkdir(exist_ok=True)
        for year in range(start, end + 1):
            name = f"omni2_{year}.dat"
            source = recent if sub == "omni" else cache / sub
            shutil.copyfile(source / name, folder / name)
    return out


def run(a):
    start = monotonic()
    need(
        not a.require_all or a.legacy and a.ap_cache and a.magnet,
        "--require-all needs --legacy, --ap-cache, --magnet and --kyoto",
    )
    need(bool(a.magnet) == bool(a.kyoto), "Specify --magnet and --kyoto together")
    need(not a.omni or a.magnet, "--omni requires --magnet and --kyoto")
    need(not a.magnet or a.legacy or a.omni, "Paired feeds need --omni (repeatable) or --legacy")
    need(
        a.legacy or not any((a.kit, a.expected, a.cache)),
        "--kit, --expected and --cache need --legacy",
    )
    need(not a.continuity_extra or a.legacy, "--continuity-extra needs --legacy")
    need(not a.through_2025 or a.legacy, "--through-2025 needs --legacy for raw auditing")
    need(not a.ap_split or a.ap_cache, "--ap-split requires --ap-cache")
    ref = a.reference.resolve()
    out = a.out.resolve()
    need(not out.is_relative_to(ref), "Use an output outside the reference tree")
    out.mkdir(exist_ok=False, parents=True)
    slim = not any((a.legacy, a.entry_cache, a.magnet))
    download(ref, REVISION, ["forecasts", "outputs", "checks"], True, bulletins=slim)
    before = sha256((ROOT / "benchmark/update-results.json").read_bytes()).hexdigest()
    log = out / "logs"
    log.mkdir()
    env = os.environ.copy()
    env.update(
        PYTHONUTF8="1",
        PYTHONDONTWRITEBYTECODE="1",
        OMP_NUM_THREADS="1",
        OPENBLAS_NUM_THREADS="1",
        MKL_NUM_THREADS="1",
        NUMEXPR_NUM_THREADS="1",
    )
    steps = []

    def call(path, *args, stdlib=False):
        name = f"{len(steps) + 1:02}-{Path(path).stem}"
        print(name, path, flush=True)
        t = monotonic()
        file = log / (name + ".txt")
        cmd = [sys.executable, "-IBS" if stdlib else "-B", str(ROOT / path), *map(str, args)]
        with file.open("xb") as stream:
            status = subprocess.run(cmd, stdout=stream, stderr=subprocess.STDOUT, env=env)
        if status.returncode:
            print(file.read_bytes()[-2000:].decode("utf8", "replace"), file=sys.stderr)
            raise RuntimeError(f"See {file}")
        steps.append(dict(script=path, seconds=round(monotonic() - t, 2)))

    if a.legacy and not a.through_2025:
        extra = a.continuity_extra or a.legacy / "calendar/dst-grid/source/omni"
        prefix = extra / "omni2_2026_Jan-Sep.dat"
        need(
            prefix.is_file(),
            "Supply the pinned 2026 OMNI2 prefix via --continuity-extra, or explicitly omit only its raw check with --through-2025",
        )
        call("experiments/continuity/check_prefix.py", prefix, out / "prefix.json", stdlib=True)
    panels = out / "primary"
    opts = ["--reference", ref, "--out", panels]
    if not a.refit:
        opts += ["--reuse"]
    if a.legacy:
        opts += ["--legacy", a.legacy, "--network", ref / "forecasts/neural"]
        for k in ("cache", "expected", "kit"):
            if getattr(a, k):
                opts += ["--" + k, getattr(a, k)]
    call("reproduce/updates.py", *opts)
    call("reproduce/joint.py", "--reference", ref, "--out", out / "joint")
    audit = out / "checks"
    audit.mkdir()
    vintage = out / "vintages"
    call("experiments/vintages/study.py", "--reference", ref, "--out", vintage, stdlib=True)
    call("experiments/vintages/ranges.py", vintage, vintage / "ranges.csv", stdlib=True)
    call("experiments/vintages/check.py", vintage, audit / "vintages.json")
    inc = out / "increment"
    call("reproduce/increment.py", "--reference", ref, "--out", inc, stdlib=True)
    call(
        "reproduce/check_increment.py",
        "--reference",
        ref,
        "--study",
        inc,
        "--out",
        audit / "increment.json",
    )
    call("reproduce/check_increment_inputs.py", audit / "increment-input.json", stdlib=True)
    fine = out / "precision"
    call("experiments/vintages/precision.py", "--reference", ref, "--out", fine, stdlib=True)
    call("experiments/vintages/grouping.py", fine, "--reference", ref, stdlib=True)
    call(
        "experiments/vintages/check_precision.py",
        fine,
        inc / "effects.csv",
        audit / "precision.json",
    )
    extra = []
    if a.legacy:
        cache = a.cache or a.legacy / "inputs"
        call(
            "reproduce/check_submissions.py",
            "--run",
            panels,
            "--recent",
            a.legacy / "calendar/dst-grid/source/omni",
            "--cache",
            cache,
            "--out",
            out / "submissions",
        )
        extra = ["--templates", out / "submissions"]
    call(
        "reproduce/check_deadlines.py",
        "--tables",
        ref / "outputs",
        "--out",
        out / "portable",
        *extra,
        stdlib=True,
    )
    call("reproduce/check_bulletins.py", out / "bulletins", "--reference", ref, stdlib=True)
    call(
        "reproduce/check_learning.py",
        panels / "examples",
        panels / "forecasts/learning",
        out / "learning",
    )
    call("reproduce/bulletin_draws.py", out / "draws.csv")
    need(digest(out / "draws.csv") == digest(HERE / "bulletin_draws.csv"), "Bootstrap draws")
    earlier = out / "decade"
    call("experiments/decade/study.py", earlier)
    call(
        "experiments/decade/check.py",
        earlier,
        "--increment",
        inc,
        "--report",
        audit / "decade.json",
    )
    seven = out / "seven"
    frozen = ref / "forecasts/rolling"
    call("experiments/seven/score.py", seven)
    call("experiments/seven/exact.py", frozen, seven)
    call(
        "experiments/seven/check.py",
        seven,
        frozen,
        ref / "outputs/deadlines",
        "--report",
        audit / "seven.json",
    )
    call("experiments/seven/links.py", "--check", ref / "checks/links.json", stdlib=True)
    call("experiments/seven/test_coherence.py")
    inv = out / "inverse"
    call("experiments/seven/inverse.py", inv)
    call("experiments/seven/check_inverse.py", inv, "--report", audit / "inverse.json")
    associations = out / "wire-constraints"
    call("experiments/evening/linkage.py", associations)
    call("experiments/evening/versions.py", associations)
    call("experiments/evening/check_linkage.py", associations, audit / "wire-constraints.json")
    end_days = out / "evening"
    call("experiments/evening/score_x.py", end_days)
    call("experiments/evening/check_x.py", end_days, audit / "evening.json")
    call(
        "experiments/evening/test_submit.py",
        "--out",
        out / "evening-entry",
        "--tables",
        end_days,
        stdlib=True,
    )
    peak = out / "outlook"
    call("experiments/outlook/impact.py", peak)
    call("experiments/outlook/check.py", peak, audit / "outlook.json")
    call(
        "experiments/outlook/test_submit.py",
        "--out",
        out / "outlook-entry",
        "--tables",
        peak,
        stdlib=True,
    )
    basis = ref / "forecasts/aggregate"
    continuous = out / "continuity"
    call("experiments/continuity/test_rules.py")
    call(
        "experiments/continuity/report.py", basis, continuous, "--audit", audit / "aggregation.json"
    )
    if a.legacy:
        yearly = out / "annual-proof"
        yearly_recent = a.legacy / "calendar/dst-grid/source/omni"
        raw_basis, raw_scores = basis, continuous
        if a.through_2025:
            complete = out / "annual-full-years"
            call(
                "experiments/continuity/complete_years.py", basis, continuous, complete, stdlib=True
            )
            raw_basis, raw_scores = (
                complete / "forecasts/aggregate",
                complete / "outputs/continuity",
            )
        call(
            "experiments/continuity/check_raw.py",
            "--cache",
            cache / "decision",
            "--history",
            cache / "early",
            "--recent",
            yearly_recent,
            "--extra",
            a.continuity_extra or yearly_recent,
            "--basis",
            raw_basis,
            "--forecasts",
            ref / "forecasts/continuity",
            "--rolling",
            frozen,
            "--out",
            yearly,
        )
        call(
            "experiments/continuity/check_results.py",
            raw_basis,
            yearly,
            raw_scores,
            audit / "continuity.json",
        )
    if a.legacy and a.refit:
        yearly_recent = a.legacy / "calendar/dst-grid/source/omni"
        call(
            "reproduce/refit_years.py",
            "--cache",
            cache,
            "--recent",
            yearly_recent,
            "--extra",
            a.continuity_extra or yearly_recent,
            "--rolling",
            panels / "forecasts/rolling",
            "--out",
            out / "annual-refit",
            "--jobs",
            a.annual_jobs,
            *(["--through-2025"] if a.through_2025 else []),
        )
    transfer_fit = bool(a.legacy and a.refit and not a.through_2025)
    transfer = out / "replication"
    call(
        "experiments/replication/replay.py",
        "--reference",
        ref,
        "--out",
        transfer,
        *(
            [
                "--refit",
                "--recent",
                yearly_recent,
                "--prefix",
                (a.continuity_extra or yearly_recent) / "omni2_2026_Jan-Sep.dat",
            ]
            if transfer_fit
            else []
        ),
    )
    call(
        "experiments/replication/test_task.py",
        "--reference",
        ref,
        "--out",
        out / "fusion",
        stdlib=True,
    )
    need(
        digest(out / "fusion/report.json") == digest(ref / "checks/fusion.json"),
        "Participant reproduction",
    )
    expected = {
        "replication": transfer / "tables",
        "continuity": continuous,
        "wire-constraints": associations,
        "evening": end_days,
        "outlook": peak,
        "inverse": inv,
        "seven": seven,
        "decade": earlier,
        "vintages": vintage,
        "increment": inc,
        "precision": fine,
        "shared": out / "joint/outputs/shared",
    }
    if a.legacy or a.entry_cache:
        obs = a.entry_cache or cache_for_warning(a.legacy, cache, out / "entry-input")
        entry = out / "entry"
        call(
            "experiments/entry/evaluate.py",
            "--reference",
            ref,
            "--check",
            "--cache",
            obs,
            "--out",
            entry,
            *([] if a.refit else ["--reuse"]),
        )
        call(
            "experiments/entry/check.py",
            "--reference",
            ref,
            "--cache",
            obs,
            "--study",
            entry,
            "--out",
            audit / "entry.json",
        )
        call(
            "experiments/entry/test_input.py",
            "--reference",
            ref,
            "--cache",
            obs,
            "--out",
            out / "warning-cli",
            stdlib=True,
        )
        expected["entry"] = entry
    if a.magnet:
        archives = a.omni or [cache / "early", a.legacy / "calendar/dst-grid/source/omni"]
        streams = out / "streams"
        call(
            "experiments/streams/replay.py",
            "--out",
            streams,
            "--reference",
            ref,
            "--magnet",
            a.magnet,
            "--kyoto",
            a.kyoto,
            *(arg for folder in archives for arg in ("--omni", folder)),
            *(["--refit"] if a.refit else []),
        )
        expected["streams"] = streams / "outputs/streams"
    if a.ap_cache:
        dest = out / "ap"
        call(
            "experiments/dispatch/replay.py",
            "--cache",
            a.ap_cache,
            "--out",
            dest,
            "--reference",
            ref,
            *(["--split", a.ap_split] if a.ap_split else []),
        )
        call(
            "experiments/dispatch/overlap.py",
            dest / "private",
            dest / "outputs/dispatch",
            audit / "dispatch-pairs.json",
        )
        call("reproduce/check_dispatch.py", dest, out / "ap-cli", stdlib=True)
        expected["dispatch"] = dest / "outputs/dispatch"

    # Every requested table must be reconstructed. Do not fill an unavailable
    # output with its reference. The combined directory feeds update_tables.py.
    omit = set()
    if not a.legacy:
        omit.update(("registered", "rolling", "blend", "deadlines", "exceedance", "neural"))
    if "entry" not in expected:
        omit.add("entry")
    if not a.ap_cache:
        omit.add("dispatch")
    if not a.magnet:
        omit.add("streams")
    seen = {}
    groups = Counter()
    for key, meta in inventory().items():
        if not key.startswith("outputs/"):
            continue
        _, group, filename = key.split("/")
        if group in omit:
            continue
        file = expected.get(group, panels / "outputs" / group) / filename
        match = compare(file, ref / key)
        need(match["rows"] == meta["rows"], "Row count")
        need(match["max_abs"] < 1.0e-10, "Numerical tolerance exceeded")
        if group in expected:
            need(match["byte_identical"], "Different bytes in " + key)
        dest = out / key
        dest.parent.mkdir(exist_ok=True, parents=True)
        shutil.copyfile(file, dest)
        seen[key] = dict(sha256=digest(dest), **match)
        groups[group] += 1
    n = (
        108
        + 27 * int(bool(a.legacy))
        + 5 * int("entry" in expected)
        + 5 * int(bool(a.ap_cache))
        + 11 * int(bool(a.magnet))
    )
    need(len(seen) == n and (not a.require_all or n == 156), "Incomplete scope")
    report = dict(
        status="passed",
        tables=n,
        rows=sum(m["rows"] for m in seen.values()),
        byte_identical=sum(m["byte_identical"] for m in seen.values()),
        largest_absolute_difference=max(m["max_abs"] for m in seen.values()),
        omitted_groups=sorted(omit),
        refit_cpu=a.refit,
        refit_annual=bool(a.legacy and a.refit),
        refit_transfer=transfer_fit,
        annual_raw_end_exclusive=("2026-01-01" if a.through_2025 else "2026-10-01")
        if a.legacy
        else None,
        replay_network=bool(a.legacy),
        inventory_sha256=before,
        reviewed_forecasts="bulletins" if slim else "all",
        groups=dict(groups),
        steps=steps,
        files=seen,
        seconds=round(monotonic() - start, 2),
    )
    write(out / "report.json", report)
    print(
        "Verified",
        n,
        "tables,",
        report["rows"],
        "rows, max |difference|",
        report["largest_absolute_difference"],
        "in",
        report["seconds"],
        "s",
    )
    if omit:
        print("Outside this run:", ", ".join(sorted(omit)))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for name in (
        "out",
        "reference",
        "legacy",
        "cache",
        "expected",
        "kit",
        "entry-cache",
        "continuity-extra",
        "ap-cache",
        "ap-split",
        "magnet",
        "kyoto",
    ):
        p.add_argument("--" + name, type=Path, required=name in ("out", "reference"))
    p.add_argument(
        "--refit", action="store_true", help="Refit CPU baselines, not the neural networks"
    )
    p.add_argument(
        "--annual-jobs",
        type=int,
        choices=(1, 2),
        default=1,
        help="Added-year workers with --legacy and --refit",
    )
    p.add_argument(
        "--through-2025",
        action="store_true",
        help="With --legacy, use raw OMNI2 only through 2025 and still score 2026 from released statistics and probabilities",
    )
    p.add_argument("--omni", action="append", type=Path)
    p.add_argument("--require-all", action="store_true")
    run(p.parse_args())
