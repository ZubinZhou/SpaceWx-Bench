"""Separate calculation. Shares identifiers and readers, no producer, solver or selector.

Charge solar history damage on its *earlier* date looking into the next
three decisions. For electricity condition on an incoming run and recurse
backwards. Recreate offers by target directly from the two provider tables.
"""

from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime, timedelta
import numpy as np
from protocol import (
    D,
    DAY,
    US_SCALE,
    HOURS,
    US_NAMES,
    RIDGE,
    FULL,
    FIRST,
    STOP,
    require,
    observations,
)

BIG = 2**61


def losses(z):
    ranked = sorted((i for i in z if i > 0), reverse=True)
    v = sum(z)
    ans = [v]
    for b in ranked:
        v -= b
        ans.append(v)
    return ans + [v] * (len(z) - len(ranked))


def backwards(base, increment, k):
    # Lost release i erases its own gains and changes future *served*
    # gains if it supplied their history. Earliest state at bit zero.
    n = len(base)
    affected = np.zeros((n, 8), dtype=np.int64)
    affected[:] = base[:, None]
    for j in range(3):
        affected[:, [s for s in range(8) if not s & (1 << j)]] += increment[:, j, None]
    require(int(np.abs(affected).max()) * n < 2**60, "independent history range")
    f = np.full((8, k + 1), -BIG, dtype=np.int64)
    f[0, 0] = 0
    out = np.empty_like(f)
    for row in affected[::-1]:
        np.maximum(f[:4], f[4:], out=out[::2])
        p = f[:, :k] + row[:, None]
        np.maximum(p[:4], p[4:], out=out[1::2, 1:])
        out[1::2, 0] = -BIG
        f, out = out, f
    return (base.sum() - np.maximum.accumulate(f.max(axis=0))).tolist()


def conditional(g, cap, k):
    # All future scores conditional on the current incoming run of losses.
    # The states contrast with a forward pass indexed by the last realized run.
    n, m = g.shape
    require(int(np.abs(g).max()) * n < 2**60, "independent run range")
    f = np.zeros((m, k + 1), dtype=np.int64)
    out = np.empty_like(f)
    for r in g[::-1]:
        out[:] = f[0] + r[0]
        np.minimum(out[:-1, 1:], f[1:, :-1] + r[1:, None], out=out[:-1, 1:])
        if not cap:
            np.minimum(out[-1, 1:], f[-1, :-1] + r[-1], out=out[-1, 1:])
        f, out = out, f
    return f[0].tolist()


@dataclass
class Other:
    dates: tuple
    leads: tuple
    counts: tuple
    scale: int
    gain: np.ndarray
    impacts: np.ndarray | None = None
    sequence: np.ndarray | None = None
    cap: int = 0

    def path(self, q, k=None):
        k = len(self.dates) if k is None else k
        if not self.dates:
            require(k == 0, "budget without exposure")
            return [0]
        src = self.gain if self.sequence is None else self.sequence
        if self.sequence is None and self.impacts is None:
            if max(map(abs, q)) * int(np.abs(src).max()) * len(q) * len(src) < 2**60:
                return losses((src @ np.array(q, dtype=np.int64)).tolist())[: k + 1]
            return losses(
                [sum(a * b for a, b in zip(x, q, strict=True)) for x in src.tolist()]
            )[: k + 1]
        limit = (
            max(map(abs, q))
            * len(q)
            * max(
                int(np.abs(src).max()),
                0 if self.impacts is None else int(np.abs(self.impacts).max()),
            )
        )
        require(limit * len(src) < 2**58, "separate integer range")
        coeff = np.array(q, dtype=np.int64)
        if self.impacts is not None:
            terms = self.impacts @ coeff
            z = self.gain @ coeff
            return (
                backwards(z, terms, k) if terms.any() else losses(z.tolist())[: k + 1]
            )
        return conditional(self.sequence @ coeff, self.cap, k)

    def by_lead(self):
        return [(1,) * len(self.leads)] + [
            tuple(int(x == h) for x in self.leads) for h in self.leads
        ]

    def tot(self, dates):
        bad = set(dates)
        require(len(bad) == len(dates) and bad <= set(self.dates), "named releases")
        total = np.zeros(len(self.leads), np.int64)
        run = 0
        for i, d in enumerate(self.dates):
            run = run + 1 if d in bad else 0
            if self.sequence is not None:
                require(not self.cap or run <= self.cap, "mask cap")
                total += self.sequence[i, min(run, self.sequence.shape[1] - 1)]
            elif d not in bad:
                total += self.gain[i]
                if self.impacts is not None:
                    for lag in range(1, min(i, 3) + 1):
                        if self.dates[i - lag] in bad:
                            total -= self.impacts[i - lag, lag - 1]
        return total.tolist()

    def values(self, k, cache=None):
        extrema = []
        for q in self.by_lead():
            if cache is None:
                line = self.path(q, k)
            else:
                raw = self.gain if self.sequence is None else self.sequence
                sig = (raw @ np.asarray(q)).tobytes()
                require(self.impacts is None, "cache scope")
                if sig not in cache:
                    cache[sig] = self.path(q)
                line = cache[sig]
            extrema.append(line[k])
        return extrema


