"""Reconstruct Kp labels and unambiguous forecast slots from a frozen source lock."""

import argparse
import calendar
import csv
from datetime import date, datetime, timezone, timedelta
from email.utils import parsedate_to_datetime
from hashlib import sha256
import json
from pathlib import Path
import re

from fetch import ALIAS, FIRST, END, STOP, schedule


def require(cond, why):
    if not cond:
        raise ValueError(why)


def digest(file):
    return sha256(file.read_bytes()).hexdigest()


def iso(dt):
    return dt.strftime("%Y-%m-%dT%H:%M:%SZ")


def slot(n):
    return datetime.strptime(n[:12], "%Y%m%d%H%M").replace(tzinfo=timezone.utc)


def wdc(year, content):
    """GFZ WDC columns 13-28. Cross-check against all corresponding ap codes."""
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
    codes = {round(i * 10 / 3): i for i in range(28)}
    values = {}
    for line in content.decode("ascii").splitlines():
        if not line or line.startswith("#"):
            continue
        day = date(year, int(line[2:4]), int(line[4:6]))
        require(year % 100 == int(line[:2]) and day not in values, "GFZ date")
        k = [codes[int(line[i : i + 2])] for i in range(12, 28, 2)]
        amplitudes = [int(line[i : i + 3]) for i in range(31, 55, 3)]
        require(
            [ap[v] for v in k] == amplitudes and abs(sum(amplitudes) / 8 - int(line[55:58])) <= 0.5,
            "Inconsistent ap on " + str(day),
        )
        values[day] = k
    require(len(values) == 365 + calendar.isleap(year), "Incomplete GFZ file")
    return values


MONTHS = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()


def day_label(d):
    return f"{MONTHS[d.month - 1]} {d.day:02d}"


def bulletin(n, content):
    """Never use the reported past-day maximum, the current day, or commentary."""
    t = slot(n)
    lines = [" ".join(s.split()) for s in content.decode("ascii").splitlines() if s.strip()]
    markers = [s for s in lines if s.startswith(("Issued:", ":Issued:"))]
    require(len(markers) == 1, n + " missing or duplicate issue")
    parts = markers[0].split()
    require(
        len(parts) == 6 and parts[-1] == "UTC" and re.fullmatch(r"\d{4}", parts[4]), n + " issue"
    )
    dt = datetime(
        int(parts[1]),
        MONTHS.index(parts[2]) + 1,
        int(parts[3]),
        int(parts[4][:2]),
        int(parts[4][2:]),
        tzinfo=timezone.utc,
    )
    require(t - timedelta(hours=1) <= dt < t + timedelta(hours=24), n + " unexpected cycle")
    days = [t.date() + timedelta(days=j) for j in range(3)]
    header = " ".join(day_label(x) for x in days)
    indices = [
        i
        for i, s in enumerate(lines)
        if s == header and lines[i - 1].startswith("NOAA Kp index breakdown")
    ]
    require(len(indices) == 1, n + " dates or layout")
    i = indices[0]
    require(lines[i - 1].endswith(str(days[-1].year)), n + " year")
    fields = []
    for j in range(8):
        text = re.sub(r"\s*\(G[1-5]\)", "", lines[i + j + 1])
        cells = text.split()
        require(
            len(cells) == 4 and cells[0] == f"{3 * j:02d}-{3 * (j + 1) % 24:02d}UT",
            n + " bin order",
        )
        k = [float(x) for x in cells[2:]]
        require(all(0 <= x <= 9 and abs(x - round(x * 3) / 3) <= 0.01 for x in k), n + " Kp domain")
        fields.append([round(x * 3) for x in k])
    return dt, dict(zip(days[1:], map(list, zip(*fields))))


def emit(folder, name, fields, rows):
    with (folder / name).open("x", newline="", encoding="utf8") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(fields)
        w.writerows(rows)


def build(folder, lock, out):
    ref = json.loads(lock.read_bytes())
    files = ref["files"]
    require(
        set(files)
        == set(
            [ALIAS.get(x, x) for x in schedule()] + [f"Kp_def{y}.wdc" for y in (2023, 2024, 2025)]
        ),
        "Off-schedule content",
    )
    for n, identity in files.items():
        if identity:
            require(
                digest(folder / n) == identity
                and parsedate_to_datetime(ref["modified"][n]) <= STOP,
                n,
            )
    years = range(2023, 2026)
    issued = []
    for n in schedule():
        key = ALIAS.get(n, n)
        if files[key]:
            dt, vals = bulletin(n, (folder / key).read_bytes())
            mt = parsedate_to_datetime(ref["modified"][key])
        for offset in (1, 2):
            t = slot(n)
            day = t.date() + timedelta(days=offset)
            if not FIRST <= day < END:
                continue
            cycle = (2 - offset) * 2 + (t.hour == 12)
            for j in range(8):
                start = datetime.combine(day, datetime.min.time(), tzinfo=timezone.utc) + timedelta(
                    hours=3 * j
                )
                require(
                    start > t and (start - t).total_seconds() / 3600 == 47.5 - 12 * cycle + j * 3,
                    "Lead",
                )
                data = [iso(dt), iso(mt), vals[day][j]] if files[key] else ["", "", ""]
                issued.append([iso(t), iso(start), cycle, key] + data)
    issued.sort(key=lambda r: (r[1], r[2]))
    require(
        len(set((x[0], x[1]) for x in issued)) == len(issued) == (END - FIRST).days * 32, "Calendar"
    )
    out.mkdir(parents=True, exist_ok=False)
    emit(
        out,
        "updates.csv",
        ["scheduled_utc", "target_utc", "cycle", "file", "issued_utc", "modified_utc", "kp_thirds"],
        issued,
    )
    # Only now read the verification archive.
    verified = []
    for y in years:
        obs = wdc(y, (folder / f"Kp_def{y}.wdc").read_bytes())
        for d, v in sorted(obs.items()):
            for j, k in enumerate(v):
                verified.append([d.isoformat() + f"T{3 * j:02d}:00:00Z", k])
    require([x[0] for x in verified] == [x[1] for x in issued[::4]], "Unmatched label")
    emit(out, "observations.csv", ["target_utc", "kp_thirds"], verified)
    print(len(verified), "targets,", len(issued), "update slots")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("directory", type=Path)
    p.add_argument("out", type=Path)
    p.add_argument("--lock", type=Path, default=Path(__file__).with_name("sources.json"))
    args = p.parse_args()
    build(args.directory, args.lock, args.out)
