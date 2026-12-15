"""Read the two archived inputs in place. No nested code or optimization is used."""
from datetime import datetime, timedelta
from decimal import Decimal
from fractions import Fraction
from hashlib import sha256
from io import BytesIO, StringIO
from itertools import product
from pathlib import Path
from zipfile import ZipFile
import csv
import json
import sys

HERE = Path(__file__).resolve().parent
SMALL = "SpaceWx-Bench-Audit.zip"
SIX = "SpaceWx-Bench-Six.zip"
SHA = "fe48359b13d89e877380c4015979d52176781596c5c037c59862a0ccce434970"


def need(condition, reason):
    if not condition:
        raise ValueError(reason)


def toy():
    """Keep both sets of loss differences identical. Change only their pairing."""
    choices = list(product((False, True), repeat=2))
    cases = {}
    for key, vectors in [("opposed", [(-3, 1), (1, -3)]), ("aligned", [(-3, -3), (1, 1)])]:
        trials = []
        for late in choices:
            totals = [sum(v[j] for i, v in enumerate(vectors) if not late[i]) for j in range(2)]
            trials.append({"late": list(late), "totals": totals, "both": min(totals) > 0})
        cheapest = min((sum(t["late"]) for t in trials if t["both"]), default=None)
        columns = [sorted(col) for col in zip(*vectors)]
        need(columns == [[-3, 1], [-3, 1]], "Different individual evidence")
        need(trials[0]["totals"] == [-2, -2] and trials[-1]["totals"] == [0, 0], key)
        cases[key] = dict(files=vectors, trials=trials, joint=cheapest)
    need(cases["opposed"]["joint"] is None and cases["aligned"]["joint"] == 1, "Joint outcome")
    return cases


def independently_read(archive):
    """Transpose released forecasts by decision. Work in exact ten-decimal units."""
    raw = archive.read_bytes()
    need(sha256(raw).hexdigest() == SHA, "Check the small ZIP against its published SHA-256")
    with ZipFile(BytesIO(raw)) as outer:
        table = outer.read("data/inputs.zip")
    with ZipFile(BytesIO(table)) as source:
        def read(name):
            payload = source.read(name + ".csv")
            return list(csv.DictReader(StringIO(payload.decode("utf8"))))
        daily, status, docs, main, more = map(read, ["daily", "report", "documents", "predictions", "translated"])
    D = 10**10
    y = {v["date"]: int(v["flux"]) * D for v in daily if v["primary"] == "1" and "2024-01-01" <= v["date"] <= "2026-09-30"}
    targets = sorted(y)
    need(len(y) == 1004 and targets[0] == "2024-01-01" and targets[-1] == "2026-09-30", "Verification grid")
    need(len(main) == len(more) == 3 * len(y), "Predictions")
    names = [m + h for m in "HPGQ" for h in (("21", "45", "69") if m in "HG" else ("21", "45"))]
    gaps = {c: {} for c in names}
    def key(r):
        return (r["target_utc"], r["lead"], r["decision_utc"])
    rows = {key(v): v for v in more}
    for v in main:
        target, lead, dt = key(v)
        need(datetime.fromisoformat(target) - datetime.fromisoformat(dt) == timedelta(hours=int(lead)), "Lead")
        need(dt[11:19] == "23:00:00" and target[11:19] == "20:00:00", "Time of day")
        v = v | rows.pop(key(v))
        def error(field):
            tick = Decimal(v[field]) * D
            need(tick == int(tick), "Precision")
            return abs(int(tick) - y[target[:10]])
        for model in "HPGQ":
            name = model + lead
            if name in gaps:
                need(dt[:10] not in gaps[name], "Duplicate")
                gaps[name][dt[:10]] = error(model + "_plus") - error(model)
    days = sorted(set().union(*gaps.values()))
    need(not rows and len(days) == 1006 and all(len(c) == len(y) for c in gaps.values()), "Coverage")
    ready = {r["doc"]: r["date"] for r in status if r["status"] == "ready"}
    def liable(cap):
        links = {}
        for v in docs:
            if v["kind"] != "RSGA" or v["status"] != "ready" or v["doc"] not in ready:
                continue
            release = datetime.fromisoformat(v["eligible_utc"])
            deadline = release.replace(hour=23, minute=0, second=0)
            day = deadline.date().isoformat()
            if day in days and timedelta(0) <= deadline - release < timedelta(seconds=cap):
                need(day == v["origin"] == ready[v["doc"]] and day not in links, "Multiple reports")
                links[day] = v["doc"]
        need(len(set(links.values())) == len(links), "Duplicate report")
        return links
    exposed = liable(3542)
    need(len(liable(3541)) == 9 and len(exposed) == 985, "Delivery boundary")
    need(all(all(not val for d, val in g.items() if d not in exposed) for g in gaps.values()), "Unchanged dates")
    gains = {c: -sum(col.values()) for c, col in gaps.items()}
    need(min(gains.values()) > 0, "Expected gains")
    maxima = {c: sum(q for q in col.values() if q > 0) for c, col in gaps.items()}
    weakest = min(Fraction(maxima[c], gains[c]) for c in names)
    h = [[gaps[c].get(d, 0) for c in ("H21", "H45", "H69")] for d in days]
    total = sum(-sum(row) for row in h)
    shared = sum(max(sum(row), 0) for row in h)
    separate = sum(sum(max(0, value) for value in row) for row in h)
    need(2 * shared < total and 2 * separate > total and weakest > Fraction(1, 2), "Half-size test")
    scale = D * len(y)
    return dict(decisions=len(days), files=len(exposed), targets_per_lead=len(y),
                H_opposite_contributions=sum(min(x) < 0 < max(x) for x in h),
                individual_minimum_ratio=str(weakest), individual_above_half=len(names),
                H_sum_abs_before_sfu=f"{total / scale:.7f}", H_required_half_sfu=f"{total / (2 * scale):.7f}",
                H_best_shared_sum_sfu=f"{shared / scale:.7f}", H_sum_separate_maxima_sfu=f"{separate / scale:.7f}",
                simple_upper_ratio=str(Fraction(shared, total)), joint_above_half=False)


