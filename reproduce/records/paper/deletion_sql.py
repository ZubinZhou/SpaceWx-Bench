"""Independent grouped deletion check on the exported calendar. See BASELINE.md."""

import csv
from hashlib import sha256
import io
import json
from pathlib import Path
import sqlite3


def verify(ok, reason):
    if not ok:
        raise ValueError("grouped deletion SQL: " + reason)


def run(out, results):
    pins = json.loads(Path(__file__).with_name("expected.json").read_bytes())

    def rows(task, file):
        raw = (out / task / file).read_bytes()
        verify(sha256(raw).hexdigest() == pins[task][file], file)
        yield from csv.DictReader(io.StringIO(raw.decode()))

    db = sqlite3.connect(":memory:")
    db.executescript("""
    create table calendar(id text primary key, issue text not null,
      target text not null, old integer, day text, lead integer);
    create table offers(day text not null, issued text not null, target text not null,
      v integer not null, primary key(target,issued));
    create table labels(target text primary key, y integer);
    """)
    db.executemany(
        "insert into calendar values(?,?,?,?,?,?)",
        (
            (
                r["use"],
                r["cutoff"],
                r["target"],
                int(r["reference"]),
                r["cutoff"][:10],
                int(r["use"][11:]),
            )
            for r in rows("checks", "adapter/calendar.csv")
        ),
    )
    db.executemany(
        "insert into offers values(?,?,?,?)",
        (
            (r["release"], r["issued"], r["target"], int(r["forecast"]))
            for r in rows("checks", "adapter/releases.csv")
        ),
    )
    db.executemany(
        "insert into labels values(?,?)",
        ((r["target"], int(r["actual"])) for r in rows("checks", "adapter/truth.csv")),
    )
    db.executescript("""
       create temp table joined as
       select c.id,c.day,c.lead,c.old,y,
              (select o.v from offers o where o.target=c.target and o.issued<=c.issue
                       order by o.issued desc limit 1) as proposed,
              (select o.day from offers o where o.target=c.target and o.issued<=c.issue
                       order by o.issued desc limit 1) as source_day,
              (select o.v from offers o where o.target=c.target and o.issued<=c.issue
                      and o.day!=c.day order by o.issued desc limit 1) as fallback
       from calendar c left join labels using(target);
    """)
    verify(db.execute("select count(*) from joined").fetchone()[0] == 17532, "calendar")
    verify(
        db.execute(
            "select count(*) from joined where proposed is null or day is not source_day or fallback is not old"
        ).fetchone()[0]
        == 0,
        "same earlier forecast",
    )
    coeff = {
        (r["panel"], r["scope"], r["end"]): int(r["r1"])
        for r in rows("primary", "coefficients.csv")
        if r["contract"] == "P"
    }
    seen = set()
    count = 0
    for trial in results["records"]:
        p, s = trial["panel"], trial["scope"]
        verify((p, s) not in seen, "repeat split")
        seen.add((p, s))
        daily = db.execute(
            """
        with groups_by_date as (
          select day, sum(abs(old-y)-abs(proposed-y)) as g, count(y) as m
          from joined where
           (:panel='GB12' or lead in (2,7,13))
           and (:scope='main' or substr(day,1,4)=:scope or
                (substr(:scope,1,4)='omit' and substr(day,1,4)!=substr(:scope,5,4)))
          group by day
        )
        select day,g,m,
          sum(g) over(order by g desc, day asc rows between 1 following and unbounded following),
          sum(m) over(order by g desc, day asc rows between 1 following and unbounded following)
        from groups_by_date order by g desc, day asc
        """,
            dict(panel=p, scope=s),
        ).fetchall()
        verify(
            len(daily) == trial["releases"]
            and sum(m for _, _, m, _, _ in daily) == trial["scored"],
            "split",
        )
        verify(
            all(2 * g == coeff[p, s, d] and m > 0 for d, g, m, _, _ in daily),
            "complete daily numerators",
        )
        verify(
            sum(g for _, g, _, _, _ in daily) > 0,
            "positive start for archived schedules",
        )
        k = next(k for k, (_, _, _, g, m) in enumerate(daily, 1) if m and g <= 0)
        verify(
            k == trial["grouped_deletion"] == trial["temporary"]
            and daily[k - 1][3:]
            == (trial["remaining_sum"], trial["scores_left_at_crossing"]),
            "grouped threshold",
        )
        count += len(daily)
    db.close()
    verify(len(seen) == 18 and count == 14610, "totals")
    return dict(schedules=len(seen), singletons=count, earlier_predictions=17532)
