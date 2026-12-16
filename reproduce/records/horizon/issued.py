"""Prediction ledgers and validation slices. No dependence on test-period errors."""

from calendar import monthrange
from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime, timedelta
import json
import numpy as np
from protocol import (
    HERE,
    CLOCKS,
    D,
    DAY,
    FIRST,
    STOP,
    US_NAMES,
    RIDGE,
    US_SCALE,
    FULL,
    HOURS,
    GB_NAMES,
    locked,
    observations,
    require,
    sha,
    csv_out,
    years,
)
from optimize import Table

HOUR = timedelta(hours=1)
HALF = HOUR / 2


def cut(year):
    return f"{year - 1}-12-05T00:00:00Z"


def verify_us(raw):
    """Check clocks, schedule edges, historical fit boundary and common backups."""
    data = {s: defaultdict(dict) for s in CLOCKS}
    targets = defaultdict(set)
    by_fold = defaultdict(list)
    labels = {}
    for r in raw["feedback"]:
        key = (r["clock"], r["source"], r["day"])
        require(
            key not in labels
            and r["day"] + "T20:00:00Z" < r["eligible"] <= CEILING
            and int(r["value"]) > 0,
            "feedback",
        )
        labels[key] = (int(r["value"]), r["eligible"])
    for r in raw["issued"]:
        c, d, t, h = r["clock"], r["decision"], r["target"], int(r["lead"])
        y = int(t[:4])
        doc = data[c][d]
        require(
            h in HOURS
            and h not in doc
            and (D(t) - D(d)).days * 24 - 3 == h
            and y in years(c),
            "US key",
        )
        require(r["pair"] in ("0", "1") and cut(y) < d, "US issue")
        if r["pair"] == "1":
            require(
                len(r["doc"]) == 64
                and d + "T20:00:00Z" <= r["stamp"] <= d + "T23:00:00Z",
                "US pair",
            )
        else:
            require(
                not r["doc"]
                and not r["stamp"]
                and len({r[v] for v in (*US_NAMES, *RIDGE)}) == 1,
                "US fallback",
            )
        require(int(r["x"]) + int(r["f"]) == 2 * int(r["half"]), "US midpoint")
        if h == 69:
            require(
                all(
                    r[k] == r[v]
                    for k, v in (
                        ("H", "P"),
                        ("H_plus", "P_plus"),
                        ("G", "Q"),
                        ("G_plus", "Q_plus"),
                    )
                ),
                "no old forecast",
            )
        doc[h] = r
        require((t, h) not in targets[c] and (c, "DSD", t) in labels, "target ledger")
        targets[c].add((t, h))
        by_fold[c, y, h].append(r)
    for r in raw["folds"]:
        c, y, h = r["clock"], int(r["year"]), int(r["lead"])
        rows = by_fold.pop((c, y, h))
        require(
            r["last_train"] < r["last_label"][:10] + "T00:00:00Z"
            and r["last_label"]
            < r["cut"]
            == cut(y)
            < r["first_decision"]
            == min(v["decision"] for v in rows),
            "fit before first issue",
        )
        require(
            len(rows) == int(r["n_test"])
            and sum(int(v["pair"]) for v in rows) == int(r["paired"]),
            "fit counts",
        )
    require(not by_fold, "missing fold")
    for c, docs in data.items():
        start, end = (
            ("2015-01-01", "2022-12-29")
            if c == "earlier"
            else ("2024-01-01", "2026-09-30")
        )
        n = (D(end) - D(start)).days + 1
        require(
            len(docs) == n + 2
            and len(targets[c]) == n * 3
            and all(start <= t <= end for t, h in targets[c]),
            "US roster",
        )
        keys = set()
        for d, group in docs.items():
            require(
                len({(r["pair"], r["doc"], r["stamp"], r["x"]) for r in group.values()})
                == 1,
                "one issue per date",
            )
            r = next(iter(group.values()))
            if r["pair"] == "1":
                require(r["doc"] not in keys, "duplicate release")
                keys.add(r["doc"])
    return data, labels


CEILING = locked()["cutoff"]


