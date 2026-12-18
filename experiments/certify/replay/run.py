"""Rebuild the retrospective archive replay using frozen SpaceWx-Bench inputs."""

import csv
import hashlib
import sys
from datetime import datetime, timedelta
from fractions import Fraction
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from tasks import BANK, Events, Study, kp, need, outcomes, panel
from response import episodes


def tokens(items):
    return " ".join(map(str, items))


def calendar(t, year):
    with (BANK.parent / "data/clocks.csv").open(encoding="utf8") as f:
        rows = list(csv.DictReader(f))

    def slots(suffix):
        return {datetime.fromisoformat(r["scheduled_utc"].replace("Z","+00:00")): r["file"]
                for r in rows if r["panel"] == "fixed-year" + year + suffix}

    main, wire = slots(""), slots("-wmo")
    need(list(main.values()) == list(t.files), "calendar mismatch")
    gaps = sorted(main.keys() - wire.keys())
    index = {date: i for i, date in enumerate(main)}
    return index, gaps


def masks(index, gaps, source, wrap):
    """Keep the half-day slot. Drop slots outside the target archive."""
    day = timedelta(days=1)
    span = (max(index) - min(index)).days + 1
    count = span if wrap else (max(source) - min(source)).days + 2 - span
    lists = {-1: ()}
    for offset in range(count):
        delta = [g - min(source) for g in gaps]
        shifted = [(x + day * offset) % (day * span) if wrap else x - day * offset
                   for x in delta]
        dates = {min(index) + x for x in shifted}
        lists[offset] = tuple(sorted(index[x] for x in dates if x in index))
    need(len(set(lists.values())) == len(lists), "duplicate list")
    return lists


def score(ev, ids, chain):
    """Return per-episode hits, false coverage and the chosen version by call."""
    d = ev.st.d
    ranks = np.full(len(d.ids), d.p.shape[1] - 1)
    for k in range(d.ids.shape[1] if chain else 1):
        use = (d.length > k) & ~np.isin(d.ids[:, k], ids) & (ranks > k)
        ranks[use] = k
    flags = ev.alert[np.arange(len(ranks)), ranks].reshape(2, d.t, d.m)
    false = 3 * (flags.any(0) & (d.y[:d.t, None] == 0)).sum(0)
    timely = flags[:, ev.idx] & (np.array([24, 48])[:, None, None]
                                 - ev.delta[None, :, None] >= 12)
    hits = np.logical_or.reduceat(timely.any(0), ev.reduce, axis=0)
    if chain:
        check = ev.replay(ids)
        for i, name in enumerate(d.models):
            need((hits[:, i].sum(), false[i]) == (check[name]["all"], check[name]["false"]),
                 "replay mismatch")
    return hits, false, ranks


def margins(u):
    return (u.min(0)[:, None] - u.max(0)[None, :],
            (u[:, :, None] - u[:, None, :]).min(0))


def keep(matrix):
    return np.flatnonzero(matrix.max(0) <= 0).tolist()


def roster(names, ix):
    return tokens(sorted(names[i] for i in ix))


def trace(ev, ranks, names, chain, out):
    d = ev.st.d
    for i in np.flatnonzero(d.target == "2026-04-19T06:00:00Z"):
        k = ranks[i]
        for n in ["residual", "hinge"]:
            j = names.index(n)
            out.append(dict(backups=int(chain), model=n, issue=d.issue[i],
                            target=d.target[i], kp_thirds=d.kp[i],
                            primary=d.files[d.ids[i, 0]] if d.length[i] else "unavailable",
                            selected=d.files[d.ids[i, k]] if k < d.length[i] else "terminal",
                            probability=f"{d.p[i, k, j]:.8f}",
                            threshold=f"{ev.st.q[i // d.t, j]:.8f}",
                            alert=int(ev.alert[i, k, j])))


def mechanism(t, tests, rule, tables):
    ev, names = t.events, t.names
    a, b = names.index("residual"), names.index("hinge")
    runs = {}
    for chain in (False, True):
        events, hours = [], []
        for offset, ids in tests.items():
            h, f, ranks = score(ev, ids, chain)
            if rule == "any" and offset == 18:
                trace(ev, ranks, names, chain, tables["trace"])
            events.append(h)
            hours.append(f)
        hits, false = np.stack(events), np.stack(hours)
        utility = 48 * hits.sum(1) - false
        runs[chain] = hits, utility
        sep, joint = margins(utility)
        dh = hits[:, :, a].sum(1) - hits[:, :, b].sum(1)
        df = false[:, a] - false[:, b]
        need(dh.min() > 0, "cost direction")
        gap = 48 * dh - df
        tables["mechanism"].append(dict(
            rule=rule, backups=int(chain), independent=sep[a, b], shared=joint[a, b],
            ind_names=roster(names, keep(sep)), shared_names=roster(names, keep(joint)),
            lower_open=str(max(Fraction(int(y), int(x)) for x, y in zip(dh, df))),
            negative=int(sum(gap < 0)), offset18=gap[19], worst=list(tests)[gap.argmin()]))
        for j, offset in enumerate(tests):
            tables["gaps"].append(dict(rule=rule, backups=int(chain), offset=offset,
                                       hits=dh[j], false_hours=df[j], utility=gap[j]))
    d = ev.st.d
    groups = episodes(d.y[:d.t], 7)
    need(len(groups) == 27, "quiet groups")
    need(sum(np.isin(ev.starts, g).sum() for g in groups) == len(ev.starts), "coverage")
    for group in groups:
        take = np.isin(ev.starts, group)
        u0, u1 = [u - 48 * hits[:, take].sum(1) for hits, u in runs.values()]
        g0, g1 = [u[:, a] - u[:, b] for u in (u0, u1)]
        shared0, shared1 = [keep(margins(u)[1]) for u in (u0, u1)]
        switches = (g0 < 0) & (g1 > 0)
        excludes = b in shared0 and b not in shared1 and g1.min() > 0
        tables["omissions"].append(dict(
            rule=rule, start=d.target[group[0]], end_bin=d.target[group[-1]],
            removed=int(take.sum()), bypass_min=g0.min(), backup_min=g1.min(),
            bypass18=g0[19], backup18=g1[19], switches=int(switches.sum()),
            bypass_names=roster(names, shared0), backup_names=roster(names, shared1),
            exclusion=int(excludes), passed=int(excludes and switches.any())))
    return runs[True][1]


