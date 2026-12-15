"""Six short calculations from the frozen download, using only the Python standard library.

Run python -IBS reader.py SpaceWx-Bench-Six.zip. No code from the ZIP is executed.
These checks reuse recorded inputs and intermediate scores. They do not fit models,
simulate sampling, establish real-time delivery or validate a submission.
"""
import csv
import hashlib
import io
import json
from collections import Counter
from fractions import Fraction
from pathlib import Path
from statistics import mean
import sys
import zipfile

ARCHIVE = "e21fe303ba9137c90dc187a2eb490052756dad178fec0e779e08cd3ad7d736a3"
ERAS = ("2013-19", "2020-22", "2023-25", "2026-Q3")
UPDATE = "strict_base_72_24"


def nested(parent, name):
    return zipfile.ZipFile(io.BytesIO(parent.read(name)))


def rows(z, path, **where):
    records = csv.DictReader(io.StringIO(z.read(path).decode("utf8")))
    return [r for r in records if all(r[k] == v for k, v in where.items())]


def wind(z):
    # Contribution per scored date. The total must include dates on which both rules hold.
    answer = {}
    for comparison in (UPDATE, "strict_current_72_24"):
        service = rows(z, "reported/second/wind_service.csv", comparison=comparison)
        n = sum(int(r["verified"]) for r in service)
        by_action = {r["scope"]: int(r["verified"]) for r in service}
        assert by_action == dict(first=42, replace=452, hold=177) and n == 671
        parts = {r["scope"]: (float(r["old_mse"])-float(r["new_mse"])) *
                 int(r["verified"]) / n for r in service}
        answer[comparison] = dict(verified=n, first=round(parts["first"], 6),
                                  total=round(sum(parts.values()), 6))
    return answer


def storms(z):
    # Differences are Dst loss minus wind loss. Signed contributions need not lie in [0,1].
    data = rows(z, "companions/increment/results/storm/risks.csv", learner="tree")
    answer = {}
    for event in ("entry", "occupancy"):
        for subset in ("all", "complete", "any_gap"):
            yearly = {int(r["period"]): r for r in data if r["period"].isdigit()
                      and r["event"] == event and r["sample"] == subset}
            assert sorted(yearly) == list(range(1975, 2026))
            n = sum(int(r["n"]) for r in yearly.values())
            diff = {yr: float(r["sum_D_minus_W"]) for yr, r in yearly.items()}
            total = sum(diff.values())
            answer[event+"_"+subset] = dict(n=n, difference=round(1000*total/n, 6))
            if (event, subset) == ("occupancy", "all"):
                early = sum(x for yr, x in diff.items() if yr <= 1996)
                answer["early_share_percent"] = round(100*early/total, 4)
    return answer


def transfer(z):
    # Equal weight per orbit. Missing-outcome contributions are sums on the same dates.
    answer = {}
    for mission in ("solo", "psp"):
        group = rows(z, "reported/groups.csv", task=mission, comparison=UPDATE, part="total")
        for support in ("standard", "wide"):
            def average(*fields):
                return mean(sum(float(g[k]) for k in fields)/int(g["scheduled"]) for g in group)
            low = average("gain", "missing_"+support+"_low")
            high = average("gain", "missing_"+support+"_high")
            half = low / 2 + average("movement") / 4
            answer[mission+"_"+support] = dict(orbits=len(group),
                range_full=[round(low, 3), round(high, 3)], minimum_half=round(half, 3))
    return answer