def prior(docs, labels, c, s, y):
    """Exclude the whole group unless all three verifications have cleared."""
    limit = cut(y)
    rows = {}
    truth = {}
    for d, group in docs.items():
        if d >= limit[:10] or set(group) != set(HOURS):
            continue
        days = [r["target"] for r in group.values()]
        if max(days) >= limit[:10] or any(
            (c, s, t) not in labels or labels[c, s, t][1] >= limit for t in days
        ):
            continue
        rows[d] = group
        truth.update({t: labels[c, s, t] for t in days})
    return rows, truth


def us_table(docs, truth, pick, ref="x"):
    """One exposed row per paired issue, including partial groups at calendar edges.

    pick/ref can be names or maps from target year to a vector of chosen names.
    The selected model may differ across a boundary inside a single report.
    """
    ids = tuple(
        sorted(
            d for d, group in docs.items() if next(iter(group.values()))["pair"] == "1"
        )
    )
    index = {d: i for i, d in enumerate(ids)}
    counts = [0] * len(HOURS)
    gains = np.zeros((len(ids), 3), dtype=np.int64)
    for d, group in docs.items():
        for h, r in group.items():
            t = r["target"]
            j = HOURS.index(h)
            counts[j] += 1
            yr = int(t[:4])
            a = pick if isinstance(pick, str) else pick[yr][j]
            b = ref if isinstance(ref, str) else ref[yr][j]
            v = truth[t][0] * US_SCALE
            g = abs(int(r[b]) - v) - abs(int(r[a]) - v)
            if d in index:
                gains[index[d], j] = g
            else:
                require(g == 0, "inactive report")
    return Table(ids, HOURS, tuple(counts), US_SCALE, gains)


def utc_day(d):
    """Settlement periods are local. UK clocks change on the last Sunday."""

    def sunday(m):
        t = d.replace(month=m, day=monthrange(d.year, m)[1])
        return t - DAY * ((t.weekday() + 1) % 7)

    return datetime(d.year, d.month, d.day) - HOUR * int(sunday(3) < d <= sunday(10))


def iso(t):
    return t.isoformat() + "Z"


def daily(rows):
    days = defaultdict(dict)
    for r in rows:
        d = D(r["settlementDate"])
        j = int(r["settlementPeriod"])
        v = int(r["demand"])
        u = utc_day(d) + HALF * (j - 1)
        require(
            j not in days[d]
            and iso(u) == r["startTime"]
            and iso(u + HALF) <= r["publishTime"] <= CEILING
            and 0 < v < 10**6,
            "settlement",
        )
        days[d][j] = (v, r["publishTime"])
    peaks = {}
    for d, a in days.items():
        end = utc_day(d + DAY)
        periods = (end - utc_day(d)) // HALF
        require(
            periods in (46, 48, 50) and min(a) > 0 and max(a) <= periods,
            "settlement slots",
        )
        if len(a) == periods:
            release = max(iso(end), max(pub for v, pub in a.values()))
            gate = datetime.fromisoformat(release[:-1]) + DAY
            require(iso(gate) <= CEILING, "peak guard")
            peaks[d] = max(v for v, p in a.values()), iso(gate)
    return peaks


@dataclass(frozen=True)
class Offer:
    day: str
    deadline: str
    target: str
    lead: int
    lagged_mw: int
    fallback_mw: int
    history: str

    def prices(self):
        return tuple(int(s.split("=")[1]) for s in self.history.split("|"))


def gb_records():
    """Build all candidates as of each cutoff, independently of the prior offer code."""
    events, actual = observations(["NDFD", "INDO"])
    peaks = daily(actual)
    by_key = {}
    batch = {}
    for r in events:
        stamp = r["publishTime"]
        d, t = D(stamp[:10]), D(r["forecastDate"])
        v = int(r["demand"])
        require(
            2 <= (t - d).days <= 14
            and (d, t) not in by_key
            and 0 < v < 10**6
            and stamp <= CEILING,
            "GB release",
        )
        by_key[d, t] = (stamp, v)
        if FIRST <= d < STOP:
            require(
                batch.setdefault(d, stamp) == stamp <= str(d) + "T18:00:00Z",
                "batch identity",
            )
    offers = []
    for i in range((STOP - FIRST).days):
        d = FIRST + DAY * i
        gate = str(d) + "T18:00:00Z"
        require(all((d, d + DAY * h) in by_key for h in range(2, 15)), "batch roster")
        for h in FULL:
            t = d + h * DAY
            points = [by_key[d - DAY * j, t] for j in range(15 - h)]
            require(all(s <= gate for s, v in points), "not yet offered")
            reserve = 35000
            for lag in (21, 28, 35):
                earlier = t - DAY * lag
                if (
                    earlier in peaks
                    and peaks[earlier][1] <= str(t - DAY * 14) + "T00:00:00Z"
                ):
                    reserve = peaks[earlier][0]
                    break
            offers.append(
                Offer(
                    str(d),
                    gate,
                    str(t),
                    h,
                    points[1][1],
                    reserve,
                    "|".join(f"{s}={v}" for s, v in points),
                )
            )
    pin = json.loads((HERE / "sources.json").read_bytes())
    require(
        len(offers) == pin["gb_uses"]
        and sha(csv_out(vars(r) for r in offers)) == pin["gb_offers"],
        "previous candidate ledger",
    )
    return offers, peaks


