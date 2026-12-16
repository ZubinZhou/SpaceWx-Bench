"""Exercise a downstream interface without importing any scientific optimizer."""

import lossbook as api
from pathlib import Path
from records import (
    HERE,
    check,
    source_data,
    ISO,
    FIRST,
    parse,
    table,
    save,
    credit,
    stamp,
)
from issue import london_start


def hand():
    loc = HERE / "example"
    x = (loc / "calendar.csv").read_bytes()
    r = (loc / "releases.csv").read_bytes()
    y = (loc / "truth.csv").read_bytes()
    z = api.jsonbytes(api.seal(x, r))
    pin = api.digest(z)
    subset = api.assess(z, pin, y, ["A", "B"], 2)
    check(
        subset["gain"] == -2
        and subset["using_only_singles"] == [5, 2, 1]
        and subset["worst_gains"] == [5, 2, -2]
        and subset["witness"] == ["A", "B"],
        "hand exercise",
    )
    cover = api.seal(x, r.replace(b",9\n", b",88\n"))
    base = api.seal(x, r)
    check(
        base["scheduled"] == cover["scheduled"] and base["unreached_at_risk"] == 1,
        "late drop",
    )
    altered = x.replace(b"2020-01-04T12:00", b"2020-01-06T12:00", 1)
    q = api.jsonbytes(api.seal(altered, r))
    partial = api.assess(q, api.digest(q), y)
    check(
        partial["missing"] == 1
        and partial["scheduled"] == 2
        and partial["missing_radius"] == 1,
        "partial verification",
    )

    def repeated(data):
        return data + data.splitlines(keepends=True)[1]

    failures = {
        "key": lambda: api.seal(repeated(x), r),
        "calendar": lambda: api.seal(x.replace(b"q2,", b"q1,"), r),
        "duplicate_cutoff": lambda: api.seal(x.replace(b"02T12", b"01T12"), r),
        "late_reference": lambda: api.seal(
            x.replace(b"2019-12-31", b"2020-01-03", 1), r
        ),
        "late_reserve": lambda: api.seal(
            x.replace(b",4,2019-12-31", b",4,2020-01-05"), r
        ),
        "at_target": lambda: api.seal(x.replace(b"02T12", b"04T12"), r),
        "no_utc": lambda: api.seal(x.replace(b"Z,", b","), r),
        "issue": lambda: api.seal(x, repeated(r)),
        "clock": lambda: api.seal(x, r.replace(b"B,2020", b"A,2020")),
        "tied": lambda: api.seal(x, r.replace(b"02T09", b"01T09")),
        "status": lambda: api.seal(x, r.replace(b",1,example", b",?,example", 1)),
        "negative_lead": lambda: api.seal(x, r.replace(b"03T09", b"05T09")),
        "decimal": lambda: api.seal(x, r.replace(b"Z,1\n", b"Z,0.1\n")),
        "unknown": lambda: api.assess(z, pin, y, ["C"]),
        "mask": lambda: api.assess(z, pin, y, ["A", "A"]),
        "damaged": lambda: api.assess(z + b" ", pin, y),
        "budget": lambda: api.assess(z, pin, y, [], 3),
        "labels": lambda: api.assess(z, pin, repeated(y)),
        "feedback": lambda: api.assess(z, pin, y.replace(b"05T00", b"03T00")),
        "empty": lambda: api.assess(z, pin, y.splitlines()[0] + b"\n"),
    }
    for key, f in failures.items():
        try:
            f()
        except ValueError:
            continue
        raise ValueError("negative control " + key)
    return dict(
        fixture=pin,
        invalid_submissions=sorted(failures),
        observed=subset["worst_gains"],
        truncated=subset["using_only_singles"],
    )


def clock_day(d):
    return stamp(london_start(d))


def make_inputs(issued, dest):
    dest.mkdir(exist_ok=False, parents=True)
    credit(dest)
    example = source_data(["NDFD.csv"])["NDFD.csv"]
    release = []
    for row in parse(example):
        when = row["publishTime"]
        release.append(
            dict(
                release=when[:10],
                issued=when,
                at_risk=int(ISO(when[:10]) >= FIRST),
                task="peak",
                target=clock_day(ISO(row["forecastDate"])),
                forecast=row["demand"],
            )
        )
    sched = []
    for r in parse((issued / "candidates.csv").read_bytes()):
        if ISO(r["day"]) < FIRST:
            continue
        sched.append(
            dict(
                use=r["day"] + "-" + r["lead"],
                task="peak",
                cutoff=r["deadline"],
                target=clock_day(ISO(r["target"])),
                reference=r["lagged_mw"],
                reference_at=r["lagged"],
                reserve=r["fallback_mw"],
                reserve_at=r["fallback_ready"],
            )
        )
    cal, offer = table(sched), table(release)
    save(dest / "calendar.csv", cal)
    save(dest / "releases.csv", offer)
    buf = api.jsonbytes(api.seal(cal, offer))
    pin = save(dest / "ledger.json", buf)
    save(dest / "pin.txt", (pin + "\n").encode())
    return pin


def transfer(issued, first, dest):
    pin = make_inputs(issued, dest)
    y = table(
        dict(
            task="peak",
            target=clock_day(ISO(r["day"])),
            verified=r["ready"],
            actual=r["peak"],
        )
        for r in parse((first / "periods.csv").read_bytes())
        if r["peak"]
    )
    save(dest / "truth.csv", y)
    book = (dest / "ledger.json").read_bytes()
    sizes = [
        r
        for r in parse((first / "curves.csv").read_bytes())
        if r["panel"] == "GB12" and r["scope"] == "main" and r["contract"] == "P"
    ]
    result = api.assess(book, pin, y, [], len(sizes) - 1)
    save(dest / "result.json", api.jsonbytes(result))
    check(
        [2 * result["default_gain"] - int(v["damage2"]) for v in sizes]
        == [2 * v for v in result["worst_gains"]],
        "new user path",
    )
    check(
        result["verified"] == 17484
        and result["scheduled"] == 17532
        and result["first_nonpositive_within_budget"] == 17,
        "user denominator",
    )
    return dict(
        pin=pin,
        budgets=len(sizes),
        scheduled=result["scheduled"],
        verified=result["verified"],
    )


if __name__ == "__main__":
    import argparse

    p = argparse.ArgumentParser(description=__doc__)
    for k in ["issued", "first", "destination"]:
        p.add_argument(k, type=Path)
    a = p.parse_args()
    print(transfer(a.issued, a.first, a.destination))
