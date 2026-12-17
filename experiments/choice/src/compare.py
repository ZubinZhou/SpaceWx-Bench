"""Trace decisions of the validation choice versus a threshold on Kp in the bulletin.

Both use the same terminal action. Archive views do not give actual warnings.
"""

import argparse
from pathlib import Path

from budgets import indices
from common import HERE, load, need, read, save, sha, write
from metrics import position, runs
from operating import decision, flagged, services, summary


def compare(a):
    res = HERE / "results"
    plan = load(res / "operating.json")
    bank = HERE / "bank"
    need(
        sha(bank / "pins.json") == plan["bank"] and sha(HERE / "OPERATING.md") == plan["plan"],
        "reference policy",
    )
    entry = plan["families"][a.panel.split("-")[0]]
    rule = entry["rules"][a.terminal]
    name = rule["chosen"]
    d = flagged(services(bank, a.panel), entry["q"], rule["terminal"])
    mask = []
    if a.lost is not None:
        mask = sorted(a.lost)
    elif a.case:
        if a.case == "third-run":
            need(
                a.panel == "rolling-later" and a.terminal == "base",
                "Use rolling-later with the base terminal",
            )
            r = next(
                r
                for r in read(res / "runs.csv")
                if r["clock"] == "header" and r["metric"] == "hour_diff" and r["runs"] == "3"
            )
            code = r["extra_ids"]
        else:
            r = next(
                r
                for r in read(res / "operating.csv")
                if r["panel"] == d.name and r["terminal"] == a.terminal and r["model"] == name
            )
            code = r[
                {
                    "fewest": "min_hit_diff_ids",
                    "hours": "max_hour_diff_ids",
                    "starts": "max_start_diff_ids",
                    "lost": "max_bulletin_only_ids",
                }[a.case]
            ]
        mask = list(map(int, code.split()))
    pos = position(d, mask)
    z = decision(d, mask)
    rows = summary(d, z)
    k = runs(d, set(mask))
    inside = len(mask) <= d.cap and k <= 2
    print(
        d.name,
        "| terminal",
        a.terminal,
        "| chosen",
        name,
        "| files lost",
        len(mask),
        "| runs",
        k,
        "| inside main family",
        inside,
    )
    print("service    timely      false starts     false hours")
    for r in rows:
        print(f"{r['model']:10} {r['timely']:2}/{r['events']:<3} {r['starts']:12} {r['hours']:15}")
    j = d.models.index(name)
    events = []
    for i, g in enumerate(z.events):

        def advance(m):
            t = int(z.first[0, i, m])
            return "" if t == -10000 else t

        events.append(
            dict(
                start=d.target[g[0]],
                last_bin=d.target[g[-1]],
                peak_thirds=int(d.kp[g].max()),
                chosen=name,
                chosen_h=advance(j),
                direct_h=advance(5),
                timely=int(z.hit[0, i, j]),
                direct_timely=int(z.hit[0, i, 5]),
            )
        )
    print(
        "Only the selected service:",
        sum(r["timely"] > r["direct_timely"] for r in events),
        "| Only the numerical threshold:",
        sum(r["timely"] < r["direct_timely"] for r in events),
    )
    if a.out:
        a.out.mkdir(parents=True)
        write(a.out / "services.csv", rows)
        write(a.out / "events.csv", events)

        def decisions():
            for i, item in enumerate(pos):
                file = int(d.ids[i, item]) if item < 4 else -1
                yield dict(
                    issue=d.issue[i],
                    target=d.target[i],
                    lead=int(d.lead[i]),
                    kp_thirds=int(d.kp[i]),
                    selected=d.files[file] if file >= 0 else "fallback",
                    index=file if file >= 0 else "",
                    chosen=name,
                    chosen_alert=int(d.flags[i, item, j]),
                    direct_alert=int(d.flags[i, item, 5]),
                )

        write(a.out / "alerts.csv", decisions())
        save(
            a.out / "run.json",
            dict(
                panel=d.name,
                rule=rule,
                mode=a.terminal,
                index=indices(mask),
                runs=k,
                inside=inside,
                policy=sha(res / "operating.json"),
            ),
        )
    return rows, events


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument(
        "--panel",
        default="rolling-later",
        choices=[
            "fixed-valid24",
            "rolling-year25",
            "fixed-year25",
            "fixed-year26",
            "fixed-year25-wmo",
            "fixed-year26-wmo",
            "fixed-later",
            "rolling-later",
        ],
    )
    p.add_argument("--terminal", default="base", choices=["base", "silent"])
    g = p.add_mutually_exclusive_group()
    g.add_argument("--lost", type=int, nargs="*")
    g.add_argument("--case", choices=["fewest", "hours", "starts", "lost", "third-run"])
    p.add_argument("--out", type=Path)
    try:
        compare(p.parse_args())
    except (ValueError, OSError) as e:
        p.error(str(e))
