"""Optional reconstruction of the October archive. No receipt times are inferred."""

import argparse
import sys
from concurrent.futures import ThreadPoolExecutor
from email.utils import parsedate_to_datetime
from pathlib import Path

from common import END, HERE, HOUR, ROOT, day, digest, dt, grid, load, need, save, sha, stamp, write

KP = ROOT / "experiments/kp"
sys.path.insert(0, str(KP))
from time import sleep
from urllib.error import HTTPError, URLError
from urllib.request import urlopen

from fetch import url

from build import bulletin, slot


def fetch(args):
    name, out, pin = args
    path, note = out / name, out / (name + ".json")
    if path.exists() and note.exists():
        r = load(note)
        need(r["url"] == url(name) and r["name"] == name, "cache")
        return r
    for retry in range(3):
        try:
            with urlopen(url(name), timeout=18) as f:
                mod = f.headers.get("Last-Modified")
                need(
                    f.status == 200 and mod and parsedate_to_datetime(mod) <= dt(END),
                    "archive time",
                )
                data = f.read(100001)
            need(
                0 < len(data) <= 100000 and (not pin or digest(data) == pin),
                "archive length or digest",
            )
            r = dict(
                name=name,
                url=url(name),
                status=200,
                modified=mod,
                bytes=len(data),
                sha256=digest(data),
            )
            path.write_bytes(data)
            save(note, r)
            return r
        except (URLError, TimeoutError) as exc:
            if isinstance(exc, HTTPError) and exc.code == 404 and not pin:
                return dict(name=name, url=url(name), status=404)
            if retry == 2:
                raise
            sleep(1 + retry)


LOCK = "4d771d058393b75289406b930b42c98f0c15151bf795aab75c0b205992f69f69"


def collect(cache, target, truth):
    cache.mkdir(exist_ok=True, parents=True)
    target.mkdir(exist_ok=True, parents=True)
    if truth:
        names = ["Kp_def2026.wdc"]
        pins = {names[0]: LOCK}
    else:
        names = [
            (day("2026-10-01") + (12 * j + 0.5) * HOUR).strftime("%Y%m%d%H%M")
            + "three_day_forecast.txt"
            for j in range(60)
        ]
        need({k[8:12] for k in names} == {"0030", "1230"} and len(set(names)) == 60, "schedule")
        p = HERE / "data/october.json"
        pins = {k: v.get("sha256") for k, v in load(p).items()} if p.is_file() else {}
    with ThreadPoolExecutor(3) as pool:
        records = list(pool.map(fetch, [(k, cache, pins.get(k)) for k in names]))
    items = {}
    for r in records:
        k = r["name"]
        if r["status"] == 404 and k not in pins:
            items[k] = r
            continue
        need(
            r["status"] == 200
            and r["modified"]
            and parsedate_to_datetime(r["modified"]) <= dt(END),
            str(r),
        )
        need(sha(cache / k) == r["sha256"] and (not pins or r["sha256"] == pins[k]), "version " + k)
        items[k] = r
    if truth:
        verify_dates((cache / names[0]).read_bytes(), target)
        return
    updates = []
    duplicates = []
    for name in names:
        r = items[name]
        if r["status"] != 200:
            continue
        raw = (cache / name).read_bytes()
        try:
            issued, vals = bulletin(name, raw)
            dest = updates
        except ValueError:
            # Strict parser requires one issue marker. Keep the doubled copy
            # outside the primary archive even when its two Kp tables agree.
            prefix = b"Product: 3-Day Forecast"
            need(
                name == "202610121230three_day_forecast.txt" and raw.count(prefix) == 1,
                "malformed file",
            )
            i = raw.index(prefix)
            part1, part2 = bulletin(name, raw[:i]), bulletin(name, raw[i:])
            need(part1 == part2, "conflicting Kp tables")
            issued, vals = part1
            dest = duplicates
            r["excluded"] = "Two issue markers, identical issue and Kp tables"
        s = stamp(slot(name))
        for d, cells in sorted(vals.items()):
            for i, v in enumerate(cells):
                t = stamp(day(d.isoformat()) + 3 * i * HOUR)
                if not "2026-10-03" <= t < "2026-11-01":
                    continue
                dest.append(
                    dict(
                        scheduled_utc=s,
                        issued_utc=stamp(issued),
                        modified_utc=stamp(parsedate_to_datetime(r["modified"])),
                        file=name,
                        target_utc=t,
                        kp_thirds=v,
                    )
                )
    need(updates, "No valid bulletins")
    write(target / "updates.csv", updates)
    write(target / "duplicate.csv", duplicates)
    save(target / "october.json", items)
    print(len(items), len(updates), sha(target / "updates.csv"))


def verify_dates(data, target):
    need(digest(data) == LOCK, "annual identity")
    codes = {round(i * 10 / 3): i for i in range(28)}
    ap = [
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
    days = [b for b in data.splitlines() if b and not b.startswith(b"#")]
    need(
        digest(b"\n".join(days[:273]) + b"\n")
        == "925dadbf54b6b8575ff9ebac3456b77570dbfcdfa734d9348f8accdb152cfdee",
        "prior panel",
    )
    rows = []
    for j, z in enumerate(days[273:]):
        d = day("2026-10-01") + 24 * j * HOUR
        need((int(z[:2]), int(z[2:4]), int(z[4:6])) == (26, d.month, d.day), "date")
        for i in range(8):
            v = codes[int(z[12 + 2 * i : 14 + 2 * i])]
            need(ap[v] == int(z[31 + 3 * i : 34 + 3 * i]), "Kp versus ap")
            if j >= 2:
                rows.append(dict(target_utc=stamp(d + 3 * i * HOUR), kp_thirds=v))
    need([r["target_utc"] for r in rows] == grid("oct"), "target grid")
    write(target / "labels.csv", rows)
    print(len(rows), sha(target / "labels.csv"))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("part", choices=["inputs", "verification"])
    p.add_argument("cache", type=Path)
    p.add_argument("out", type=Path)
    a = p.parse_args()
    collect(a.cache, a.out, a.part == "verification")
