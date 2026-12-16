"""Respect the five frozen issue rosters, lead clocks and history dependencies."""

from collections import Counter, defaultdict
from dataclasses import dataclass
import numpy as np
from protocol import D, DAY, HOURS, PANELS, observations, require
from optimize import Table

COMPARISONS = (
    ("direction", "x"),
    ("raw", "x"),
    ("mid", "x"),
    ("trend", "x"),
    ("capped", "x"),
    ("direction", "mid"),
    ("direction", "trend"),
)
FIELDS = ("x", "raw", "mid", "trend", "capped", "direction")


@dataclass(frozen=True)
class Solar:
    panel: str
    leads: tuple
    dates: dict
    groups: dict
    counts: tuple
    scheduled: Counter
    unknown: tuple

    def keys(self, scope):
        return tuple(
            sorted(
                d
                for d in self.dates
                if scope == "calendar" or len(self.groups.get(d, {})) == 3
            )
        )

    def boards(self, scope, a="direction", b="x", retain=None):
        days = self.keys(scope)
        if retain is not None:
            require(scope == "triples", "time subsets use complete releases")
            days = tuple(d for d in days if retain(d))
        index = {d: i for i, d in enumerate(days)}
        n = len(days)
        val = np.zeros((n, 8, 3), dtype=np.int64)
        for i, d in enumerate(days):
            for j, (nom, backup, prev) in self.groups.get(d, {}).items():
                g = nom[b] - nom[a]
                val[i, :, j] = g
                if prev in index:
                    lag = i - index[prev]
                    require(1 <= lag <= 3, "history span")
                    for mask in range(8):
                        if mask & (1 << (lag - 1)):
                            val[i, mask, j] = backup[b] - backup[a]
        counts = self.counts if scope == "calendar" else (n,) * 3
        args = days, self.leads, counts, 2, val[:, 0, :]
        return Table(*args), Table(*args, "memory", val)


def predictions(x, f, prior):
    # Inputs to this function are sfu, outputs are integer half-sfu.
    motion = x - prior if prior is not None else 0
    sign = motion * (f - x)
    return dict(
        x=2 * x,
        raw=2 * f,
        mid=x + f,
        trend=2 * x + motion,
        capped=2 * x + max(-3, min(3, f - x)),
        direction=2 * f if sign > 0 else 2 * x if sign < 0 else x + f,
    )


def build(panel, rows, truth):
    belgium = panel.startswith("B")
    hours = (7, 31, 55) if belgium else HOURS
    dates = {}
    groups = defaultdict(dict)
    use = [0] * 3
    scheduled = Counter()
    seen = set()
    unknown = []
    for r in rows:
        d, t = r["day"], r["target"]
        j = int(r["step"]) - 1
        require(
            (d, j) not in seen
            and j in (0, 1, 2)
            and (D(t) - D(d)).days == j + int(not belgium),
            "solar schedule",
        )
        seen.add((d, j))
        scheduled[d[:4]] += 1
        require(
            r["deadline"] == d + ("T13:00:00Z" if belgium else "T23:00:00Z"),
            "decision clock",
        )
        y = truth[t]
        use[j] += int(y is not None)
        if r["active"] == "0":
            require(
                all(int(r[k]) == 2 * int(r["backup"]) for k in FIELDS),
                "common fallback",
            )
            continue
        report = r["forecast"]
        require(
            r["active"] == "1"
            and len(report) == 64
            and report == r["observation"] == dates.setdefault(d, report),
            "current release",
        )
        prev = None
        old = None
        require(bool(r["prior"]) == bool(r["history"]), "reading")
        if r["history"]:
            prev = str(D(d) - DAY * (j + 1))
            require(
                dates.setdefault(prev, r["history"]) == r["history"], "earlier release"
            )
            old = int(r["prior"])
        x, f = int(r["x"]) // 2, int(r["raw"]) // 2
        now = predictions(x, f, old)
        fallback = predictions(x, f, None)
        require(all(int(r[k]) == now[k] for k in FIELDS), "issued prediction")
        if y is not None:

            def losses(vals):
                return {k: abs(v - y) for k, v in vals.items()}

            groups[d][j] = (losses(now), losses(fallback), prev)
        else:
            unknown.append((d, t, j, now, fallback))
    require(
        len(dates) == len(set(dates.values())) and sum(use) == len(rows) - len(unknown),
        "exposure",
    )
    return Solar(
        panel, hours, dates, dict(groups), tuple(use), scheduled, tuple(unknown)
    )


def all_panels():
    data = observations(["target", *(p + "-base" for p in PANELS)])
    target = next(data)
    truth = {r["day"]: 2 * int(r["flux"]) if r["flux"] else None for r in target}
    require(len(target) == len(truth), "target key")
    return {p: build(p, next(data), truth) for p in PANELS}
