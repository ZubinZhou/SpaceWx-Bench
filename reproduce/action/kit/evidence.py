"""Audit the records behind the current paper without loading the numerical stack."""

from collections import Counter
from hashlib import sha256
from io import StringIO
from zipfile import ZipFile
import csv
import quick
import selection
from quick import need, PRIMARY, PAIRS, UNIT


def table(data, name):
    key = name if "/" in name else "results/" + name
    return list(csv.DictReader(StringIO(data[key + ".csv"].decode("utf8"))))


def one(rows, **selectors):
    hits = [r for r in rows if all(r[k] == str(v) for k, v in selectors.items())]
    need(len(hits) == 1, "Missing or repeated row " + str(selectors))
    return hits[0]


def near(x, y):
    need(abs(float(x) - float(y)) < 5.2e-10, (x, y))


def check_curves(data, scores):
    n = 0
    for name, full, fields in (
        ("month", False, ["linked", "anonymous", "per_lead"]),
        ("curves", True, ["file", "same_roster", "per_lead"]),
    ):
        original = {k: quick.curves(scores[k], full) for k in PAIRS}
        seen = set()
        for r in table(data, name):
            if r["clock"] != "recent" or (full and r["axis"] != "all"):
                continue
            ch, b = r["change"], int(r["k"])
            need((ch, b) not in seen and 0 <= b <= (985 if full else 981), "Budget key")
            seen.add((ch, b))
            for field, v in zip(fields, original[ch], strict=True):
                near(v[b] / ((3012 if full else 2943) * UNIT), r[field])
            n += 1
        need(len(seen) == len(PAIRS) * (986 if full else 982), "Completeness")

    issues = table(data, "daily")
    rows = [t for t in issues if t["clock"] == "recent" and t["paired"] == "1"]
    need(len(rows) == 985, "Exposure")
    for r in rows:
        record = scores[PRIMARY][r["decision"]]
        need(sum(record.values()) == quick.units(r["pooled_sum"]), "Stored sum")
        for h in quick.LEADS:
            entry = r[f"gain{h}"]
            need((quick.units(entry) if entry else None) == record.get(h), "Paired entry")
    return n


