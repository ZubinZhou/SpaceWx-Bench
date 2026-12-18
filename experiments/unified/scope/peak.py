"""Read frozen NOAA three-day forecasts. Export only the observed-peak ordinal and digest."""

import sys, json, csv, hashlib, re, collections
from pathlib import Path

root, ex, out = map(Path, sys.argv[1:])
rows = {}
for f, s in [("kp_raw", "sources.json"), ("late_raw", "data-2026/updates.json")]:
    for k, h in json.loads((ex / "kp" / s).read_bytes())["files"].items():
        if not k.endswith("three_day_forecast.txt"):
            continue
        fn = root / f / k
        if not fn.exists():
            continue
        b = fn.read_bytes()
        assert hashlib.sha256(b).hexdigest() == h, k
        m = re.search(
            r"greatest\s+observed\s+3\s*hr\s+Kp\s+over\s+the\s+past\s+24\s+hours\s+was\s+([0-9.]+[+-]?)",
            b.decode("latin1"),
            re.I,
        )
        if not m:
            print(k, b[199:333])
            continue
        x = m[1]
        value = round(float(x.rstrip("+-")) * 3) + (
            1 if x.endswith("+") else -1 if x.endswith("-") else 0
        )
        assert 0 <= value <= 27
        rows[k, h] = value
print(len(rows), collections.Counter(rows.values()))
with out.open("x", newline="") as f:
    w = csv.writer(f)
    w.writerow(["file", "sha256", "past24_peak_thirds"])
    for (k, h), v in sorted(rows.items()):
        w.writerow([k, h, v])
