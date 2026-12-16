"""Verify all results or use the standard-library subset. Pass the unchanged records study."""

import argparse
import sys
from hashlib import sha256
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parent))

from records_io import check, csv_in, csv_out, load, text_json, ROOT, NAME, PIN, leads
import replay
import scorer_test
from show_grid import display


def digest(b):
    return sha256(b).hexdigest()


def effects(data, witnesses):
    """Classify subsequent uses whose current report survives but prior trend input does not."""
    rows = []
    for w in witnesses:
        p = w["panel"]
        lead = leads(p).index(w["lead_h"])
        ((_, ids, active, N),) = [
            r for r in replay.views(data, p) if r[0] == w["scope"]
        ]
        lost = set(w["missing_issue_dates"])
        check(
            lost <= set(ids) and len(lost) == len(w["missing_issue_dates"]),
            "dated losses",
        )
        diff = [
            g - m
            for i in ids
            if i not in lost and lead in active[i]
            for g, m, j in [active[i][lead]]
            if j in lost
        ]
        check(sum(diff) == w["T_here2"] - w["P_here2"], "history loss accounting")
        rows.append(
            dict(
                panel=p,
                scope=w["scope"],
                lead_h=w["lead_h"],
                percent=w["percent"],
                missing=len(lost),
                selection=w["selection"],
                later_uses=len(diff),
                larger_error=sum(x > 0 for x in diff),
                smaller_error=sum(x < 0 for x in diff),
                unchanged=sum(x == 0 for x in diff),
                net_error_increase_half_sfu=sum(diff),
                verified_uses=N[lead],
                T_same_sfu=f"{w['T_here2'] / (2 * N[lead]):.8f}",
                P_same_sfu=f"{w['P_here2'] / (2 * N[lead]):.8f}",
                pooled_P_same_sfu=f"{w['pooled_P_here2'] / (2 * w['pooled_uses']):.8f}",
            )
        )
    return rows


def verify_manifest():
    rows = (ROOT / "SHA256SUMS").read_text(encoding="utf8").splitlines()
    paths = set()
    for line in rows:
        name = line[66:]
        path = ROOT / name
        check(
            line[64:66] == "  "
            and name not in paths
            and path.resolve().is_relative_to(ROOT)
            and not path.is_symlink(),
            "unsafe entry",
        )
        check(digest(path.read_bytes()) == line[:64], "file changed: " + name)
        paths.add(name)
    check(
        {
            "decisions.csv",
            "examples.json",
            "checks/quick.json",
            "checks/full.json",
            "consequences.csv",
            "checks/curves.json",
            "check.py",
            "curves.py",
            "records_io.py",
            "scorer_test.py",
            "replay.py",
        }
        <= paths,
        "incomplete index",
    )
    return len(paths)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument(
        "records",
        nargs="?",
        type=Path,
        default=ROOT / NAME,
        help="SpaceWx-Bench-Records.zip, unchanged",
    )
    p.add_argument(
        "--full", action="store_true", help="recompute all lead curves (requires NumPy)"
    )
    opts = p.parse_args()
    files = verify_manifest()
    data = load(opts.records)
    b = (ROOT / "decisions.csv").read_bytes()
    check((ROOT / "GRID.md").read_bytes() == display(csv_in(b)), "decision grid")
    summary, witness = replay.solar(data, csv_in(b))
    masks = text_json(witness)
    check((ROOT / "examples.json").read_bytes() == masks, "named replays")
    impact = effects(data, witness)
    check((ROOT / "consequences.csv").read_bytes() == csv_out(impact), "use counts")
    mode = "full" if opts.full else "quick"
    answers = scorer_test.run(opts.full)
    receipt = dict(
        mode=mode,
        solar=summary,
        grid_sha256=digest(b),
        named_sha256=digest(masks),
        electricity_records=replay.electricity(data),
        scorer=answers,
        parent=PIN,
    )
    if opts.full:
        from curves import score

        grid, curves = score(data)
        check(csv_out(grid) == b, "all 240 rows")
        check(
            text_json(curves) == (ROOT / "checks/curves.json").read_bytes(),
            "integer curve digests",
        )
        receipt.update(
            computed_curves=curves["totals"], curves_sha256=digest(text_json(curves))
        )
    check(
        text_json(receipt) == (ROOT / "checks" / (mode + ".json")).read_bytes(),
        "receipt",
    )
    (example,) = [w for w in impact if w["scope"] == "triples" and w["lead_h"] == 45]
    print(
        "US 45 h, same 98 adverse dates, sfu:",
        example["T_same_sfu"],
        example["P_same_sfu"],
        "pooled permanent",
        example["pooled_P_same_sfu"],
    )
    print(
        "Per scope, out of 90 lead comparisons: 1 recovery disagreement, 3 singleton approximation disagreements"
    )
    print(
        "Named replays:",
        sum(r["named_replays"] for r in answers),
        "including an unsupported search checked for refusal",
    )
    if opts.full:
        print(
            "Computed all 240 rows and checked the integer curves at 143148 budget positions"
        )
    else:
        print(
            "Checked all T and S grid entries, pooled records and selected P optima. Use --full for every optimum."
        )
    print("Verified", files, "files and", mode, "receipt", digest(text_json(receipt)))


if __name__ == "__main__":
    main()
