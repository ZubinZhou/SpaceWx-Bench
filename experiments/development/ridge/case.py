"""Replay a custom missing list on any published roster. No fit, network or compiler."""

import argparse
import gzip
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace

import verify as entry
from common import need, sha, save, write
from metrics import runs, scores, alert_fields
from order import tasks, PANELS
from replay import table


def inspect(a):
    with TemporaryDirectory() as tmp:
        root = Path(tmp)
        for k, pin in entry.PINS.items():
            f = root / (k + ".csv")
            f.write_bytes(
                gzip.decompress((entry.ROOT / "inputs" / (k + ".csv.gz")).read_bytes())
            )
            need(sha(f) == pin, "prediction identity")
        tag, d, q = next(
            t
            for t in tasks(SimpleNamespace(out=root))
            if t[0] == a.roster and t[1].name == a.panel
        )
    mask = sorted(a.lost)
    need(len(set(mask)) == len(mask) and all(0 <= x < d.n for x in mask), "file keys")
    periods = runs(d, set(mask))
    info = dict(
        roster=tag,
        panel=a.panel,
        lost=mask,
        files=d.files[mask].tolist(),
        runs=periods,
        inside=bool(periods <= 2 and len(mask) <= d.cap),
        cap=d.cap,
    )
    print(info)
    rows = []
    ev = []
    for state, ids in [("before", []), ("after", mask)]:
        t, _ = table(d, q, ids)
        b, _, v = scores(d, ids)
        f = alert_fields(d, v, q, combined=True)
        for i, group in enumerate(f.events):
            for j, m in enumerate(d.models):
                h = int(f.first[0, i, j])
                ev.append(
                    dict(
                        state=state,
                        onset=d.target[group[0]],
                        service=m,
                        advance_h=h if h != -10000 else "",
                        timely=int(h >= 12),
                    )
                )
        for j in b.argsort():
            x = t[j]
            rows.append(dict(state=state, **x))
            print(
                state,
                x["model"],
                round(x["brier_x1000"], 5),
                x["either"],
                x["merged_false_runs"],
                x["merged_false_h"],
            )
    if a.out:
        a.out.mkdir(exist_ok=False, parents=True)
        save(a.out / "run.json", info)
        write(a.out / "services.csv", rows)
        write(a.out / "events.csv", ev)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument(
        "--roster",
        choices=("six", "frequency", "ridge", "logit", "both"),
        default="both",
    )
    p.add_argument("--panel", choices=PANELS[1:], default="fixed-year25")
    p.add_argument("--lost", nargs="*", type=int, default=[175, 535])
    p.add_argument("--out", type=Path)
    inspect(p.parse_args())
