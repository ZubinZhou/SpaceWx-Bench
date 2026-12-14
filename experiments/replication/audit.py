"""Rebuild all forecast choices and probability comparisons without the fitting/scoring code."""

from argparse import ArgumentParser
from collections import Counter, defaultdict
import csv
from datetime import datetime, timedelta
from functools import lru_cache
import gzip
from hashlib import sha256
from io import StringIO
import json
import math
from pathlib import Path

import numpy as np
from threadpoolctl import threadpool_limits

HERE = Path(__file__).resolve().parent
KP = HERE.parent / "kp"
VALUES = (
    "native",
    "inclusive",
    "linear",
    "climate",
    "zero",
    "cal_native",
    "cal_mean",
    "matched",
    "bulletin_only",
    "joint",
    "binary",
)
PAIRS = (
    ("joint", "matched"),
    ("joint", "bulletin_only"),
    ("joint", "cal_native"),
    ("bulletin_only", "matched"),
    ("joint", "climate"),
    ("cal_native", "native"),
    ("native", "climate"),
    ("native", "linear"),
    ("inclusive", "native"),
    ("cal_mean", "cal_native"),
    ("binary", "bulletin_only"),
)
SPLITS = (0.0, 0.01, 0.025, 0.05, 0.1, 0.2, 0.4, 0.6, 0.8, 1.0)
TIME = "%Y-%m-%dT%H:%M:%SZ"
STATS = Counter()


def need(v, why):
    if not v:
        raise ValueError(str(why))


def load(p):
    return json.loads(p.read_bytes())


def digest(p):
    return sha256(p.read_bytes()).hexdigest()


def same(v, w):
    return math.isclose(float(v), float(w), abs_tol=3e-12, rel_tol=7e-12)


def check(row, **kw):
    for k, v in kw.items():
        if v is None:
            ok = row[k] == ""
        elif isinstance(v, str):
            ok = row[k] == v
        elif isinstance(v, (int, np.integer)):
            ok = v == float(row[k])
        else:
            ok = same(v, row[k])
        need(ok, (k, v, row[k]))
        STATS["fields"] += 1


def raw(p):
    b = gzip.decompress(p.read_bytes()) if p.name.endswith(".gz") else p.read_bytes()
    return csv.DictReader(StringIO(b.decode("utf8")), strict=True)


def index(rows, cols):
    d = {}
    for x in rows:
        key = tuple(x[c] for c in cols)
        need(key not in d, ("duplicate", key))
        d[key] = x
    return d


def seal(p, name):
    v = load(p / (name + ".json"))
    data = gzip.decompress((p / (name + ".csv.gz")).read_bytes())
    need(
        v["uncompressed"] == sha256(data).hexdigest()
        and v["protocol"] == digest(HERE / "protocol.md"),
        name,
    )
    return v


def forecast_archive():
    ncei = index(raw(KP / "data-2026/updates.csv"), ["scheduled_utc", "target_utc"])
    iem = index((r for r in raw(KP / "wire.csv") if r["state"] == "chosen"), ["scheduled_utc"])
    need(len(ncei) == 4 * 2184 and len(iem) == 2043, "Wrong bulletin coverage")
    return ncei, iem


def select(which, t, origin, ncei, iem):
    slots = []
    for days in (1, 2):
        for h in (12, 0):
            m = (t - timedelta(days=days)).replace(hour=h, minute=30).strftime(TIME)
            if m > origin:
                continue
            slots.append(m)
            if which == "wmo":
                r = iem.get((m,))
                if not r:
                    continue
                arrival = r["wmo_utc"]
                val = r[f"day{days}_h{t.hour:02d}"]
            else:
                r = ncei[m, t.strftime(TIME)]
                arrival = r["modified_utc"] if which == "modified" else ""
                val = r["kp_thirds"]
            printed = r["issued_utc"]
            if not val or not printed or printed > origin:
                continue
            if which != "header" and (not arrival or arrival > origin):
                continue
            return m, printed, arrival, val, 0
    return "", "", "", "", int(not slots)


def recon(b, msg, parameters):
    res = {m: float(b[m]) for m in VALUES[:4]}
    res["zero"] = 0.0
    p = max(1e-6, min(1 - 1e-6, res["native"]))
    x = {"logit": math.log(p) - math.log1p(-p), "mean_forecast": float(b["mean_forecast"])}
    if msg:
        x["bulletin"] = int(msg) / 3
    for m in VALUES[5:-1]:
        if not msg and m in ("matched", "joint", "bulletin_only"):
            res[m] = res["cal_native"]
        else:
            model = parameters[m]
            v = math.fsum(
                [model["intercept"]]
                + [x[c] * b for c, b in zip(model["inputs"], model["coef"], strict=True)]
            )
            res[m] = 1 / (1 + math.exp(-v))
    res["binary"] = float(int(msg) >= 15) if msg else res["cal_native"]
    return res