class SolarFile:
    def __init__(self, panel, rows, y):
        docs = {}
        uses = defaultdict(list)
        count = [0] * 3
        sched = defaultdict(int)
        for r in rows:
            h = int(r["step"]) - 1
            t = r["target"]
            sched[r["day"][:4]] += 1
            count[h] += int(t in y)
            if r["active"] == "1":
                docs[r["forecast"]] = r["day"]
                if r["history"]:
                    docs[r["history"]] = str(D(r["day"]) - DAY * (h + 1))
                if t in y:
                    uses[r["forecast"]].append((h, r, y[t]))
        self.docs = docs
        self.uses = uses
        self.count = tuple(count)
        self.sched = sched
        self.hours = (7, 31, 55) if panel[0] == "B" else HOURS
        self.whole = tuple(sorted(docs, key=docs.get))
        self.full = tuple(key for key in self.whole if len(uses[key]) == 3)

    def build(self, scope="triples", a="direction", b="x", contract="P", keep=None):
        keys = self.whole if scope == "calendar" else self.full
        if keep is not None:
            keys = tuple(key for key in keys if keep(self.docs[key]))
        n = len(keys)
        pos = {k: i for i, k in enumerate(keys)}
        g = np.zeros((n, 3), dtype=np.int64)
        edge = np.zeros((n, 3, 3), dtype=np.int64)
        for i, key in enumerate(keys):
            for j, r, y in self.uses[key]:
                g[i, j] = abs(int(r[b]) - y) - abs(int(r[a]) - y)
                if contract == "P" and r["history"] in pos:
                    p = pos[r["history"]]

                    def residual(name):
                        other = {"trend": "x", "direction": "mid"}.get(name, name)
                        return abs(int(r[other]) - y)

                    require(1 <= i - p <= 3, "prior")
                    edge[p, i - p - 1, j] = g[i, j] - (residual(b) - residual(a))
        return Other(
            tuple(self.docs[k] for k in keys),
            self.hours,
            self.count if scope == "calendar" else (n,) * 3,
            2,
            g,
            edge if contract == "P" else None,
        )


def solar_files():
    panels = ("N96", "B01", "B13", "N15", "N24")
    targets, *panels_raw = observations(["target"] + [k + "-base" for k in panels])
    y = {r["day"]: 2 * int(r["flux"]) for r in targets if r["flux"]}
    return {
        name: SolarFile(name, records, y)
        for name, records in zip(panels, panels_raw, strict=True)
    }


def gb_source():
    forecast, obs = observations(["NDFD", "INDO"])
    days = defaultdict(list)
    for r in obs:
        days[D(r["settlementDate"])].append(r)
    peak = {}
    stamps = {}
    for d, rows in days.items():
        # Check local-day coverage via consecutive observed UTC beginnings.
        # Only these dates can be used as verification or a reserve.
        if not D("2021-11-01") <= d <= D("2026-01-13"):
            continue
        start = min(x["startTime"] for x in rows)
        end = min(x["startTime"] for x in days[d + DAY])

        def dt(s):
            return datetime.fromisoformat(s[:-1])

        n = (dt(end) - dt(start)) // timedelta(minutes=30)
        if (
            len(rows) == n
            and n in (46, 48, 50)
            and max(int(x["settlementPeriod"]) for x in rows) == n
        ):
            require(
                min(int(x["settlementPeriod"]) for x in rows) == 1, "first interval"
            )
            peak[d] = max(int(x["demand"]) for x in rows)
            stamps[d] = (
                dt(max(end, max(x["publishTime"] for x in rows))) + DAY
            ).isoformat() + "Z"
    lookup = defaultdict(dict)
    for r in forecast:
        if r["publishTime"][11:] <= "18:00:00Z":
            lookup[D(r["forecastDate"])][D(r["publishTime"][:10])] = int(r["demand"])
    return peak, stamps, lookup


