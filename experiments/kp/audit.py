"""Independent Kp check. Standard library only. No imports from the panel builder or scorer."""

import argparse
import csv
import json
import re
from collections import Counter
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from hashlib import sha256
from pathlib import Path

H = timedelta(hours=1)
START = datetime(2023, 1, 1, tzinfo=timezone.utc)


def need(test, reason):
    if not test:
        raise ValueError(reason)


def rows(file):
    with file.open(encoding="utf8", newline="") as f:
        return list(csv.DictReader(f))


def tick(s):
    return datetime.strptime(s, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)


def raw_data(raw, src):
    """Decode with independent text patterns. For GFZ invert ap instead of reading Kp."""
    obs = {}
    by_key = {}
    AP = [
        0,
        2,
        3,
        4,
        5,
        6,
        7,
        9,
        12,
        15,
        18,
        22,
        27,
        32,
        39,
        48,
        56,
        67,
        80,
        94,
        111,
        132,
        154,
        179,
        207,
        236,
        300,
        400,
    ]
    for name, h in src["files"].items():
        if not h:
            continue
        buf = (raw / name).read_bytes()
        need(sha256(buf).hexdigest() == h, "Raw identity: " + name)
        data = buf.decode("ascii")
        if name.endswith("wdc"):
            for s in data.splitlines():
                if not s or s[0] == "#":
                    continue
                t = datetime(2000 + int(s[0:2]), int(s[2:4]), int(s[4:6]), tzinfo=timezone.utc)
                for i in range(8):
                    obs[t + 3 * i * H] = AP.index(int(s[31 + 3 * i : 34 + 3 * i]))
        else:
            stamp = re.search(r"Issued:\s+(\d{4}) (\w{3}) (\d\d) (\d\d)(\d\d) UTC", data)
            need(stamp is not None, name)
            y, m, d, hr, minute = stamp.groups()
            months = "JanFebMarAprMayJunJulAugSepOctNovDec"
            post = datetime(
                int(y), months.index(m) // 3 + 1, int(d), int(hr), int(minute), tzinfo=timezone.utc
            )
            origin = datetime.strptime(name[:8], "%Y%m%d").replace(tzinfo=timezone.utc)
            matrix = re.findall(r"(?m)^(\d\d)-\d\dUT\s+([^\r\n]+)", data)
            need(len(matrix) == 8, "Eight rows")
            for hh, line in matrix:
                vals = re.findall(r"\b\d+\.\d+\b", line)
                need(len(vals) == 3, name + " numbers")
                for i in (1, 2):
                    z = origin + (i * 24 + int(hh)) * H
                    by_key[name, z] = (post, round(3 * float(vals[i])))
    return obs, by_key


