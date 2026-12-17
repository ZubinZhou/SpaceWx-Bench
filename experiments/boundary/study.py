"""Rebuild the service, cutoff, archive and candidate-budget tables from frozen forecasts."""

import argparse
import statistics
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "choice" / "src"))
from common import MODELS, need, save, write
from metrics import panel, outcomes, cutoff
from paired import together
from necessary import necessary
from joint import BANK, RULES, compiler, exact, make


def experiment():
    old = cutoff(outcomes(panel(BANK, "fixed-valid24")))
    new = cutoff(outcomes(panel(BANK, "rolling-year25")))
    recal = cutoff(outcomes(panel(BANK, "fixed-year25")), refresh=True)
    # Original five rosters. Only the service whose warnings we examine changes.
    for key in ("fixed-year25", "fixed-year26"):
        for name in MODELS[:5]:
            yield "services", key, "2024", old, name, "paper", 2
        yield "one_run", key, "2024", old, "linear", "paper", 1
    # Only the six core methods have all these alternative input grids.
    for key in ("fixed-year25", "fixed-year26"):
        for suffix in ("", "-modified", "-wmo"):
            yield "archives", key + suffix, "2024", old, "linear", "core", 2
    for key, threshold in (("fixed-later", recal), ("rolling-later", new)):
        yield "policy", key, "2024", old, "linear", "core", 2
        yield "policy", key, "2025", threshold, "linear", "core", 2


def run(folder, exe, repetitions):
    summaries, budgets, clocks, details = [], [], [], {}
    for group, key, year, q, name, roster, runs in experiment():
        d = panel(BANK, key)
        data, bank = make(d, q, name, roster, runs)
        out = exact(d, data, bank, exe)
        tag = "/".join([group, key, year, name])
        c = out["cases"]
        b = out["bounds"]
        main = b[RULES[0]]
        count = out["hits"][0]

        def ids(which):
            return " ".join(map(str, c[which]["files"])) if which in c else ""

        row = dict(
            group=group,
            panel=key,
            calibration=year,
            service=name,
            rosters=len(out["rosters"]),
            runs=runs,
            files=d.n,
            targets=d.t,
            lists=out["scanned"],
            feasible=out["fixed"],
            intact=count,
            false_h_sum=sum(c["intact"]["false_hours_by_lead"]),
            max_fixed=main["max_fixed"],
            remaining_fixed=count - main["max_fixed"],
            max_no_new=main["max_no_new"],
            remaining_no_new=count - main["max_no_new"],
            two_fixed=main["two_fixed"],
            two_no_new=main["two_no_new"],
            first=b["continuous_first"]["max_fixed"],
            joint=b["all_four"]["max_fixed"],
            min_f_joint=b["all_four"]["min_changes_for_two"],
            shared24=out["two_shared"],
            short_size=len(c["shortest"]["files"]) if "shortest" in c else "",
            score_low=out["score_net_range"][0],
            score_high=out["score_net_range"][1],
            worst=ids("fixed_0"),
            no_new=ids("no_new_0"),
            score=ids("score"),
        )
        summaries.append(row)
        details[tag] = dict(threshold=out["cutoffs"], bounds=b, examples={})
        for k in ("fixed_0", "no_new_0", "score", "shortest", "same_size_score", "shared"):
            if k not in c:
                continue
            r = c[k]
            details[tag]["examples"][k] = dict(
                files=r["files"],
                lost=r["lost"][0],
                gained=r["gained"][0],
                common=r["common"],
                changes=r["changed"][0],
                additions=r["added"][0],
                delta_brier_x1000=r["delta_brier_x1000"],
            )
        print(
            tag,
            "intact",
            count,
            "max fixed",
            row["max_fixed"],
            "no additions",
            row["max_no_new"],
            flush=True,
        )
        if group != "services":
            continue
        # Same count for all models within a period. The order of the matched
        # candidates is determined by the service's own loss, then run endpoints.
        trial = []
        for i in range(repetitions):
            lines = subprocess.check_output(
                [exe, "screen"], cwd=exe.parent, text=True
            ).splitlines()
            numbers = [[int(x) for x in line.split()[1:]] for line in lines]
            size, tried, feasible, best, count_best = numbers[0]
            first, tied = numbers[-1]
            got = next(r for r in out["by_size"] if r["files"] == size)
            need(feasible == got["feasible"] and best == got["max_net"], "screen vs exact")
            trial.append(numbers[1:-1])
        for label, columns in zip(["1", "10", "100", "1000", "1%"], zip(*trial), strict=True):
            take, found = columns[0][:2]
            need(
                all(r[:2] == [take, found] for r in columns)
                and (take >= first) == (found == best),
                "screen",
            )
            base = dict(
                panel=key,
                service=name,
                length=size,
                lists=tried,
                feasible=feasible,
                best=best,
                ties=count_best,
                first=first,
                tied_score=tied,
                budget=label,
                checked=take,
                found=found,
            )
            budgets.append(base)
            clocks.append(
                dict(
                    **base,
                    repeat=repetitions,
                    exact_us=statistics.median(z[2] for z in columns),
                    screen_us=statistics.median(z[3] for z in columns),
                )
            )
    write(folder / "comparison.csv", summaries)
    write(folder / "screen.csv", budgets)
    save(folder / "examples.json", details)
    write(folder / "timing.csv", clocks)
    save(folder / "local.json", necessary(BANK))
    joint = {}
    for year in ("25", "26"):
        fixed = panel(BANK, "fixed-year" + year)
        old = cutoff(outcomes(panel(BANK, "fixed-valid24")))
        joint["year" + year] = together([(m, fixed, old, m, "paper") for m in MODELS[:5]], exe)
    fixed = panel(BANK, "fixed-later")
    rolling = panel(BANK, "rolling-later")
    recal = cutoff(outcomes(panel(BANK, "fixed-year25")), refresh=True)
    updated = cutoff(outcomes(panel(BANK, "rolling-year25")))
    pairs = [
        ("old", fixed, old, "linear", "core"),
        ("threshold", fixed, recal, "linear", "core"),
        ("fit", rolling, old, "linear", "core"),
        ("updated", rolling, updated, "linear", "core"),
    ]
    joint["policies"] = together(pairs, exe)
    joint["both"] = together([pairs[0], pairs[-1]], exe)
    save(folder / "paired.json", joint)
    reference = HERE / "tables"
    for name in ("comparison.csv", "screen.csv", "examples.json", "paired.json", "local.json"):
        if (reference / name).is_file():
            need(
                (folder / name).read_bytes() == (reference / name).read_bytes(),
                "Mismatch: " + name,
            )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--repeat", type=int, default=7)
    parser.add_argument("--cxx")
    args = parser.parse_args()
    need(
        __debug__ and sys.byteorder == "little" and args.repeat > 0,
        "Use normal Python on a little-endian host",
    )
    args.out.mkdir(parents=True, exist_ok=False)
    with tempfile.TemporaryDirectory() as tmp:
        run(args.out, compiler(Path(tmp), args.cxx), args.repeat)
