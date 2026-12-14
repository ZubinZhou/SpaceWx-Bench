"""Separate integer reader for the IEM texts, clocks, coverage and score tables."""

import argparse
from collections import Counter, defaultdict
import csv
from datetime import datetime, timedelta, timezone
from hashlib import sha256
import json
import math
from pathlib import Path
import re
from zipfile import ZipFile

import numpy as np

HERE = Path(__file__).resolve().parent
FIELDS = [f"day{d}_h{h:02d}" for d in [1, 2] for h in range(0, 24, 3)]
UTC = timezone.utc
MONTH = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()
MODES = ["ncei", "iem", "wmo", "wmo_5m", "wmo_1h", "restored"]


def need(ok, why):
    if not ok:
        raise ValueError(why)


def table(p):
    with p.open(encoding="utf8", newline="") as f:
        return list(csv.DictReader(f, strict=True))


def time(s):
    return datetime.fromisoformat(s.replace("Z", "+00:00"))


def raw_check(path, records):
    locked = {r["sha256"]: r for r in records}
    found = set()
    for z in sorted(path.glob("*.zip")):
        with ZipFile(z) as f:
            for info in f.infolist():
                b = f.read(info)
                d = sha256(b).hexdigest()
                need(d in locked and d not in found, "Duplicate or unrecognized source")
                found.add(d)
                r = locked[d]
                content = b.decode("ascii").replace("\r", "")
                txt = re.search(
                    r"FXXX10 KWNP (\d+)\s+DAYTDF\s+:Product: 3-Day Forecast\s+:Issued: (\d+) (\w+) (\d+) (\d+) UTC",
                    content,
                )
                dd, yr, mth, day, hh = txt.groups()
                head = datetime(
                    int(yr), MONTH.index(mth) + 1, int(day), int(hh[:2]), int(hh[2:]), tzinfo=UTC
                )
                wmo = time(r["wmo_utc"])
                need(
                    head == time(r["issued_utc"])
                    and dd == wmo.strftime("%d%H%M")
                    and "DAYTDF_" + wmo.strftime("%Y%m%d%H%M") + ".txt"
                    == info.filename
                    == r["member"],
                    "Independent times",
                )
                cells = re.search(
                    r"breakdown[^\n]+\n\s*(\w{3} \d\d)\s+(\w{3} \d\d)\s+(\w{3} \d\d)\s*\n", content
                )
                dates = [head + timedelta(days=j) for j in range(3)]
                valid = list(cells.groups()) == [f"{MONTH[d.month - 1]} {d.day:02d}" for d in dates]
                need(valid == (r["state"] != "matrix_date_conflict"), "Date matrix")
                if not r["scheduled_utc"]:
                    continue
                nums = re.findall(r"(?m)^(\d{2})-(\d{2})UT[ \t]+(.+)$", content)
                need(len(nums) == 8, "Hourly lines")
                for j, (start, end, line) in enumerate(nums):
                    values = re.findall(r"\b\d+\.\d+\b", line)
                    need(
                        len(values) == 3 and int(start) == 3 * j and int(end) == (3 * j + 3) % 24,
                        "Hours",
                    )
                    for delta, v in enumerate(values[1:], 1):
                        need(
                            round(float(v) * 3) == int(r[f"day{delta}_h{3 * j:02d}"]),
                            "Independent Kp",
                        )
    need(found == set(locked), "Source coverage")
    return len(found)


def read_wire(raw):
    records = table(HERE / "wire.csv")
    need(
        sha256((HERE / "wire.csv").read_bytes()).hexdigest()
        == "87c1fbff7821cdf4df550fe78c561e5d369e95f5decf138157abe359d8851c1c",
        "Wire hash",
    )
    nraw = raw_check(raw, records) if raw else 0
    candidates = defaultdict(list)
    for r in records:
        issue = time(r["issued_utc"])
        stamp = time(r["wmo_utc"])
        need(
            issue <= stamp < datetime(2026, 9, 30, tzinfo=UTC) and issue.date() == stamp.date(),
            "Wire date",
        )
        options = [issue.replace(hour=h, minute=30) for h in (0, 12)]
        ok = [x for x in options if abs(x - issue).total_seconds() < 21600]
        if not r["scheduled_utc"]:
            need(
                r["state"] == ("ambiguous_clock" if not ok else "matrix_date_conflict"), "Exclusion"
            )
            continue
        need(ok == [time(r["scheduled_utc"])], "Nearest cycle")
        candidates[ok[0]].append((stamp, issue, [int(r[k]) for k in FIELDS], r["state"]))
    first = {}
    for key, group in candidates.items():
        group.sort()
        need(
            group[0][3] == "chosen"
            and all(v[0] > group[0][0] and v[3] == "revision" for v in group[1:]),
            "Version order",
        )
        first[key] = group[0][:3]
    return first, dict(
        raw=nraw,
        counts=dict(Counter(x["state"] for x in records)),
        one_minute=sum(1 for a, b, _ in first.values() if a - b == timedelta(minutes=1)),
    )