def main(data, tables, raw=None, later=False):
    src = json.loads(Path(__file__).with_name("sources.json").read_bytes())
    start = START
    targets = 8768
    if later:
        start = datetime(2026, 1, 1, tzinfo=timezone.utc)
        targets = 2184
        src = json.loads((data / "updates.json").read_bytes())
        label = json.loads((data / "observations.json").read_bytes())
        src["files"][label["name"]] = label["original"]
    if raw:
        obs, actual = raw_data(raw, src)
    schedule = rows(data / "updates.csv")
    truth = rows(data / "observations.csv")
    need(len(schedule) == 4 * targets and len(truth) == targets, "Panel lengths")
    Counter()
    late = set()
    pairs = []
    copied = Counter()
    for i, r in enumerate(truth):
        time = start + i * 3 * H
        y = int(r["kp_thirds"])
        need(tick(r["target_utc"]) == time and (not raw or obs[time] == y), "Wrong GFZ reading")
        day = time.replace(hour=0)
        candidates = []
        for j, b in enumerate(schedule[4 * i : 4 * i + 4]):
            clock = day - (47.5 - 12 * j) * H
            name = clock.strftime("%Y%m%d%H%M") + "three_day_forecast.txt"
            name = name.replace("202301061230", "202301061203")
            need(
                tick(b["target_utc"]) == time
                and tick(b["scheduled_utc"]) == clock
                and b["file"] == name
                and int(b["cycle"]) == j,
                "Misaligned issue",
            )
            val = None
            if src["files"][name]:
                post = tick(b["issued_utc"])
                need(
                    tick(b["modified_utc"]) == parsedate_to_datetime(src["modified"][name]),
                    "Modified",
                )
                val = int(b["kp_thirds"])
                need(
                    0 <= val <= 27 and (not raw or actual[name, time] == (post, val)),
                    "Archive mismatch",
                )
                candidates.append((j, post, val))
                if post > clock:
                    late.add(name)
                    val = None
            else:
                need(
                    not any(b[k] for k in ("kp_thirds", "issued_utc", "modified_utc")),
                    "Spurious release",
                )
            eligible = [t for t in candidates if t[1] <= clock]
            source, _, p = eligible[-1] if eligible else (-1, None, 6)
            copied[j, "direct" if source == j else "initial" if source < 0 else "earlier"] += 1
            if j == 2:
                old, old_service = val, p
            if j == 3:
                pairs.append((y, val, old, p, old_service))
    if not later:
        need(len(late) == 33, "Unexpected number of delayed bulletins")
    checks = 0

    def check(x, y):
        nonlocal checks
        need(abs(float(x) - y) < 1.0e-9, "Metric mismatch " + str((x, y)))
        checks += 1

    for r in rows(tables / "coverage.csv"):
        if r["mode"] == "header":
            for col, key in [
                ("issued", "direct"),
                ("constant", "initial"),
                ("from_older", "earlier"),
            ]:
                check(r[col], copied[int(r["cycle"]), key])
    for kind in ("paired", "complete"):
        p = 1 if kind == "paired" else 3
        z = [(v[0], v[p], v[p + 1]) for v in pairs if v[p] is not None and v[p + 1] is not None]
        for unit in ("bin", "day"):
            if unit == "day":
                z = [tuple(map(max, zip(*z[i : i + 8]))) for i in range(0, len(z), 8)]
            new = sum(abs(v - y) for y, v, w in z)
            old = sum(abs(w - y) for y, v, w in z)
            (r,) = [
                r
                for r in rows(tables / "updates.csv")
                if (r["mode"], r["comparison"], r["new"], r["old"], r["unit"], r["subset"])
                == ("header", kind, "3", "2", unit, "all")
            ]
            check(r["n"], len(z))
            check(r["mae_a"], new / (3 * len(z)))
            check(r["mae_b"], old / (3 * len(z)))
            check(r["delta"], (new - old) / (3 * len(z)))
            check(r["changed"], sum(a != b for _, a, b in z))
            check(r["improved"], sum(abs(a - y) < abs(b - y) for y, a, b in z))
            check(r["worsened"], sum(abs(a - y) > abs(b - y) for y, a, b in z))
            for t in [14, 15]:
                (item,) = [
                    v
                    for v in rows(tables / "thresholds.csv")
                    if (v["comparison"], v["new"], v["old"], v["unit"], v["thirds"])
                    == (kind, "3", "2", unit, str(t))
                ]
                for i, name in [(1, "a"), (2, "b")]:
                    c = Counter((r[0] >= t, r[i] >= t) for r in z)
                    for code, metric in zip(
                        [(1, 1), (1, 0), (0, 1), (0, 0)],
                        ["hits", "misses", "false_alarms", "correct_negatives"],
                    ):
                        check(item[name + "_" + metric], c[code])
    return dict(
        status="passed",
        raw=bool(raw),
        target_bins=len(truth),
        schedule=len(schedule),
        delayed_bulletins=len(late),
        point_checks=checks,
        raw_sources=sum(bool(h) for h in src["files"].values()) if raw else 0,
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("data", type=Path)
    p.add_argument("tables", type=Path)
    p.add_argument("--raw", type=Path)
    p.add_argument("--later", action="store_true")
    args = p.parse_args()
    print(json.dumps(main(**vars(args)), indent=2))