def geomagnetic(z):
    # Keep the warning count fixed within every day by rotating all eight bins.
    answer = {}
    for era in ERAS:
        filters = dict(period=era, scope="calendar", comparison="P1", verifier="gfz")
        profile, = rows(z, "reported/second/profiles.csv", comparator="mean", **filters)
        days = rows(z, "reported/second/kp_events.csv", unit="day", **filters)
        bins = rows(z, "reported/final/phase_warnings.csv", **filters)
        hits = {int(r["shift"]): int(r["hits"]) for r in bins}
        assert sorted(hits) == list(range(8)) and len({r["warnings"] for r in bins}) == 1
        warnings = int(bins[0]["warnings"])
        if not int(profile["changed"]):
            assert warnings == 0
            answer[era] = None  # No contrast, including for the error comparison.
            continue
        answer[era] = dict(gain=round(float(profile["old_mse"])-float(profile["new_mse"]), 6),
            day_hits_false_alarms={r["method"]: [int(r["hits"]), int(r["false_alarms"])]
                                   for r in days if r["method"] in ("mean", "issued")},
            bin_warnings=warnings, observed_hits=hits[0], average_over_rotations=mean(hits.values()))
    return answer


def flares(z):
    # Recover integer totals under the whole-percent probability grid and binary labels.
    answer = {}
    for era in ERAS:
        low, high = Fraction(0), Fraction(1)
        margins = []
        for service in ("DSF", "PRE"):
            row, = rows(z, "reported/second/x_bounds.csv", version="wide", period=era,
                        comparison=service+"_TDF.48_24.cap")
            scale = int(row["scheduled"]) * 10000
            values = [Fraction(row[k])*scale for k in ("gain_low", "gain_high", "movement")]
            assert all(abs(v-round(v)) < Fraction(1, 1000) for v in values)
            lower, upper, motion = map(round, values)
            assert lower <= upper and motion >= 0
            if not motion:
                assert lower == upper == 0
                high = Fraction(0)
                continue
            low = max(low, Fraction(upper, motion))
            high = min(high, 1+Fraction(lower, motion))
            t = Fraction(3, 5)
            margins.extend([t*(lower+(1-t)*motion)/scale, (1-t)*(t*motion-upper)/scale])
        answer[era] = (dict(open_interval=[str(low), str(high)],
                            worst_at_three_fifths=float(min(margins))) if low < high else None)
    return answer


def radio(z):
    # Start from sealed forecasts and the common directional state. Do not refit Global.
    with nested(z, "data/joint/inputs.zip") as inputs:
        truth = rows(inputs, "daily.csv", primary="1")
    window = [r for r in truth if "2024-01-01" <= r["date"] <= "2026-09-30"]
    y = {r["date"]: 4*int(r["flux"]) for r in window}
    assert len(window) == len(y) == 1004
    choices = rows(z, "data/study/calibration/decisions.csv")
    answer = {}
    for h in ("21", "45", "69"):
        cases = [r for r in choices if r["lead"] == h]
        assert Counter(r["target"] for r in cases) == Counter(y.keys())
        gains = []
        for r in cases:
            assert r["release"] <= r["decision"] and r["C_at"] < r["decision"]
            x, f = int(r["x"]), int(r["f"])
            fixed4 = {"1": 4*f, "-1": 4*x, "0": 2*(x+f)}[r["state"]]
            truth4 = y[r["target"]]
            gains.append(abs(int(r["C_value4"])-truth4)-abs(fixed4-truth4))
        answer[h] = round(mean(gains)/4, 6)
    return answer


def read_book(path):
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != ARCHIVE or not __debug__:
        raise ValueError("Use the exact Six ZIP and enable Python checks")
    with (zipfile.ZipFile(io.BytesIO(raw)) as book,
          nested(book, "SpaceWx-Bench-Fractions.zip") as four,
          nested(book, "SpaceWx-Bench-Submission.zip") as prior,
          nested(prior, "SpaceWx-Bench-Article.zip") as article,
          nested(article, "SpaceWx-Bench-Evidence.zip") as evidence,
          nested(prior, "SpaceWx-Bench-Direction.zip") as rule):
        return {"D1_gain_nT2": wind(four), "D2_Dst_minus_wind_x1000": storms(evidence),
                "D3_gain_km2_per_s2": transfer(four), "D4_profile_vs_mean": geomagnetic(four),
                "D5_share_beating_both": flares(four), "D6_Global_minus_Fixed_MAE_sfu": radio(rule)}


if __name__ == "__main__":
    print(json.dumps(read_book(Path(sys.argv[1])), indent=2, sort_keys=True))
