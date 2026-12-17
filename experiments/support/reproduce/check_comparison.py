"""Mutation tests for compare_results. Use 52 core and decision tables or all 75 with --near-first."""
import argparse
import csv
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from compare_results import Comparison, identities, digest


def test(root,review=False,delivery=False,training=False,near_first=False):
    training = training or near_first
    delivery = delivery or training
    review = review or delivery
    index = identities(True,review=review,delivery=delivery,training=training,near_first=near_first)
    if any(digest(root / key) != value for key, value in index.items()):
        raise ValueError("Expected the registered extended references")
    rejected = []
    accepted = []

    def offset(delta):
        return lambda x: str(float(x) + delta)

    def change(key, field, edit, accept=False):
        ref = root/key
        case = Comparison(key, root, root)
        if ref.suffix == ".json":
            orig = json.loads(ref.read_bytes())
            altered = json.loads(ref.read_bytes())
            edit(altered)
        else:
            with ref.open(encoding="utf8", newline="") as f:
                rows = list(csv.reader(f))
            col = rows[0].index(field)
            rows[1][col] = edit(rows[1][col])
        with TemporaryDirectory() as tmp:
            try:
                if ref.suffix == ".json":
                    case.tree(altered, orig)
                else:
                    other = Path(tmp)/"changed.csv"
                    with other.open("x", encoding="utf8", newline="") as f:
                        csv.writer(f, lineterminator="\n").writerows(rows)
                    case.table(other, ref)
            except ValueError:
                if accept:
                    raise
                rejected.append([key, field])
            else:
                if not accept or case.changed != 1:
                    raise AssertionError(f"Unexpected acceptance {key} {field}")
                accepted.append([key, field])

    change("wind-history/summary.csv", "issued_a", offset(1.e-10))
    change("wind-history/summary.csv", "gap", lambda _: "nan")
    change("wind-history/summary.csv", "gap", offset(1.e-6))
    change("wind-history/historical-models.csv", "filled", offset(2.e-8))
    change("wind-history/historical-models.csv", "filled", lambda _: "")
    change("wind-history/historical-models.csv", "issue_utc", lambda x: x+"0")
    change("transfer/scores.csv", "phase", lambda _: "0")
    change("transfer/winners.csv", "possible", lambda _: "M")
    change("transfer/joint-winners.csv", "low", offset(1.e-8))
    change("transfer/joint.json", "feasible", lambda v: v[0].update(feasible=["BB"]))
    change("transfer/joint.json", "tolerance", lambda v: v[0].update(tolerance=1.e-15))
    change("study/comparisons.json", "binding", lambda v: v["wind_control"]["files"].update(a="0"*64))
    change("decision/early-calendar.csv", "target_utc", lambda x: x+"0")
    change("decision/early-models.csv", "strict", lambda _: "1.0")
    change("decision/early-models.csv", "ridge", offset(2.e-8))
    change("decision/choices.csv", "valid_last", lambda x: x+"0")
    change("decision/choices.csv", "service", lambda _: "T")
    change("decision/choices.csv", "common_tie", offset(1.e-10))
    change("decision/quarterly.csv", "always_t", lambda _: "R")
    change("decision/quarterly.csv", "delta_mse", lambda _: "inf")
    change("decision/annual.csv", "n", offset(1.e-10))
    change("decision/summary.csv", "service_wins", offset(1.e-10))
    change("decision/summary.csv", "upper", offset(1.e-6))
    change("wind-history/historical-models.csv", "filled", offset(1.e-12), True)
    change("wind-history/summary.csv", "gap", offset(1.e-12), True)
    change("decision/early-models.csv", "ridge", offset(1.e-11), True)
    change("decision/summary.csv", "gap", offset(1.e-11), True)
    if review:
        change("absolute/validation.csv", "service_mae", lambda _: "0")
        change("absolute/primary.csv", "winner", lambda x: x+"a")
        change("absolute/primary.csv", "scheduled", offset(1.e-10))
        change("absolute/decision.csv", "lower", offset(2.e-6))
        change("absolute/quarterly.csv", "service_mae", offset(1.e-12), True)
        change("review/by-phase.csv", "phase", lambda x: x+"0")
        change("review/by-phase.csv", "gained", offset(1.e-10))
        change("review/by-phase.csv", "windows", offset(1.e-10))
        change("review/summary.csv", "method", lambda x: x+"z")
        change("review/summary.csv", "width_before", lambda _: "inf")
        change("review/natural.csv", "unknown", offset(1.e-10))
        change("review/mistakes.csv", "removed", offset(1.e-10))
        change("review/minimum.csv", "allows_two", offset(1.e-10))
        change("review/by-phase.csv", "removed", offset(1.e-8), True)
    if delivery:
        change("delivery/choices.csv","service",lambda k: "R" if k=="T" else "T")
        change("delivery/choices.csv","delivered",offset(1.e-10))
        change("delivery/quarters.csv","n",offset(1.e-10))
        change("delivery/quarters.csv","common",lambda _: "0")
        change("delivery/quarters.csv","fixed_r_mse",lambda _: "nan")
        change("delivery/comparisons.csv","service_change",offset(1.e-10))
        change("delivery/comparisons.csv","gap_year_lo",offset(1.e-6))
        change("delivery/rotations.csv","negative",offset(1.e-10))
        change("delivery/choices.csv","service_gap_mse",offset(1.e-10),True)
        change("delivery/comparisons.csv","service",offset(1.e-10),True)
    if training:
        change("training/membership.csv","registered",offset(1.e-10))
        change("training/membership.csv","later",offset(1.e-10))
        change("training/membership.csv","added_sha256",lambda h: h[::-1])
        change("training/forecasts.csv","serve",offset(1.e-10))
        change("training/forecasts.csv","expanded",lambda _: "")
        change("training/forecasts.csv","bracketed",offset(2.e-8))
        change("training/comparisons.csv","strict",offset(1.e-10))
        change("training/comparisons.csv","new_gap",offset(1.e-6))
        change("training/cells.csv","verified",offset(1.e-10))
        change("training/leaveout.csv","excluded",lambda _: "all")
        change("training/scheduled.csv","full_mse_lower",lambda _: "0")
        change("training/scheduled.csv","active_unknown",offset(1.e-10))
        change("training/forecasts.csv","registered",offset(1.e-10),True)
        change("training/comparisons.csv","change",offset(1.e-9),True)
    if near_first:
        change("near-first/pairs.csv","phase",lambda _: "23")
        change("near-first/pairs.csv","nominees",lambda _: "XX")
        change("near-first/pairs.csv","low",offset(1.e-10))
        change("near-first/pairs.csv","mse_cost",offset(1.e-6))
        change("near-first/pairs.csv","rmse_upper",lambda _: "nan")
        change("near-first/summary.csv","excluded",offset(1.e-10))
        change("near-first/summary.csv","above_1",offset(1.e-10))
        change("near-first/summary.csv","within_0p1",offset(1.e-10))
        change("near-first/summary.csv","rmse_lower_median",offset(1.e-5))
        change("near-first/pairs.csv","first_rmse",offset(1.e-9),True)
        change("near-first/summary.csv","mse_cost_min",offset(1.e-9),True)
    return dict(status="passed", rejected=len(rejected), within_tolerance=len(accepted),
                rejected_fields=rejected, accepted_fields=accepted)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reference", type=Path, required=True)
    parser.add_argument("--out", type=Path)
    parser.add_argument("--review",action="store_true",help="Include MAE and verification studies")
    parser.add_argument("--delivery",action="store_true",help="Test all 67 tables")
    parser.add_argument("--training",action="store_true",help="Test all 73 tables")
    parser.add_argument("--near-first",action="store_true",help="Test all 75 tables")
    args = parser.parse_args()
    result = test(args.reference,args.review,args.delivery,args.training,args.near_first)
    if args.out:
        with args.out.open("x", encoding="utf8", newline="\n") as f:
            f.write(json.dumps(result, indent=2)+"\n")
    print(result["rejected"], "invalid changes rejected and", result["within_tolerance"],
          "small numerical changes accepted")
