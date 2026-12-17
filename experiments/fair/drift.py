"""Freeze Linear thresholds by validation lead and bulletin availability."""

import argparse
from pathlib import Path
from comparison import BANK, Study, fit, need, np, panel, outcomes, save, write


def prepare(d, q):
    thresholds = []
    for i, h in enumerate([24, 48]):
        negative = (d.y == 0) & (d.lead == h)
        for available in (False, True):
            mask = negative & ((d.length > 0) == available)
            p = d.p[mask, 0, 0]
            level = float(np.sort(p)[-1 - len(p) // 20] if len(p) else q[i, 0])
            thresholds.append(
                dict(lead=h, available=available, n=len(p), level=level, pooled=float(q[i, 0]))
            )
    return thresholds


def run(dest):
    results = []
    for split, panels in [
        ("fixed-valid24", ["fixed-year25", "fixed-year26", "fixed-later"]),
        ("rolling-year25", ["rolling-later"]),
    ]:
        v = outcomes(panel(BANK, split))
        q = fit(v, 5, False)
        frozen = prepare(v, q)
        save(dest / (split + ".json"), frozen)
        for test in [split] + panels:
            d = outcomes(panel(BANK, test))
            flag = d.p > np.repeat(q, d.t, axis=0)[:, None, :]
            for mode in ["pooled", "by_availability"]:
                for item in frozen:
                    mask = (d.lead == item["lead"])[:, None] & (
                        (np.arange(5) < d.length[:, None]) == item["available"]
                    )
                    level = item["level" if mode == "by_availability" else "pooled"]
                    flag[:, :, 0][mask] = d.p[:, :, 0][mask] > level
                d.flags = flag.copy()
                st = Study(d, q)
                row = st.summaries()[0]
                if test == split:
                    need(max(row["fp24"], row["fp48"]) * 20 <= row["negative"], "budget")
                results.append(
                    dict(mode=mode, **{k: v for k, v in row.items() if k not in ["q24", "q48"]})
                )
    write(dest / "availability.csv", results)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=False)
    run(args.out)