@dataclass(frozen=True)
class Frame:
    ids: tuple
    leads: tuple
    counts: tuple
    raw: np.ndarray
    mix: np.ndarray
    mask: np.ndarray
    verified: np.ndarray
    ref: int
    last: str
    fingerprint: str

    def gains(self, pick):
        if isinstance(pick, str):
            pick = (pick,) * len(self.leads)
        require(
            len(pick) == len(self.leads) and all(a in GB_NAMES for a in pick),
            "GB method",
        )
        val = np.zeros_like(self.raw)
        for j, (h, name) in enumerate(zip(self.leads, pick, strict=True)):
            if name == "50":
                val[:, :, j] = self.mix[:, :, j]
            elif int(name) >= h:
                val[:, :, j] = self.raw[:, :, j]
        return val

    def board(self, model, pick, ref="0", cap=0):
        g = self.gains(pick)
        if ref != "0":
            g -= self.gains(ref)
        # T loses the current issue only. The lagged service is protected.
        if model == "T" and not cap:
            states = None
            kind = "T"
        else:
            require(model in ("T", "P"), "contract")
            states = g[:, : cap + 1, :].copy() if cap else g
            if model == "T":
                states[:, 1:, :] = 0
            kind = "runs"
        return Table(
            self.ids, self.leads, self.counts, 2, g[:, 0, :], kind, states, cap
        )


def frame(offers, peaks, start, stop, asof=None, leads=FULL):
    """Reset exposure at start, protecting previous batches. stop is exclusive."""
    require(
        FIRST <= start < stop <= STOP and (not asof or stop <= D(asof[:10]) - DAY * 20),
        "calendar guard",
    )
    ids = tuple(str(start + j * DAY) for j in range((stop - start).days))
    index = {d: i for i, d in enumerate(ids)}
    shape = (len(ids), len(leads))
    mask = np.zeros(shape, dtype=bool)
    verified = np.zeros(shape, dtype=bool)
    raw = np.zeros((len(ids), 14, len(leads)), dtype=np.int64)
    mix = np.zeros_like(raw)
    ref = 0
    used = {}
    for r in offers:
        if r.day not in index or r.lead not in leads:
            continue
        i, j = index[r.day], leads.index(r.lead)
        require(
            not mask[i, j]
            and (asof is None or r.deadline < asof and r.target < asof[:10]),
            "GB validation",
        )
        mask[i, j] = True
        t = D(r.target)
        if t not in peaks or (asof and peaks[t][1] > asof):
            continue
        y, stamp = peaks[t]
        used[t] = y, stamp
        verified[i, j] = True
        old = r.lagged_mw
        a = 2 * abs(old - y)
        ref += a
        seq = list(r.prices()) + [r.fallback_mw]
        # A loss at a decision cannot remove more than i+1 eligible vintages.
        seq = seq[: i + 2]
        seq.extend([seq[-1]] * (14 - len(seq)))
        v = np.array(seq, dtype=np.int64)
        raw[i, :, j] = a - 2 * np.abs(v - y)
        mix[i, :, j] = a - np.abs(v + old - 2 * y)
    require(
        mask.all() and (raw[:, 1, :] == 0).all() and (mix[:, 1, :] == 0).all(),
        "GB exposure",
    )
    digest = sha(
        "".join(f"{d},{v},{s}\n" for d, (v, s) in sorted(used.items())).encode()
    )
    return Frame(
        ids,
        leads,
        tuple(verified.sum(axis=0).tolist()),
        raw,
        mix,
        mask,
        verified,
        ref,
        max(s for v, s in used.values()),
        digest,
    )
