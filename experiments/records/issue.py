"""Rebuild the candidate ledgers. No forecast errors or test membership here."""

from collections import defaultdict
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from calendar import monthrange
from pathlib import Path
import argparse
from records import (
    HERE,
    DAY,
    START,
    STOP,
    FULL,
    ISO,
    check,
    credit,
    load,
    save,
    write,
    source_data,
    stamp,
    clock,
    manifest,
    days,
    parse,
    canonical,
)

HALF = timedelta(minutes=30)
HOUR = 2 * HALF


def midnight(d):
    return datetime(d.year, d.month, d.day)


def london_start(d):
    """UTC start of settlement day under post-1996 GB summer-time rules."""

    def last_sunday(month):
        end = date(d.year, month, monthrange(d.year, month)[1])
        return end - (end.weekday() + 1) % 7 * DAY

    check(2021 <= d.year <= 2026, "local time calendar")
    return midnight(d) - int(last_sunday(3) < d <= last_sunday(10)) * HOUR


def daily(items):
    day = defaultdict(dict)
    for row in items:
        d = ISO(row["settlementDate"])
        i = int(row["settlementPeriod"])
        v = int(row["demand"])
        start = clock(row["startTime"])
        pub = clock(row["publishTime"])
        check(
            0 < v < 1_000_000 and start == london_start(d) + (i - 1) * HALF,
            "period or MW",
        )
        check(
            start + HALF <= pub and i not in day[d], "period publication or collision"
        )
        day[d][i] = (v, pub)
    for d in days(min(day), max(day) + DAY):
        length = (london_start(d + DAY) - london_start(d)) // HALF
        valid = set(range(1, length + 1))
        check(length in (46, 48, 50) and set(day[d]) <= valid, "settlement day")
        missing = sorted(valid - set(day[d]))
        finish = london_start(d + DAY)
        released = max((pub for _, pub in day[d].values()), default=finish)
        guard = max(finish, released) + DAY
        yield dict(
            day=d,
            periods=length,
            received=len(day[d]),
            missing="/".join(map(str, missing)),
            end=stamp(finish),
            last=stamp(released) if day[d] else "",
            ready=stamp(guard) if not missing else "",
            peak=max(v for v, _ in day[d].values()) if not missing else "",
        )


@dataclass(frozen=True)
class Vintage:
    time: datetime
    target: date
    mw: int

    @property
    def issue(self):
        return self.time.date()


def forecast_events(rows):
    seen = set()
    previous = None
    for row in rows:
        r = Vintage(
            clock(row["publishTime"]), ISO(row["forecastDate"]), int(row["demand"])
        )
        check(previous is None or r.time >= previous, "publication order")
        check(
            2 <= (r.target - r.issue).days <= 14 and 0 < r.mw < 1_000_000, "lead or MW"
        )
        check((r.issue, r.target) not in seen, "unsupported multiple same-day editions")
        seen.add((r.issue, r.target))
        previous = r.time
        yield r


def published(history, limit):
    return sorted(
        (r for r in history if r.time <= limit), key=lambda r: r.time, reverse=True
    )


def guarded_peak(past, t, first=21):
    """Earliest possible target vintage, even when used by a later decision."""
    gate = midnight(t - 14 * DAY)
    for n in range(first, 36, 7):
        u = t - DAY * n
        if u in past and past[u][0] <= gate:
            return str(u), stamp(past[u][0]), past[u][1]
    return "constant", "", 35000


def build(events, peaks, start=START, stop=STOP):
    releases = iter(events)
    done = iter(
        sorted((clock(r["ready"]), r["day"], r["peak"]) for r in peaks if r["ready"])
    )
    by_target = defaultdict(list)
    past = {}
    f = next(releases, None)
    y = next(done, None)
    for d in days(start, stop):
        gate = midnight(d) + 18 * HOUR
        while f is not None and f.time <= gate:
            by_target[f.target].append(f)
            f = next(releases, None)
        while y is not None and y[0] <= gate:
            past[y[1]] = (y[0], y[2])
            y = next(done, None)
        issued = guarded_peak(past, d)
        for h in FULL:
            t = d + h * DAY
            avail = published(by_target.get(t, ()), gate)
            old = next((r for r in avail if r.issue < d), None)
            em = guarded_peak(past, t)
            alt = guarded_peak(past, t, 28)
            yield dict(
                day=d,
                deadline=stamp(gate),
                target=t,
                lead=h,
                publication=stamp(avail[0].time)
                if avail and avail[0].issue == d
                else "",
                lagged=stamp(old.time) if old else "",
                lagged_mw=old.mw if old else em[2],
                fallback_day=em[0],
                fallback_ready=em[1],
                fallback_mw=em[2],
                alt_day=alt[0],
                alt_ready=alt[1],
                alt_mw=alt[2],
                key_day=issued[0],
                key_ready=issued[1],
                key_mw=issued[2],
                history="|".join(stamp(r.time) + "=" + str(r.mw) for r in avail),
            )


def registry(root):
    root.mkdir(parents=True, exist_ok=False)
    credit(root)
    data = source_data(["NDFD.csv", "INDO.csv"])
    peaks = list(daily(parse(data["INDO.csv"])))
    events = list(forecast_events(parse(data["NDFD.csv"])))
    groups = defaultdict(set)
    for r in events:
        groups[r.time].add((r.target - r.issue).days)
    check(
        len(groups) == len(set(t.date() for t in groups))
        and all(v == set(range(2, 15)) for v in groups.values()),
        "publication unit",
    )
    check(
        min(t.date() for t in groups) == START
        and max(t.date() for t in groups) == STOP - DAY,
        "study bounds",
    )
    check(all(t.hour < 18 for t in groups), "archive cutoff")
    write(root / "candidates.csv", build(events, peaks))
    write(
        root / "batches.csv",
        (
            dict(issued=stamp(t), day=t.date(), forecasts=len(v))
            for t, v in sorted(groups.items())
        ),
    )
    return manifest(root)


def issue(root):
    tag = registry(root)
    pin = load(HERE / "seal.json")
    check(tag == pin["candidates"], "changed issued ledger")
    save(root / "issued.json", canonical(tag))
    return tag


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("folder", type=Path)
    print(issue(p.parse_args().folder))