def check_time(data):
    folds = table(data, "forecasts/folds")
    need(len(folds) == 42, "Folds")
    for t in folds:
        cut = str(int(t["year"]) - 1) + "-12-05T00:00:00Z"
        need(t["last_label"] < t["cut"] == cut < t["first_decision"], "Leaked label")
        need(t["last_train"] < cut[:10], "Leaked training target")
    integrity = [t for t in folds if t["clock"] == "earlier" and t["lead"] == "21"][:3]
    need([v["n_train"] for v in integrity] == ["361"] * 3, "Historical feedback")
    candidates = table(data, "choices/d6")
    need(len(candidates) == 504, "Policy grid")
    options = ("x", "f", "half", "trend", "direction", "H", "H_plus", "G", "G_plus")
    for r in candidates:
        need(r["last"] < r["cut"] == str(int(r["year"]) - 1) + "-12-05T00:00:00Z", "Feedback")
        need(int(r["files"]) * int(r["pct"]) // 100 == int(r["k"]), "Rounding")
        if int(r["groups"]):
            need(
                r["last"] and float(r[r["selected"]]) == min(float(r[s]) for s in options),
                "Past-feedback minimum",
            )
        else:
            need(r["selected"] == "x" and not r["last"], "No feedback")
    policy = table(data, "d6-policies")
    need(len(policy) == 1800, "All decisions")
    future = [t for t in policy if t["period"] == "after_first" and t["feedback"] != "fixed"]
    recent = [t for t in future if t["clock"] == "recent"]
    need(
        len(recent) == 36 and {t["path"] for t in recent} == {"direction/direction"},
        "Later choices",
    )
    earlier = [t for t in future if t["clock"] == "earlier" and t["feedback"] == "RSGA"]

    def lookup(pct, name):
        return one(earlier, pct=pct, method=name)

    unequal = [
        v
        for v in (0, 1, 5, 10, 25, 100)
        if lookup(v, "file")["path"] != lookup(v, "per_lead")["path"]
    ]
    need(unequal == [10], "Divergence of earlier policies")
    annual = sorted(
        (
            r
            for r in table(data, "gains")
            if r["axis"] == "year" and r["clock"] != "printed" and r["change"] == PRIMARY
        ),
        key=lambda t: t["value"],
    )
    drops = table(data, "leave-block")
    need(len(annual) == 11 and len(drops) == 577, "Time panels")
    need(
        all(int(r["file_erase"]) > int(r["per_lead_erase"]) for r in annual + drops),
        "Strict difference on the archived panels",
    )
    earlier = [lookup(10, m) for m in ("ordinary", "file", "per_lead")]
    return dict(
        annual=[(r["value"], int(r["file_erase"]), int(r["files"])) for r in annual],
        deletions=len(drops),
        recent_mae=float(recent[0]["mae"]),
        earlier_mae=[float(t["mae"]) for t in earlier],
        earlier_regret=[float(t["file"]) for t in earlier],
    )


def check_bands(data):
    limits = {}
    for prefix in ("", "within-"):
        for w in ("28", "56"):
            cert = table(data, prefix + "certificate-" + w)
            gains = table(data, prefix + "gains-" + w)
            need(len(cert) == 105 and len(gains) == 42, "Family sizes")
            for panel in ("recent", "earlier"):
                for metric in ("gain", "gap"):
                    need(
                        float(one(gains, clock=panel, change=PRIMARY, measure=metric)["lower"]) > 0,
                        "Primary contrast",
                    )
                need(
                    float(one(gains, clock=panel, change="x-to-half", measure="gain")["lower"]) > 0,
                    "Midpoint control",
                )
                for pct in ("5", "10"):
                    group = [
                        float(t["lower"]) for t in cert if t["clock"] == panel and t["pct"] == pct
                    ]
                    req = pct == "5" or (panel == "recent" and prefix == "within-")
                    need(len(group) == 7 and (max(group) > 0) == req, "Budget sensitivity")
                    limits["/".join([prefix + w, panel, pct])] = max(group)
    for w in ("1", "2"):
        gate = table(data, "d2-gate" + w)
        keep = [t for t in gate if t["lower"]]
        need(
            len(keep) == 93
            and len(gate) == 96
            and all(float(t["lower"]) <= 0 <= float(t["upper"]) for t in keep),
            "Selection bands",
        )
    fixed = [table(data, "d2-fixed" + w) for w in ("1", "2")]

    def key(r):
        return tuple(r[k] for k in ("old", "new", "target", "right"))

    wins = [{key(t) for t in panel if float(t["upper"]) < 0} for panel in fixed]
    overlap = wins[0] & wins[1]
    need(len(overlap) == 31 and max(Counter(t[:3] for t in overlap).values()) < 6, "Fixed rules")
    all_ten = [
        t for t in table(data, "all-ten") if t["scale"] == "relative" and t["clock"] != "printed"
    ]
    need(
        len(all_ten) == 13
        and [
            (t["clock"], t["year"])
            for t in all_ten
            if float(t["separate"]) > 0.5 and float(t["ceiling"]) <= 0.5
        ]
        == [("recent", "all")],
        "Ten contrasts",
    )
    need(
        all(
            float(t["separate"]) <= 0.5 or float(t["attained"]) > 0.5 or float(t["ceiling"]) <= 0.5
            for t in all_ten
        ),
        "Half test unresolved",
    )
    return limits


def check_clocks(data):
    matches = table(data, "matched")
    need(len(matches) == 759 and sum(int(t["matches"]) for t in matches) == 230, "Index count")
    verified = [t for t in matches if t["matches"] == "1"]
    need(len({t["sha256"] for t in verified}) == 216, "Unique versions")
    need(sum(bool(t["replay"]) for t in matches) == 7, "Replay count")
    confirmation = {}
    for period in ("recent", "earlier"):
        summary = one(table(data, "confirmation"), clock=period, change=PRIMARY)
        on_time = {
            t["slot"][:10]: t["sha256"]
            for t in verified
            if t["group"] == period and t["stamp"] <= t["deadline"]
        }
        current = [t for t in table(data, "daily") if t["clock"] == period]
        known, missing = [], []
        for t in current:
            date = t["decision"]
            s = quick.units(t["pooled_sum"])
            if date in on_time:
                need(t["file"].endswith(on_time.pop(date)[:16]), "Capture identity")
                known.append(s)
            else:
                missing.append(s)
        need(not on_time and len(known) == int(summary["by_cut"]), "Independent on-time roster")
        worst = sum(known) + sum(t for t in missing if t < 0)
        den = sum(int(t["keys"]) for t in current) * UNIT
        near(worst / den, summary["lowest_assuming"])
        ordered = sorted((t for t in missing if t > 0), reverse=True)
        more, balance = 0, worst
        while balance <= 0:
            balance += ordered[more]
            more += 1
        need(more == int(summary["additional_needed"]), "Additional confirmations")
        confirmation[period] = dict(
            by_cut=len(known), minimum=round(worst / den, 9), additional=more
        )
    mirror = table(data, "third-matches")
    real = [t["original"] for t in mirror if t["original"]]
    need(len(mirror) == 738 and len(real) == 721 and len(set(real)) == 319, "Mirror population")
    need(all(t["verified"] == t["consistent_minute"] == "1" for t in mirror), "Directory clock")
    ledger = table(data, "third-ledger")
    for r in table(data, "third"):
        cases = [t for t in ledger if t["source"] == r["source"] and t["task"] == r["task"]]
        need(len(cases) == len(set(t["target"] for t in cases)) == 161, "Common dates")
        need(sum(t["include_slot"] == "0" for t in cases) == int(r["newest"]), "Last slot")
        den = 161 * (24 if r["task"] == "D4" else 10000)
        near(sum(int(t["withhold_loss"]) - int(t["include_loss"]) for t in cases) / den, r["gain"])
    changed = [
        t for t in table(data, "clock-impact") if t["method"] == "H_plus" and t["period"] == "all"
    ]
    need(
        len(changed) == 3
        and all(
            t["different_pair"] == "1"
            and t["same_vector"] == "624"
            and t["different_vector"] == "0"
            and float(t["mean_displacement"]) < 0.026
            for t in changed
        ),
        "Carryover",
    )
    return confirmation


def audit(data, archive):
    report, scores = quick.main(archive)
    demand = check_curves(data, scores)
    geomag = selection.audit(archive, lambda name: table(data, name))
    with ZipFile(archive) as dist:
        need(
            sha256(dist.read("action/expected.json")).hexdigest()
            == sha256(data["complete.json"]).hexdigest(),
            "Cross-study receipt",
        )
    return dict(
        recent=report,
        selection=geomag,
        time=check_time(data),
        bounds=check_bands(data),
        clocks=check_clocks(data),
        independent_curve_rows=demand,
    ), scores