def calculate(folder=HERE):
    if str(HERE) not in sys.path:
        sys.path.insert(0, str(HERE))
    import reader
    facts = reader.read_book(folder / SIX)
    return dict(synthetic=toy(), reader=facts, calendar=independently_read(folder / SMALL))


def explain(q):
    rec = q["calendar"]
    data = q["reader"]
    print("Two files, same scores at each lead. Can both rankings reverse?")
    for name, model in q["synthetic"].items():
        answer = "one late file" if model["joint"] else "impossible"
        print(f"  {name:8} {model['files']}    {answer}")
    print("\nReal reports, fixed regressions, 3,542 extra seconds allowed per file")
    print("  Each of ten gains can separately become a loss larger than half its size.")
    print(f"  Weakest separate maximum = {100*float(Fraction(rec['individual_minimum_ratio'])):.3f}%")
    print("  A single history must work even for the three history-only baselines.")
    print(f"  Required sum over those leads > {rec['H_required_half_sfu']} sfu")
    print(f"  Best sum with one history     = {rec['H_best_shared_sum_sfu']} sfu")
    print(f"  Sum of separate maxima        = {rec['H_sum_separate_maxima_sfu']} sfu")
    print("  No shared history suffices. The precise ten-way bound needs the full check.")
    print("  Historical sensitivity only. The calculation uses observed errors.\n")
    d1, d2, d3, d4, d5, d6 = [data[next(k for k in data if k.startswith("D"+str(j)+"_"))] for j in range(1, 7)]
    print("D1  First-coverage MSE gain under two backups (nT^2)", [q["first"] for q in d1.values()])
    print("D2  Pre-1997 share of net tree occupancy advantage (%)", d2["early_share_percent"])
    print("D3  Orbiter half-update minimum MSE gain under two ranges (km^2/s^2)",
          [d3["solo_"+v]["minimum_half"] for v in ("standard", "wide")])
    print("D4  Days detected / false alarms in 2023-25", d4["2023-25"]["day_hits_false_alarms"])
    print("D5  Shared open interval, 2023-25", d5["2023-25"]["open_interval"])
    print("D6  Global minus Fixed MAE at 45 h (sfu)", d6["45"])


if __name__ == "__main__":
    result = calculate()
    if sys.argv[1:] == ["--json"]:
        print(json.dumps(result, indent=2, sort_keys=True))
    else:
        explain(result)
