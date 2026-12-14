"""Recompute key D2 and D6 point estimates without running any code in the ZIP.

CPython 3.11. Use a published Evidence ZIP. This is an independent arithmetic
check on rounded yearly cells, stored coefficients and dated archive fields.
It cannot recover raw observations, train models or give new confidence bands.
"""
from collections import Counter, defaultdict
import csv
from datetime import date, timedelta
from hashlib import sha256
import io
import json
from math import fsum
from pathlib import Path
import sys
from zipfile import ZipFile

SHA = "18b3c7515f4e5cbcb42d3d60c0be7ca1effa12babcf5873765e763588afb6bc1"
DAY = timedelta(days=1)
FIRST = date(2023, 1, 1)
LAST = date(2026, 9, 30)
ARMS = ("H", "P", "G", "Q")
RADIO = "experiments/radio/data/"
FIT = "experiments/increment/data/radio/"


def check(ok, detail):
    if not ok:
        raise ValueError(detail)


def csv_rows(archive, path):
    return csv.DictReader(io.StringIO(archive.read(path).decode("utf8"), newline=""))


def unique(rows, key):
    result = {}
    for row in rows:
        k = key(row)
        check(k not in result, ("duplicate", k))
        result[k] = row
    return result


def storm(archive):
    # Ignore all precomputed pools. Average the four disjoint states within
    # each year by target count. Zero-count cells have no reported Brier score.
    cells = unique((r for r in csv_rows(archive, "strata.csv")
                    if (r["old"], r["new"], r["learner"]) == ("48", "24", "tree")
                    and r["metric"] == "Brier" and r["sample"].startswith("old")
                    and len(r["period"]) == 4 and 1975 <= int(r["period"]) <= 2025),
                   lambda r: (r["task"], int(r["period"]), r["sample"]))
    expected = {(e, y, f"old{a}_new{b}") for e in ("entry", "occupancy")
                for y in range(1975, 2026) for a in (0, 1) for b in (0, 1)}
    check(cells.keys() == expected, "yearly cells")
    out = {}
    for event in ("entry", "occupancy"):
        parts = {}
        for group in ("all", "complete", "gap", "early", "later"):
            rows = []
            for (task, year, state), row in cells.items():
                include = {"all": True, "complete": state == "old1_new1",
                           "gap": state != "old1_new1", "early": year <= 1996,
                           "later": year >= 1997}
                if task == event and include[group] and int(row["n"]):
                    rows.append(row)
            n = sum(int(r["n"]) for r in rows)
            score = {k: 1000 * fsum(int(r["n"]) * float(r[k]) for r in rows) / n
                     for k in ("D", "W", "B")}
            parts[group] = dict(n=n, D=score["D"], W=score["W"], both=score["B"],
                                difference=score["D"] - score["W"],
                                D_given_W=score["B"] - score["W"],
                                W_given_D=score["B"] - score["D"])
        total = parts["all"]
        check((total["n"], parts["complete"]["n"], parts["gap"]["n"]) ==
              (147800, 85905, 61895), event)
        for pair in (("complete", "gap"), ("early", "later")):
            weighted = fsum(parts[k]["n"] * parts[k]["difference"] for k in pair)
            check(abs(weighted / total["n"] - total["difference"]) < 1e-10, pair)
        out[event] = parts
    shares = out["occupancy"]
    out["early_signed_percent"] = (100 * shares["early"]["n"] * shares["early"]["difference"]
                                   / (shares["all"]["n"] * shares["all"]["difference"]))
    return out


def sources(archive):
    docs = [r for r in csv_rows(archive, RADIO + "documents.csv") if r["kind"] == "RSGA"]
    reports = unique(csv_rows(archive, RADIO + "report.csv"), lambda r: r["doc"])
    rows = unique(docs, lambda r: date.fromisoformat(r["origin"]))
    forecasts = unique((r for r in csv_rows(archive, RADIO + "values.csv") if r["doc"] in reports),
                       lambda r: (r["doc"], r["date"]))
    found = {}
    for origin, doc in rows.items():
        name = doc["doc"]
        obs = reports[name]
        if doc["status"] != "ready" or obs["status"] != "ready":
            continue
        printed = doc["issued_utc"][:17] + "59Z"
        stored = doc["archive_utc"]
        when = max(printed, stored)
        check(when == doc["eligible_utc"] == obs["release"], ("copy clock", name))
        check(obs["date"] == str(origin) and min(printed, stored) >= str(origin) + "T20:00:00Z", name)
        reading = int(obs["flux"])
        check(reading > 0, name)
        predictions = {}
        for pos in range(1, 4):
            target = origin + pos * DAY
            item = forecasts.get((name, str(target)))
            if item and int(item["position"]) == pos and int(item["flux"] or 0) > 0:
                predictions[target] = int(item["flux"])
        found[origin] = (when, reading, predictions)
    return found