def panels(root, base, forecasts):
    old = root / "forecasts/exceedance/seal.json"
    need(
        digest(old) == "a045b08744dac3ba794ebbfbbcda86638abd83b06599b09c4699484b8602d2aa",
        "Calibration",
    )
    info = seal(base, "base")
    seal2 = seal(forecasts, "forecast")
    need(
        info["calibration"] == seal2["calibration"] == digest(old)
        and seal2["base"] == info["uncompressed"],
        "Provenance",
    )
    ncei, iem = forecast_archive()
    truth = index(raw(KP / "data-2026/observations.csv"), ["target_utc"])
    original = index(raw(base / "base.csv.gz"), ["fit_year", "lead", "issue_utc"])
    combined = index(raw(forecasts / "forecast.csv.gz"), ["fit_year", "lead", "clock", "issue_utc"])
    annual = {
        int(d["lead"]): d
        for d in load(root / "forecasts/continuity/extension.json")["folds"]
        if d["task"] == "Kp"
    }
    older = {int(d["lead"]): d for d in load(old)["annual"] if d["year"] == 2025}
    for v in info["evidence"]:
        k = v["lead"]
        year = v["fit_year"]
        want = annual[k] if year == 2026 else older[k]
        need(v["test_inputs"] == annual[k]["z"] and v["test"] == 2184 - k // 3, "Inputs")
        need(
            v["cutoff"] == f"{year - 1}-12-05T00:00:00Z"
            and v["last_available"] < v["cutoff"]
            and v["x"] == want["x"],
            "Training",
        )
        if year == 2025:
            need(v["binary"] == want["y"] and v["prior_checked"] == want["test"], "Held fit")
        else:
            need(year == 2026 and v["prior_checked"] == 0 and v["y"] == want["y"], "Updated fit")
    need(
        len(info["evidence"]) == len({(d["lead"], d["fit_year"]) for d in info["evidence"]}) == 6,
        "Training receipts",
    )
    for rec in load(old)["parameters"]:
        k, clock = rec["lead"], rec["clock"]
        events = []
        preds = []
        status = []
        block = []
        first = datetime(2026, 1, 1)
        for step in range(2184 - k // 3):
            t = first + timedelta(hours=3 * step)
            moment = t.strftime(TIME)
            target = t + timedelta(hours=k)
            day = target.strftime(TIME)
            slot, printed, other, thirds, zero = select(clock, target, moment, ncei, iem)
            yy = int(truth[day,]["kp_thirds"]) >= 15
            line = []
            for v in ("2026", "2025"):
                b = original[v, str(k), moment]
                r = combined.pop((v, str(k), clock, moment))
                need(b["target_utc"] == day, "Annual target")
                check(
                    r,
                    target_utc=day,
                    source_utc=slot,
                    printed_utc=printed,
                    second_utc=other,
                    kp_thirds=thirds,
                    structural=zero,
                    **recon(b, thirds, rec["models"]),
                )
                qs = [float(r[c]) for c in VALUES]
                need(all(0 <= q <= 1 for q in qs), "Probability")
                line.append(qs)
                STATS["forecast_rows"] += 1
            events.append(yy)
            status.append(1 if slot else -zero)
            preds.append(line)
            block.append(step // 224)
        yield (
            str(k),
            clock,
            rec,
            np.array(events, dtype=int),
            np.array(status),
            np.array(preds),
            np.array(block),
        )
    need(len(original) == 13008 and not combined and len(truth) == 2184, "Test cases")


def precision(y, p):
    by = defaultdict(list)
    for a, b in zip(y, p, strict=True):
        by[b].append(a)
    tp = n = 0
    total = 0.0
    for score in sorted(by, reverse=True):
        z = by[score]
        tp += sum(z)
        n += len(z)
        total += sum(z) * tp / n
    return total / tp if tp else None


def averages(y, p):
    if not len(y):
        return dict(
            n=0,
            positive=None,
            base_rate=None,
            brier=None,
            mean_probability=None,
            log_loss=None,
            average_precision=None,
        )
    avg = lambda a: math.fsum(a) / len(y)
    logs = []
    for actual, q in zip(y, p, strict=True):
        b = min(1 - 1e-6, max(q, 1e-6))
        logs.append(-math.log(b if actual else 1 - b))
    return dict(
        n=len(y),
        positive=sum(y),
        base_rate=avg(y),
        brier=avg((y - p) ** 2),
        mean_probability=avg(p),
        log_loss=avg(logs),
        average_precision=precision(y, p),
    )


@lru_cache(None)
def design(n):
    return np.random.default_rng(140727).multinomial(n, [1 / n] * n, size=10000)


def gap(row, y, mask, b, changed):
    w = design(1 + max(b))
    count = np.bincount(b, weights=mask)
    difference = np.bincount(b, weights=y * mask)
    n = len(count)
    active = int(np.count_nonzero(difference))
    denom = w @ count
    valid = denom > 0
    attrs = dict(
        n=int(mask.sum()),
        blocks=n,
        changed=int((changed & mask).sum()),
        draws=int(valid.sum()),
        active_blocks=active,
        delta=y[mask].mean() if mask.any() else None,
        low=None,
        high=None,
        delete_min=None,
        delete_max=None,
    )
    if active >= 2 and valid.mean() >= 0.95:
        x = (w @ difference)[valid] / denom[valid]
        attrs["low"], attrs["high"] = np.percentile(x, [2.5, 97.5])
        STATS["intervals"] += 1
    if active >= 2 and max(count) < sum(count):
        delete = (sum(difference) - difference) / (sum(count) - count)
        attrs["delete_min"], attrs["delete_max"] = min(delete), max(delete)
    check(row, **attrs)


def audit(a):
    prefix = ["lead", "clock", "skip_days"]
    key = prefix + ["scope"]
    group = key + ["fit", "method"]

    def frames(k, cols):
        return index(raw(a.tables / (k + ".csv")), cols)

    coverage = frames("coverage", prefix)
    summaries = frames("scores", group)
    reliability = frames("reliability", group + ["lo"])
    costs = frames("costs", group + ["miss_cost"])
    deltas = frames("gaps", key + ["fit", "a", "b"])
    updates = frames("retraining", key + ["method"])
    STATS["rows"] = sum(map(len, (coverage, summaries, reliability, costs, deltas, updates)))
    for k, clock, rec, events, status, values, blocks in panels(a.reference, a.base, a.forecasts):
        for nskip in (0, 24):
            tag = k, clock, str(nskip // 8)
            actual, state, p, block = [z[nskip:] for z in (events, status, values, blocks)]
            has = state == 1
            check(
                coverage.pop(tag),
                n=len(actual),
                positive=sum(actual),
                structural=int(sum(state < 0)),
                missing=int(sum(state == 0)),
                matched=int(sum(has)),
                matched_positive=sum(actual[has]),
                fit_common=rec["paired"],
                fit_positive=rec["paired_positive"],
            )
            loss = (p - actual[:, None, None]) ** 2
            names = {m: i for i, m in enumerate(VALUES)}
            for scope, mask in (("complete", np.ones(len(actual), bool)), ("paired", has)):
                cols = (*tag, scope)
                outcome = actual[mask]
                for f, mode in enumerate(("update", "hold")):
                    for j, m in enumerate(VALUES):
                        group = (*cols, mode, m)
                        q = p[mask, f, j]
                        check(summaries.pop(group), **averages(outcome, q))
                        for low, high in zip(SPLITS, SPLITS[1:]):
                            use = (q >= low) & ((q < high) if high < 1 else (q <= high))
                            check(
                                reliability.pop((*group, format(low, ".12g"))),
                                hi=high,
                                n=sum(use),
                                mean=q[use].mean() if use.any() else None,
                                rate=outcome[use].mean() if use.any() else None,
                            )
                        for c in (1, 5, 10, 20):
                            call = q >= 1 / (1 + c)
                            h = sum(outcome[call])
                            e = sum(call) - h
                            misses = sum(outcome) - h
                            check(
                                costs.pop((*group, str(c))),
                                n=len(q),
                                hits=h,
                                false_alarms=e,
                                misses=misses,
                                correct_negatives=len(q) - h - e - misses,
                                cost_per_bin=(c * misses + e) / len(q) if len(q) else None,
                            )
                    for x, z in PAIRS:
                        i, j = names[x], names[z]
                        gap(
                            deltas.pop((*cols, mode, x, z)),
                            loss[:, f, i] - loss[:, f, j],
                            mask,
                            block,
                            p[:, f, i] != p[:, f, j],
                        )
                for j, m in enumerate(VALUES):
                    gap(
                        updates.pop((*cols, m)),
                        loss[:, 0, j] - loss[:, 1, j],
                        mask,
                        block,
                        p[:, 0, j] != p[:, 1, j],
                    )
                dif = loss[:, :, names["joint"]] - loss[:, :, names["matched"]]
                interaction = dif[:, 0] - dif[:, 1]
                gap(
                    updates.pop((*cols, "joint_minus_matched")),
                    interaction,
                    mask,
                    block,
                    interaction != 0,
                )
    need(
        not any((coverage, summaries, reliability, costs, deltas, updates)),
        "Unexpected result keys",
    )
    report = dict(
        status="passed", **STATS, files={p.name: digest(p) for p in sorted(a.tables.glob("*.csv"))}
    )
    with a.out.open("x", encoding="utf8", newline="\n") as f:
        json.dump(report, f, indent=2)
        f.write("\n")
    print(report)


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    for key in ("reference", "base", "forecasts", "tables", "out"):
        parser.add_argument("--" + key, type=Path, required=True)
    with threadpool_limits(limits=1):
        audit(parser.parse_args())
