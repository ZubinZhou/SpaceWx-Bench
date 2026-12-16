"""Generate the offline explorer from the archived tables and original numerical rows."""

from pathlib import Path
import argparse
import json
import base64
import hashlib
from datetime import date, timedelta
from records import HERE, save, parse, check
from quick import contents, at_most_two
from check_data import inputfiles, ledger


def interaction():
    raw, new = inputfiles()
    peaks, _ = ledger(raw)
    values = {(r["publishTime"][:10], r["forecastDate"]): int(r["demand"]) for r in new}
    days = sorted({d for d, t in values if d >= "2022"})
    single = []
    extra = []
    n = g = 0
    for dd in days:
        d = date.fromisoformat(dd)
        v = w = 0
        for h in range(2, 13):
            t = d + timedelta(days=h)
            if t not in peaks:
                continue
            n += 1
            a, b, c = [
                abs(values[str(d - timedelta(days=i)), str(t)] - peaks[t][1])
                for i in range(3)
            ]
            g += b - a
            v += b - a
            w += c - a
        single.append(v)
        extra.append(w)

    def amounts(v):
        return [
            g - t
            for t in at_most_two(
                single, [a + b for a, b in zip([0] + single, v)], len(single)
            )
        ]

    t, p = amounts(single), amounts(extra)
    check(n == 16027 and t[146] * 2 == 391944 and p[146] * 2 == -158396, "cap graph")
    return dict(
        unit="MW",
        div=n,
        data=[t, p],
        ids=len(days),
        label="GB demand · +2 to +12 days",
        mode="bounded",
    )


def payload():
    files = contents()

    def lines(path):
        return list(parse(files[path + ".csv"]))

    cases = {"cap": interaction()}
    for panel, caption in [
        ("GB12", "GB demand · +2 to +13 days"),
        ("GB3", "GB demand · +2, +7, +13 days"),
    ]:
        meta = next(
            r
            for r in lines("primary/stress")
            if r["panel"] == panel and r["scope"] == "main"
        )
        curves = [
            r
            for r in lines("primary/curves")
            if r["panel"] == panel and r["scope"] == "main"
        ]
        data = [
            [
                int(meta["initial2"]) - int(r["damage2"])
                for r in curves
                if r["contract"] == flag
            ]
            for flag in ("T", "P", "shared")
        ]
        cases[panel] = dict(
            unit="MW",
            div=int(meta["scored"]) * 2,
            data=data,
            ids=int(meta["batches"]),
            label=caption,
            mode="power",
        )
    v = lines("primary/field_curves")
    w = lines("mechanisms/solar_curves")
    captions = {
        "N96": "US · 1996–2012",
        "B01": "Belgium · Jun 2001–2012",
        "B13": "Belgium · 2013–Sep 2026",
        "N15": "US · 2015–Dec 2022",
        "N24": "US · 2024–Sep 2026",
    }
    for p in ("N24", "N15", "B13", "B01", "N96"):
        rows = [r for r in w if r["panel"] == p and r["scope"] == "triples"]
        bins = [r for r in v if r["panel"] == p]
        n = len(bins) - 1
        check(
            len(rows) == len(bins)
            and all(r["T2"] == b["date"] for r, b in zip(rows, bins)),
            "viewer",
        )
        data = [
            [int(r[c]) for r in table]
            for table, c in [
                (rows, "T2"),
                (rows, "P2"),
                (bins, "month"),
                (rows, "singles2"),
            ]
        ]
        cases[p] = dict(
            unit="sfu",
            div=6 * n,
            data=data,
            ids=n,
            label="Solar · " + captions[p],
            mode="solar",
        )
    annual = lines("mechanisms/annual_choice")
    quarterly = lines("primary/selection")
    return dict(cases=cases, plans=[quarterly, annual])


def make():
    text = (HERE / "explore.html.in").read_text(encoding="utf8")
    data = json.dumps(payload(), separators=(",", ":"), ensure_ascii=False)
    check("<" not in data, "unsafe graph text")
    text = text.replace("@@VALUES@@", data)
    for tag in ["style", "script"]:
        part = text.partition("<" + tag + ">")[2].partition("</" + tag + ">")[0]
        encoded = base64.b64encode(hashlib.sha256(part.encode()).digest()).decode()
        text = text.replace("@@" + tag + "@@", "sha256-" + encoded)
    return text.encode()


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("output", type=Path)
    print(save(p.parse_args().output, make()))