class Power:
    def __init__(self, raw, start=FIRST, end=STOP, leads=FULL, limit=None):
        peak, stamps, ledger = raw
        self.dates = tuple(str(start + i * DAY) for i in range((end - start).days))
        self.hs = leads
        self.raw = np.zeros((len(self.dates), 14, len(leads)), dtype=np.int64)
        self.half = np.zeros_like(self.raw)
        self.missing = {}
        self.ref = 0
        self.used = {}
        count = [0] * len(leads)
        for i, stamp in enumerate(self.dates):
            d = D(stamp)
            for j, h in enumerate(leads):
                t = d + DAY * h
                seq = [
                    v for day, v in sorted(ledger[t].items(), reverse=True) if day <= d
                ]
                require(len(seq) == 15 - h, "issue stream")
                if len(seq) <= i + 1:
                    reserve = 35000
                    for lag in (21, 28, 35):
                        r = t - DAY * lag
                        if r in peak and stamps[r] <= str(t - 14 * DAY) + "T00:00:00Z":
                            reserve = peak[r]
                            break
                    seq.append(reserve)
                seq = seq[: i + 2]
                if t not in peak or (limit and stamps[t] > limit):
                    self.missing[stamp, h] = (str(t), seq)
                    continue
                y = peak[t]
                count[j] += 1
                self.used[t] = (y, stamps[t])
                v = 2 * abs(seq[1] - y)
                self.ref += v
                q = np.array(seq + [seq[-1]] * (14 - len(seq)))
                self.raw[i, :, j] = v - 2 * np.abs(q - y)
                self.half[i, :, j] = v - np.abs(q + seq[1] - 2 * y)
        self.counts = tuple(count)

    def by(self, names):
        if isinstance(names, str):
            names = [names] * len(self.hs)
        return np.stack(
            [
                self.half[:, :, j]
                if name == "50"
                else self.raw[:, :, j] * int(int(name) >= h)
                for j, (name, h) in enumerate(zip(names, self.hs, strict=True))
            ],
            axis=2,
        )

    def build(self, choice, model, ref="0", cap=0):
        seq = self.by(choice) - self.by(ref)
        if model == "T":
            seq[:, 1:, :] = 0
        ext = seq[:, : cap + 1, :] if cap else seq if model == "P" else None
        return Other(
            self.dates, self.hs, self.counts, 2, seq[:, 0, :], sequence=ext, cap=cap
        )


class US:
    def __init__(self, raw, c):
        self.by_day = defaultdict(list)
        self.y = defaultdict(dict)
        for r in raw["feedback"]:
            if r["clock"] == c:
                self.y[r["source"]][r["day"]] = (int(r["value"]), r["eligible"])
        for r in raw["issued"]:
            if r["clock"] == c:
                self.by_day[r["decision"]].append(r)

    def validation(self, source, cutoff):
        truth = {
            d: v for d, v in self.y[source].items() if v[1] < cutoff and d < cutoff[:10]
        }
        chosen = {
            d: rows
            for d, rows in self.by_day.items()
            if len(rows) == 3 and all(r["target"] in truth for r in rows)
        }
        return USRows(chosen, truth)

    def test(self, scope="calendar", include=None):
        chosen = {}
        for day, rows in self.by_day.items():
            if scope == "triples" and (len(rows) != 3 or rows[0]["pair"] == "0"):
                continue
            v = [r for r in rows if include is None or int(r["target"][:4]) in include]
            if v:
                chosen[day] = v
        return USRows(chosen, self.y["DSD"])


class USRows:
    def __init__(self, chosen, truth):
        self.dates = tuple(
            sorted(d for d, rows in chosen.items() if rows[0]["pair"] == "1")
        )
        idx = {k: i for i, k in enumerate(self.dates)}
        n = len(self.dates)
        self.g = {a: np.zeros((n, 3), dtype=np.int64) for a in (*US_NAMES, *RIDGE)}
        self.yr = np.zeros((n, 3), dtype=np.int64)
        self.used = {}
        self.ref = 0
        count = [0] * 3
        for d, items in chosen.items():
            for r in items:
                t = r["target"]
                self.used[t] = truth[t]
                y = truth[t][0] * US_SCALE
                j = HOURS.index(int(r["lead"]))
                count[j] += 1
                loss = abs(y - int(r["x"]))
                self.ref += loss
                if d in idx:
                    i = idx[d]
                    self.yr[i, j] = int(t[:4])
                    for a, v in self.g.items():
                        v[i, j] = loss - abs(y - int(r[a]))
        self.counts = tuple(count)

    def values(self, options):
        if isinstance(options, str):
            return self.g[options]
        val = np.zeros_like(self.yr)
        for y, vec in options.items():
            for j, a in enumerate(vec):
                val[:, j] += self.g[a][:, j] * (self.yr[:, j] == y)
        return val

    def build(self, a, b="x"):
        return Other(
            self.dates, HOURS, self.counts, US_SCALE, self.values(a) - self.values(b)
        )