def features(reports, target, lead):
    origin = target - ((lead + 3) // 24) * DAY
    clock = str(origin) + "T23:00:00Z"

    def at(day):
        if day in reports and reports[day][0] <= clock:
            return reports[day][1:]
        return None, {}

    x, current = at(origin)
    f = current.get(target)
    history = [at(origin - k * DAY)[0] for k in range(1, 8)]
    older = [at(origin - k * DAY)[1].get(target) for k in (1, 2)]
    prior = older[0] or older[1]
    if not x or not f:
        fallback = next((v for v in history if v), 100)
        return clock, None, fallback, fallback, prior
    fields = {"x": x, "step": f - x}
    lags = {"lag" + str(i): v for i, v in enumerate(history, 1)}
    lags.update({"rot" + str(k): at(target - k * DAY)[0] for k in (27, 54)})
    lags.update(old1=older[0], old2=older[1])
    for name, val in lags.items():
        fields[name] = val - x if val else 0
        fields[name + "_absent"] = int(val is None)
    return clock, fields, x, f, prior


def predict(row, params):
    terms = zip(*(params[k] for k in ("names", "coef", "mean", "scale")), strict=True)
    return row["x"] + params["intercept"] + fsum(
        weight * (row[field] - center) / scale for field, weight, center, scale in terms)


def equations(fit, training, model, lead):
    """Check stationarity on eligible rows. Never solve or update a coefficient."""
    field = ["lag" + str(k) for k in range(1, 8)] + ["rot27", "rot54"]
    if model[0] in ("P", "Q"):
        field.extend(["old1", "old2"][:{21: 2, 45: 1, 69: 0}[lead]])
    names = [col for k in field for col in (k, k + "_absent")]
    if model[0] in ("H", "P"):
        names.append("x")
    if model.endswith("_plus"):
        names.append("step")
    cols = {k: [row[k] for row, _ in training] for k in names}
    varying = {k for k, v in cols.items() if min(v) < max(v)}
    check(set(fit["names"]) == varying and len(fit["names"]) == len(varying), (lead, model))
    residuals = [truth - predict(row, fit) for row, truth in training]
    errors = [abs(fsum(residuals))]
    differences = []
    for j, k in enumerate(fit["names"]):
        values = cols[k]
        mean = fsum(values) / len(values)
        sd = (fsum((v - mean) ** 2 for v in values) / len(values)) ** 0.5
        differences.extend((abs(mean - fit["mean"][j]), abs(sd - fit["scale"][j])))
        # With residual y - prediction, Z' residual = 10 beta. The intercept is free.
        inner = fsum((v - mean) * r / sd for v, r in zip(values, residuals, strict=True))
        errors.append(abs(inner - 10 * fit["coef"][j]))
    check(max(differences) < 1e-9, ("scaling", lead, model, max(differences)))
    check(max(errors) < 1e-6, ("equations", lead, model, max(errors)))
    return len(errors), max(differences), max(errors)


def radio(archive):
    reports = sources(archive)

    def load(file):
        return json.loads(archive.read(FIT + file + ".json"))

    params = load("estimates"), load("offsets")
    issued = {}
    design = {}
    histories = {}
    for i in range((LAST - FIRST).days + 1):
        day = FIRST + i * DAY
        for lead in (21, 45, 69):
            key = (day, lead)
            clock, inputs, x, f, prior = features(reports, day, lead)
            design[key] = (clock, inputs is not None, prior)
            if inputs is not None:
                histories[key] = inputs
            check(lead != 69 or not prior, key)
            if day.year < 2024:
                continue
            values = {"x": x, "f": f, "half": (x + f) / 2}
            for arm in ARMS:
                fold = params[int(arm in ("G", "Q"))][f"{day.year}-{lead}"]
                for model in (arm, arm + "_plus"):
                    values[model] = x if inputs is None else predict(inputs, fold[model])
                if arm in ("P", "Q") and lead != 69:
                    # Vary the current field only. The first issue has no numerical change.
                    item = values[arm + "_plus"]
                    if prior and inputs is not None:
                        item = predict(dict(inputs, step=prior - x), fold[arm + "_plus"])
                    values[arm + "_earlier"] = item
            issued[key] = values
    check(len(issued) == 3012 and len(design) == 4107, "calendar")
    # The independent predictions above use neither supplied predictions nor DSD labels.
    count = 0
    largest = 0.0
    for filename, arms in (("predictions", ("H", "P")), ("translated", ("G", "Q"))):
        ref = unique(csv_rows(archive, FIT + filename + ".csv"),
                     lambda r: (date.fromisoformat(r["target_utc"][:10]), int(r["lead"])))
        check(ref.keys() == issued.keys(), filename)
        for k, vals in issued.items():
            check(ref[k]["decision_utc"] == design[k][0] and
                  ref[k]["target_utc"] == str(k[0]) + "T20:00:00Z", k)
            if "f" in ref[k]:
                check(all(vals[c] == float(ref[k][c]) for c in ("x", "f", "half")), k)
            for arm in arms:
                for field in (arm, arm + "_plus"):
                    error = abs(vals[field] - float(ref[k][field]))
                    check(error < 1e-8, (k, field, error))
                    count += 1
                    largest = max(largest, error)
    truth = unique((r for r in csv_rows(archive, RADIO + "daily.csv") if r["primary"] == "1"
                    and str(FIRST) <= r["date"] <= str(LAST)), lambda r: date.fromisoformat(r["date"]))
    check(len(truth) == 1369 and count == 24096, "support")
    for row in truth.values():
        release = max(row["issue_upper_utc"], row["modified_utc"])
        check(release == row["eligible_utc"] and release > row["date"] + "T20:00:00Z",
              ("label clock", row["date"]))
    results = {}
    checks = []
    for lead in (21, 45, 69):
        eligible = []
        for year in (2024, 2025, 2026):
            cutoff = f"{year - 1}-12-05T00:00:00Z"
            used = [d for (d, h), (clock, pair, _) in design.items() if h == lead and pair
                    and max(clock, str(d) + "T20:00:00Z", truth[d]["eligible_utc"]) < cutoff]
            eligible.append(len(used))
            training = [(histories[d, lead], int(truth[d]["flux"])) for d in used]
            for arm in ARMS:
                fold = params[int(arm in ("G", "Q"))][f"{year}-{lead}"]
                for model in (arm, arm + "_plus"):
                    checks.append(equations(fold[model], training, model, lead))
        check(eligible == [273, 634, 995], ("training support", lead, eligible))
        errors = defaultdict(list)
        counts = Counter()
        for key, values in issued.items():
            if key[1] != lead:
                continue
            _, pair, prior = design[key]
            counts["days"] += 1
            counts["pair"] += int(pair)
            counts["common"] += int(pair and bool(prior))
            counts["changed"] += int(pair and bool(prior) and prior != values["f"])
            for field, forecast in values.items():
                errors[field].append(abs(forecast - float(truth[key[0]]["flux"])))
        check(counts["days"] == 1004 and counts["pair"] == 983, lead)
        mae = {k: fsum(v) / 1004 for k, v in errors.items()}
        arms = ARMS if lead != 69 else ("H", "G")
        delta = {k: mae[k + "_plus"] - mae[k] for k in arms}
        changed = {k: mae[k + "_plus"] - mae[k + "_earlier"] for k in ("P", "Q") if lead != 69}
        reverse = {} if lead == 69 else {k: mae[k + "_plus"] - mae[b + "_plus"]
                                         for k, b in (("P", "H"), ("Q", "G"))}
        results[str(lead)] = dict(counts=counts, train=eligible, mae=mae, delta=delta,
                                  fixed=changed, earlier_given_current=reverse)
    return dict(results=results, predictions=count, max_difference=largest,
                coefficient_sets=len(checks), conditions=sum(x[0] for x in checks),
                max_scaling_difference=max(x[1] for x in checks),
                max_equation_residual=max(x[2] for x in checks))


def audit(path):
    data = path.read_bytes()
    check(sha256(data).hexdigest() == SHA, "Expected Evidence ZIP with SHA-256 " + SHA)
    for name in ("companions/increment/revisions/SpaceWx-Bench-Review.zip",
                 "SpaceWx-Bench-Paired.zip", "SpaceWx-Bench-Conditional.zip",
                 "SpaceWx-Bench-Increments.zip"):
        with ZipFile(io.BytesIO(data)) as z:
            if name == "SpaceWx-Bench-Conditional.zip":
                d2 = storm(z)
            data = z.read(name)
    with ZipFile(io.BytesIO(data)) as z:
        return dict(sha256=SHA, d2=d2, d6=radio(z))


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("python -IBS read_scores.py SpaceWx-Bench-Evidence.zip")
    print(json.dumps(audit(Path(sys.argv[1])), allow_nan=False, sort_keys=True, indent=2))
