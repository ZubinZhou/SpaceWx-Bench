"""Audits that do not accept saved aggregate results as a numerical oracle."""

from collections import Counter
import check_algorithm
import check_solar
import check_data
import check_explanation
import check_main
import check_choices
from adapter_check import hand, transfer
from independent import archive
from records import (
    FIRST,
    DAY,
    START,
    STOP,
    days,
    check,
    source_data,
    parse,
    table,
    ISO,
    credit,
    canonical,
    save,
    manifest,
)
from issue import forecast_events, build, stamp, midnight, HOUR
from ledger import evidence, outcomes, frame
from choose import periods


def asof(issued, rows, y):
    """Physically cut the inputs at each decision. No post-cutoff publications."""
    events = list(forecast_events(parse(source_data(["NDFD.csv"])["NDFD.csv"])))
    by_date = {}
    for event in events:
        by_date.setdefault(event.issue, []).append(event)
    observed = {r["day"]: r for r in y if r["ready"]}
    usable = masked = 0

    def restricted():
        nonlocal usable, masked
        for day in days(START, STOP):
            limit = midnight(day) + 18 * HOUR
            recent = [
                item
                for d in days(day - 12 * DAY, day + DAY)
                for item in by_date.get(d, [])
                if item.time <= limit
            ]
            known = [
                observed[d]
                for d in days(day - 35 * DAY, day)
                if d in observed and observed[d]["ready"] <= stamp(limit)
            ]
            released = list(build(recent, known, day, day + DAY))
            usable += len(released)
            if day in by_date:
                withheld = list(
                    build(
                        [ev for ev in recent if ev.issue < day], known, day, day + DAY
                    )
                )
                for a, b in zip(released, withheld, strict=True):
                    check(
                        a["history"].partition("|")[2] == b["history"]
                        and not b["publication"]
                        and b["lagged_mw"] == a["lagged_mw"],
                        "latest withheld",
                    )
                    masked += 1
            yield from released

    check(
        table(restricted()) == (issued / "candidates.csv").read_bytes(),
        "truncated candidate records",
    )
    windows = points = 0
    for _, begin, _end in periods():
        when = str(begin) + "T00:00:00Z"
        stop = begin - 20 * DAY
        authorized = [r for r in rows if FIRST <= ISO(r["day"]) < stop]
        facts = [r for r in y if r["ready"] and r["ready"] <= when]
        cut = frame(authorized, facts, FIRST, stop, asof=when)
        check(cut == frame(rows, y, FIRST, stop, asof=when), "quarter boundary")
        points += len(cut)
        windows += 1
    return dict(
        uses_reissued=usable,
        latest_withheld=masked,
        quarter_cutoffs=windows,
        overlapping_validation_uses=points,
    )


def verify(issued, choice, main, extra, time, out, tz=False):
    out.mkdir(exist_ok=False, parents=True)
    credit(out)
    tags = {}
    tags["historical"] = check_data.audit(issued, tz=tz, output=main)
    forecast = evidence(issued)
    labels = outcomes()
    tags["asof"] = asof(issued, forecast, labels)
    tags["synthetic"] = dict(
        **check_algorithm.examples(), quadratic_subsets=check_solar.short()
    )
    tags["example"] = hand()
    tags["external_schema"] = transfer(issued, main, out / "adapter")
    ref = archive()
    counts = Counter()
    counts.update(check_main.recover(main, ref))
    counts.update(check_solar.solar_check(main, extra))
    counts.update(check_choices.choices(ref, choice, main, extra))
    counts.update(check_explanation.time_review(forecast, labels, time, out))
    counts["recovery_paths"] = check_explanation.paths(forecast, labels, main, extra)
    tags["independent"] = dict(counts)
    save(out / "audit.json", canonical(tags))
    return manifest(out)