def lookup(folder, first):
    archive = defaultdict(dict)
    for r in table(folder / "updates.csv"):
        key = time(r["target_utc"])
        j = int(r["cycle"])
        slot = time(r["scheduled_utc"])
        need(
            slot == key.replace(hour=0) - timedelta(minutes=2850 - 720 * j)
            and j not in archive[key],
            "UTC calendar",
        )
        t = time(r["issued_utc"]) if r["issued_utc"] else None
        x = int(r["kp_thirds"]) if t else None
        if slot in first:
            wmo, head, values = first[slot]
            n = (key.date() - slot.date()).days
            other = values[8 * (n - 1) + key.hour // 3]
        else:
            wmo, head, other = None, None, None
        archive[key][j] = (slot, t, x, wmo, head, other)
    keys = sorted(archive)
    need(
        all(
            len(archive[t]) == 4 and t == keys[0] + timedelta(hours=3 * i)
            for i, t in enumerate(keys)
        ),
        "Coverage",
    )
    # Replay chronological updates one target at a time, before accessing verification.
    pred = {}
    for mode in MODES:
        direct, service, picked = [], [], []
        minutes = {"wmo_5m": 5, "wmo_1h": 60}.get(mode, 0)
        for k in keys:
            queue = []
            for j in range(4):
                slot, posted, x, wmo, header, v = archive[k][j]
                at = slot + timedelta(minutes=minutes)
                if mode == "ncei" or (mode == "restored" and x is not None):
                    issue, value = posted, x
                else:
                    issue, value = (wmo if mode.startswith("wmo") else header), v
                if issue:
                    queue.append((j, issue, value))
                choices = [(-1, None, 6)] + [c for c in queue if c[1] <= at]
                lead, _, result = choices[-1]
                picked.append(lead)
                direct.append(result if lead == j else -1)
                service.append(result)
        pred[mode] = [np.array(a, dtype="int32").reshape(-1, 4) for a in (direct, service, picked)]
    truth = table(folder / "observations.csv")
    need([time(r["target_utc"]) for r in truth] == keys, "Verifying key")
    return np.array([int(r["kp_thirds"]) for r in truth]), pred


def check(datafile, phase):
    return [r for r in table(datafile) if r["phase"] == phase]


def run(a):
    first, info = read_wire(a.raw)
    total = 0
    for phase, folder in [("kp", a.data), ("kp-2026", a.later)]:
        y, pred = lookup(folder, first)
        for r in check(a.out / "coverage.csv", phase):
            j = int(r["cycle"])
            v, s, origin = pred[r["mode"]]
            q = origin[:, j]
            for field, x in [
                ("slots", len(y)),
                ("issued", (q == j).sum()),
                ("constant", (q < 0).sum()),
                ("from_older", ((q < j) & (q >= 0)).sum()),
            ]:
                need(int(r[field]) == x, "Coverage " + field)
            ok = v[:, j] >= 0
            if ok.any():
                need(
                    abs(np.abs(v[ok, j] - y[ok]).mean() / 3 - float(r["direct_mae"])) < 1e-10,
                    "Direct score",
                )
            need(
                abs(np.abs(s[:, j] - y).mean() / 3 - float(r["service_mae"])) < 1e-10,
                "Complete score",
            )
        counts = check(a.out / "thresholds.csv", phase)
        for r in check(a.out / "updates.csv", phase):
            j, i = int(r["new"]), int(r["old"])

            def joint(mode):
                return np.min(pred[mode][0][:, [i, j]], axis=1) >= 0

            v = pred[r["mode"]][int(r["cohort"] == "complete")]
            mask = (v[:, j] >= 0) & (v[:, i] >= 0)
            if r["cohort"] == "added":
                mask &= ~joint("ncei")
            if r["cohort"] == "previous":
                mask &= joint("ncei")
            if r["cohort"] == "shared":
                mask &= joint("ncei") & joint("iem")
            u, b, obs = v[mask, j], v[mask, i], y[mask]
            need(len(obs) == int(r["n"]), "Paired coverage")
            if len(obs):
                delta = np.abs(u - obs) - np.abs(b - obs)
                need(
                    int(r["changed"]) == (u != b).sum()
                    and int(r["improved"]) == (delta < 0).sum()
                    and int(r["worsened"]) == (delta > 0).sum()
                    and math.isclose(
                        float(r["delta"]), delta.sum() / (3 * len(obs)), abs_tol=1e-11
                    ),
                    "Integer MAE",
                )
            else:
                need(not r["delta"], "No score without observations")
            matches = [
                v for v in counts if all(v[k] == r[k] for k in ("new", "old", "mode", "cohort"))
            ]
            need(len(matches) == 2, "Threshold rows")
            for c in matches:
                high = int(c["thirds"])
                for col, v in [("a_", u), ("b_", b)]:
                    tp = ((obs >= high) & (v >= high)).sum()
                    need(
                        int(c[col + "hits"]) == tp
                        and int(c[col + "misses"]) + tp == (obs >= high).sum()
                        and int(c[col + "false_alarms"]) + tp == (v >= high).sum(),
                        "Alert counts",
                    )
            total += 1
    need(total == 128, "Coverage of contrasts")
    print(json.dumps(dict(status="passed", contrasts=total, **info), indent=2))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for k in ["data", "later", "out"]:
        p.add_argument(k, type=Path)
    p.add_argument("--raw", type=Path, help="Also parse and check every IEM ZipFile member")
    run(p.parse_args())