def evaluate(ev, ids, rule, path, offset, tables):
    h, f, _ = score(ev, ids, True)
    u = 48 * h.sum(0) - f
    for k, n in enumerate(ev.st.d.models):
        tables["scores"].append(dict(rule=rule, path=path, offset=offset,
                                     model=n, hits=h[:, k].sum(), false_hours=f[k], utility=u[k]))
    return u


def freeze(old, shifts, rule, tables):
    names = old.names
    scores = np.stack([evaluate(old.events, m, rule, "selection25", i, tables)
                       for i, m in shifts.items()])
    sep, joint = margins(scores)
    independent, shared = keep(sep), keep(joint)
    order = sorted(range(len(names)), key=lambda i: (-scores[0, i], names[i]))
    safe = min(range(len(names)), key=lambda i: (-scores[:, i].min(), names[i]))
    need(set(shared) <= set(independent) and order[0] in shared, "nesting")
    for k in set(independent) - set(shared):
        for j in np.flatnonzero(joint[:, k] > 0):
            loc = (scores[:, j] - scores[:, k]).argmin()
            tables["exclusions"].append(dict(rule=rule, excluded=names[k], by=names[j],
                                             offset=list(shifts)[loc], margin=joint[j, k]))
    return dict(independent=independent, shared=shared, top_k=order[:len(shared)],
                champion=order[:1], maximin=[safe], base=[names.index("fallback")])


def transfer(old, new, rule, source, gaps, dest, actual, tests, stress, tables):
    shifts = masks(source, gaps, source, True)
    need(len(shifts) == 334, "selection masks")
    names = old.names
    selected = freeze(old, shifts, rule, tables)
    wire = outcomes(panel(BANK, "fixed-year26-wmo"))
    need(names == new.names == wire.models and
         np.array_equal(wire.target, new.events.st.d.target), "target schedule")
    wmo = Events(Study(wire, old.events.st.q), 0, rule == "first")
    observed = tuple(sorted(dest[x] for x in actual))
    paths = {"delete26": {0: observed}, "iem26": {0: ()}, "stress26": tests}
    if rule == "any":
        for tag, all_lists in [("selection25", shifts), *paths.items()]:
            for offset, ids in all_lists.items():
                tables["masks"].append(dict(path=tag, offset=offset, count=len(ids),
                                            indices=tokens(ids)))
    for path, cases in paths.items():
        ev = wmo if path == "iem26" else new.events
        u = np.stack([evaluate(ev, ids, rule, path, k, tables) for k, ids in cases.items()])
        if path == "stress26":
            need(np.array_equal(u, stress), "mechanism mismatch")
        for method, ix in selected.items():
            loss = u.max(1) - u[:, ix].max(1)
            tables["transfer"].append(dict(
                rule=rule, path=path, method=method, size=len(ix), names=roster(names, ix),
                paths=len(cases), missed=int(sum(loss > 0)), max_loss=loss.max(),
                worst_offset=list(cases)[loss.argmax()]))
            for offset, value in zip(cases, loss):
                tables["losses"].append(dict(rule=rule, path=path, method=method,
                                             offset=offset, loss=value))


def save(tables, folder):
    folder.mkdir()
    for name, rows in tables.items():
        path = folder / (name + ".csv")
        with path.open("w", encoding="utf8", newline="") as f:
            writer = csv.DictWriter(f, list(rows[0]), lineterminator="\n")
            writer.writeheader()
            writer.writerows(rows)
        ref = HERE / "tables" / path.name
        if ref.exists():
            need(path.read_bytes() == ref.read_bytes(), "reference mismatch " + name)
        print(path.name, len(rows))


def main(folder):
    digest = hashlib.sha256((HERE / "PLAN.md").read_bytes()).hexdigest()
    need(digest == (HERE / "FREEZE.txt").read_text().splitlines()[1].lower(), "plan")
    tables = {k: [] for k in ("mechanism", "gaps", "omissions", "trace",
                              "scores", "masks", "exclusions", "transfer", "losses")}
    for first in (False, True):
        old, new = list(kp(first=first))
        rule = "first" if first else "any"
        source, gaps = calendar(old, "25")
        dest, actual = calendar(new, "26")
        tests = masks(dest, gaps, source, False)
        need((len(gaps), len(actual), len(tests)) == (27, 5, 63), "mask counts")
        u = mechanism(new, tests, rule, tables)
        transfer(old, new, rule, source, gaps, dest, actual, tests, u, tables)
    save(tables, folder)


if __name__ == "__main__":
    main(Path(sys.argv[1]))
