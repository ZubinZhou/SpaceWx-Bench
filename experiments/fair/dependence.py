"""Local event identities, shared-file dependence, and delete-one-group checks."""

from collections import defaultdict, Counter
from itertools import chain
from comparison import Study, Problem, episodes, np, need, save, write, Calendar
from flare import day_links, options
from calendar_test import contrast


def legal(cal, ids):
    return len(ids) <= cal.cap and sum(i - 1 not in ids or i in cal.cuts for i in ids) <= 2


def patterns(cal, scope):
    # Clip any feasible list to the full index interval of the relevant files.
    # Preserve interior fillers: dropping them could split one run into three.
    if not scope:
        yield []
        return
    first, last = min(scope), max(scope)
    need(last - first < 13, "scope too wide")
    for mask in range(1 << (last - first + 1)):
        lost = [first + i for i in range(last - first + 1) if mask >> i & 1]
        if legal(cal, lost):
            yield lost


def local_kp(st, index):
    d = st.d
    result = {}
    for group in episodes(d.y[: d.t]):
        t = str(d.target[group[0]])
        rows = [
            int(i + offset)
            for offset, h in [(0, 24), (d.t, 48)]
            for i in group
            if h - 3 * (i - group[0]) >= 12
        ]
        scope = {index[d.files[i]] for r in rows for i in d.ids[r] if i >= 0}

        def hit(lost, rows=rows):
            for r in rows:
                j = next(
                    (a for a, i in enumerate(d.ids[r]) if i < 0 or index[d.files[i]] not in lost),
                    4,
                )
                if d.p[r, j, 0] > st.q[r // d.t, 0]:
                    return True
            return False

        result[t] = (scope, hit)
    return result


def local_days(days, model, index):
    j = days.names.index(model)
    result = {}
    for t, d in days.days.items():
        if d["y"] != 1:
            continue
        links = day_links(d)

        def hit(lost, d=d, links=links):
            gone = [f for s, f in links if index[f] in lost]
            return bool(np.any(options(d, gone, len(days.names))[:, j] > days.q[j]))

        result[t] = ({index[f] for s, f in links}, hit)
    return result


def dependence(kp, days, model, summary):
    index = {f: i for i, (_, f) in enumerate(summary["files"])}
    cal = Calendar(summary["files"])
    left = local_kp(kp, index)
    right = local_days(days, model, index)
    hits = lambda q: [k for k, (_, fn) in q.items() if fn([])]
    need(
        set(hits(left)) == set(kp.intact["linear"]["event_leads"])
        and set(hits(right)) == set(days.base[model]["event_leads"]),
        "event identities",
    )
    tests = []
    for a in hits(left):
        x, fx = left[a]
        for b in hits(right):
            z, fz = right[b]
            if not x & z:
                continue
            cases = []
            for ids in patterns(cal, x | z):
                if fx(ids) or fz(ids):
                    continue
                for i in sorted(x & z & set(ids)):
                    restored = set(ids) - {i}
                    if fx(restored) and fz(restored):
                        cases.append((len(ids), ids, i))
            example = None
            if cases:
                _, ids, i = min(cases)
                example = dict(ids=ids, restore=i, file=cal.files[i])
                for key, st, name, event in [("kp", kp, "linear", a), ("flare", days, model, b)]:
                    replay = []
                    for lost in [ids, [f for f in ids if f != i]]:
                        local = [j for j, f in enumerate(st.calendar.files) if index[f] in lost]
                        replay.append(st.detail(name, local))
                    need(
                        event in replay[0]["lost"] and event not in replay[1]["lost"],
                        "restoration",
                    )
                    example[key] = replay
            tests.append(dict(kp=a, flare=b, shared=sorted(x & z), example=example))
    return dict(kp_hits=len(hits(left)), flare_hits=len(hits(right)), overlap=tests)


def encode_event(cal, scope, fn):
    indices = sorted(scope)
    table = np.array(
        [
            int(fn([i for b, i in enumerate(indices) if mask >> b & 1]))
            for mask in range(1 << len(indices))
        ],
        dtype=np.int64,
    )
    for i in range(len(indices)):
        z = table.reshape(-1, 2, 1 << i)
        z[:, 1] -= z[:, 0]
    return Problem(
        cal.files,
        int(table[0]),
        {
            tuple(i for b, i in enumerate(indices) if mask >> b & 1): -int(table[mask])
            for mask in np.flatnonzero(table)
            if mask
        },
    )


def influence(st):
    """Freeze forecast and event definitions. Leave whole groups out of scoring only."""
    d = st.d
    cal = st.calendar
    local = local_kp(st, {f: i for i, f in enumerate(cal.files)})
    triggered = st.intact["linear"]["event_leads"]
    base = st.intact["fallback"]["event_leads"]
    summary = []
    group_start = None
    prev = -100
    by_group = defaultdict(list)
    total = Counter()
    for g in episodes(d.y[: d.t]):
        t = str(d.target[g[0]])
        if g[0] - prev > 8:
            group_start = t
        prev = g[-1]
        scope, fn = local[t]
        term = encode_event(cal, scope, fn)
        total.update(term.terms)
        by_group[group_start].append((t, term))
        need(fn([]) == (t in triggered), "intact hit")
        losses = [ids for ids in patterns(cal, scope) if term.gain and not fn(ids)]
        mask = min(losses, key=lambda z: (len(z), z)) if losses else None
        if mask:
            need(t in st.detail("linear", mask)["lost"], "local replay")
        summary.append(
            dict(
                panel=d.name,
                event=t,
                group=group_start,
                peak_thirds=int(d.kp[g].max()),
                hit=int(t in triggered),
                base_hit=int(t in base),
                minimum_files=len(mask) if mask else "",
                example=" ".join(map(str, mask or [])),
            )
        )
    obj = st.obj["linear"]["hits"]
    need(total == Counter(obj.terms), "event increments")
    checks = []
    for group, items in by_group.items():
        now = obj
        h = len(base)
        for t, part in items:
            h -= int(t in base)
            now = contrast(now, part)
        v, ids = cal.optimum(now)
        got = set(st.read(ids)["linear"]["event_leads"])
        need(len(got - {t for t, part in items}) == v, "delete-group replay")
        checks.append(dict(panel=d.name, group=group, base=h, linear_floor=v, delta=h - v))
    return summary, checks
