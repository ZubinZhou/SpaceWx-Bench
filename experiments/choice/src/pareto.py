"""Look for price-free dominance in counts. An operating point is still required."""

import argparse
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from common import HERE, PRIMARY, load, need, np, sha, write
from compile_scores import compiled
from controls import setup
from metrics import alert_fields, outcomes, panel, position, runs, scores
from scan import count_by_runs, execute, expand
from trade import MAIN, setting


def audit_dom(rows, d, q, extra):
    old = int(np.argmin(scores(d, [], extra.get("keep"))[0]))
    baseline = alert_fields(d, d.p[:, 0], q, **extra, index=position(d, [])).miss[:, old].sum()
    results = []
    for row in rows:
        j = int(row["model"])
        z = dict(
            previous=d.models[old],
            winner=d.models[j] if j >= 0 else "all" if j == -1 else "switched",
        )
        for col, item in row.items():
            if col == "model":
                continue
            z[col] = item
            if not item or col.endswith("_id") or col + "_id" not in row:
                continue
            mask = expand(row[col + "_id"])
            need(len(mask) <= d.cap and runs(d, set(mask)) <= 2, "mask")
            b, den, p = scores(d, mask, extra.get("keep"))
            f = alert_fields(d, p, q, **extra, index=position(d, mask))
            m = int(b.argmin())
            margin = sorted(b)[1] - b[m]
            need(margin > 0 and (j < 0 or m == j) and (j != -2 or m != old), "Brier first")
            val = int(item)
            a = np.stack([f.miss.sum(0), f.alarms.sum(0), f.hours.sum(0)], axis=1)
            if col == "old_miss_delta":
                need(int(a[old, 0] - baseline) == val, "fixed service harm")
            elif col.endswith("gap"):
                dom = (a <= a[m]).all(1) & (a < a[m]).any(1)
                need(margin == val and dom.any(), "count dominance")
                if col == "strict_gap":
                    need((a < a[m]).all(1).any(), "strict")
                if col == "old_gap":
                    need(dom[old], "previous method")
                z[col] = val / den
            else:
                s, l = col.split("_")
                delta = (a[m] - a[old])[["miss", "false", "h"].index(l)]
                need(val == (delta if s == "more" else -delta), "count witness")
        results.append(z)
    return results


def one(a, job):
    name, rule = job
    if rule in ("users", "seed17", "seed43", "seed101"):
        d, (q, extra, _, _) = setup(a, name, rule)
    else:
        d = outcomes(panel(a.bank, name))
        q, extra, _, _ = setting(d, a.frozen, rule)
    c = compiled(d, q, **extra)
    raw, t = execute(c, d, a.exe, a.out / "raw", name + "_" + rule)
    need(int(raw[0]["lists"]) == int(count_by_runs(d.n, d.cap, d.cuts).sum()), "mask count")
    out = [dict(panel=name, rule=rule, **r) for r in audit_dom(raw, d, q, extra)]
    print(name, rule, raw[0]["dominated"], raw[0]["lists"], round(t, 2), flush=True)
    return out


def main(a):
    a.out.mkdir(exist_ok=False, parents=True)
    a.frozen = load(a.seal)
    need(a.frozen["pins"] == sha(a.bank / "pins.json"), "seal")
    a.operating = load(a.controls)
    jobs0 = []
    for name in PRIMARY:
        for rule in ["primary", "combined", "users"]:
            jobs0.append((name, rule))
        if name in MAIN:
            for rule in [
                "far1",
                "far10",
                "cut05",
                "cut10",
                "cut20",
                "lead24",
                "merge6",
                "seed17",
                "seed43",
                "seed101",
            ]:
                jobs0.append((name, rule))
    with ThreadPoolExecutor(a.jobs) as pool:
        rows = sum(pool.map(lambda j: one(a, j), jobs0), [])
    write(a.out / "dominance.csv", rows)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("bank", type=Path)
    p.add_argument("exe", type=Path)
    p.add_argument("out", type=Path)
    p.add_argument("--seal", type=Path, default=HERE / "results/seal.json")
    p.add_argument("--controls", type=Path, default=HERE / "results/controls.json")
    p.add_argument("--jobs", type=int, default=1)
    main(p.parse_args())
