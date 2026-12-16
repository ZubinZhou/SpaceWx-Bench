"""Second implementation of day boundaries, forecast eligibility and history."""

from collections import defaultdict, Counter
from datetime import datetime, date, timezone, timedelta
from pathlib import Path
import csv
import io
import json
from zipfile import ZipFile
from hashlib import sha256
import argparse

BASE = Path(__file__).resolve().parent
TRANSITIONS = {
    2021: (28, 31),
    2022: (27, 30),
    2023: (26, 29),
    2024: (31, 27),
    2025: (30, 26),
    2026: (29, 25),
}
ONE = timedelta(days=1)


def required(x, why):
    if not x:
        raise ValueError("input audit " + str(why))


def seconds(t):
    return int(datetime.fromisoformat(t).timestamp())


def z(n):
    return datetime.fromtimestamp(n, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def inputfiles(provider=None):
    with ZipFile(BASE / "inputs.zip") as file:
        for kind in ["INDO", "NDFD"]:
            raw = file.read(kind + ".csv")
            digest = json.loads((BASE / "inputs.json").read_bytes())[kind + ".csv"]
            required(sha256(raw).hexdigest() == digest, "input digest")
            rows = list(csv.DictReader(io.StringIO(raw.decode())))
            if provider:
                reference = set(tuple(row.values()) for row in rows)
                captured = set()
                keys = list(rows[0])
                for f in (provider / kind).glob("*.json"):
                    for r in json.loads(f.read_bytes())["data"]:
                        required(r["dataset"] == kind, "kind")
                        captured.add(tuple(str(r[k]) for k in keys))
                required(captured == reference and len(reference) == len(rows), kind)
            yield rows


def periods(tz=False):
    if tz:
        from zoneinfo import ZoneInfo

        london = ZoneInfo("Europe/London")
    times = {}
    for start in range(
        seconds("2021-02-28T00:00:00Z"), seconds("2026-01-17T00:00:00Z"), 1800
    ):
        if tz:
            d = datetime.fromtimestamp(start, london).date()
        else:
            year = int(z(start)[:4])
            s, e = TRANSITIONS[year]
            summer = f"{year}-03-{s}T01:00:00Z" <= z(start) < f"{year}-10-{e}T01:00:00Z"
            d = date.fromisoformat(z(start + 3600 * int(summer))[:10])
        times.setdefault(d, []).append(start)
    return times


def ledger(indo, tz=False):
    seen = {}
    for r in indo:
        s = seconds(r["startTime"])
        required(s not in seen, "duplicate period")
        seen[s] = r
    verified = {}
    full = {}
    for d, ts in periods(tz).items():
        obs = []
        missing = []
        for i, t in enumerate(ts, 1):
            if t not in seen:
                missing.append(str(i))
                continue
            r = seen.pop(t)
            required(
                r["settlementDate"] == str(d) and int(r["settlementPeriod"]) == i, d
            )
            obs.append((int(r["demand"]), seconds(r["publishTime"])))
        end = ts[-1] + 1800
        table = dict(
            day=str(d),
            periods=str(len(ts)),
            received=str(len(obs)),
            missing="/".join(missing),
            end=z(end),
            last=z(max(v[1] for v in obs)) if obs else "",
            ready="",
            peak="",
        )
        if not missing:
            y = max(obs)[0]
            ready = max(end, max(p for v, p in obs)) + 86400
            verified[d] = (ready, y)
            table.update(ready=z(ready), peak=str(y))
        full[str(d)] = table
    required(not seen, "extra periods")
    return verified, full


def carry(t, known, first=3):
    before = seconds(str(t) + "T00:00:00Z") - 14 * 86400
    for step in range(first, 6):
        d = t - step * 7 * ONE
        if d in known and known[d][0] <= before:
            return str(d), z(known[d][0]), str(known[d][1])
    return "constant", "", "35000"


def rows(p):
    with p.open(encoding="utf8", newline="") as fp:
        yield from csv.DictReader(fp)


def audit(folder, provider=None, tz=False, output=None):
    obs, runs = inputfiles(provider)
    labels, calendar = ledger(obs, tz)
    if output is not None:
        required(
            list(rows(output / "periods.csv")) == list(calendar.values()),
            "verification days",
        )
    arr = {}
    pubs = defaultdict(set)
    for r in runs:
        d = date.fromisoformat(r["publishTime"][:10])
        t = date.fromisoformat(r["forecastDate"])
        required((d, t) not in arr, "repeated batch")
        arr[d, t] = (r["publishTime"], str(r["demand"]))
        pubs[d].add(r["publishTime"])
    batches = list(rows(folder / "batches.csv"))
    required(len(batches) == len(pubs) and len(pubs) * 13 == len(arr), "issue ledger")
    for k, r in zip(sorted(pubs), batches, strict=True):
        required(
            r["day"] == str(k) and pubs[k] == {r["issued"]} and r["forecasts"] == "13",
            k,
        )
    uses = Counter()
    seen = set()
    for r in rows(folder / "candidates.csv"):
        d = date.fromisoformat(r["day"])
        t = date.fromisoformat(r["target"])
        h = (t - d).days
        cut = str(d) + "T18:00:00Z"
        required(
            cut == r["deadline"] and 2 <= h <= 13 and h == int(r["lead"]), "schedule"
        )
        required("2021-04-27" <= str(d) < "2026" and (d, t) not in seen, "repeated use")
        seen.add((d, t))
        active = arr.get((d, t), ("", ""))
        required(
            (active[0] if active[0] <= cut else "") == r["publication"],
            "release cutoff",
        )
        leadlist = [
            arr[t - i * ONE, t]
            for i in range(h, 15)
            if (t - i * ONE, t) in arr and arr[t - i * ONE, t][0] <= cut
        ]
        required(r["history"] == "|".join("=".join(a) for a in leadlist), "history")
        for prefix, test in [
            ("fallback", carry(t, labels)),
            ("alt", carry(t, labels, 4)),
            ("key", carry(d, labels)),
        ]:
            values = tuple(r[prefix + "_" + part] for part in ["day", "ready", "mw"])
            required(test == values and values[1] <= cut, "emergency")
        prior = next(
            (v for v in leadlist if v[0][:10] < str(d)), ("", r["fallback_mw"])
        )
        required(prior == (r["lagged"], r["lagged_mw"]), "lag contract")
        uses[d.year] += 1
    required(len(seen) == 12 * (date(2026, 1, 1) - date(2021, 4, 27)).days, "calendar")
    return dict(
        releases=len(batches),
        forecasts=len(runs),
        periods=len(obs),
        complete=len(labels),
        scheduled={str(k): v for k, v in uses.items()},
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("candidate_folder", type=Path)
    p.add_argument("--provider", type=Path)
    p.add_argument("--zoneinfo", action="store_true")
    a = p.parse_args()
    print(audit(a.candidate_folder, a.provider, a.zoneinfo))
