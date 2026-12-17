"""Intersect the ranking and alert constraints before, not after, optimizing."""

import subprocess
import numpy as np

from common import need
from joint import builder, detail, make


def shared(data, d):
    """Encode losses of original hits that every compared service detected."""
    table = np.zeros((d.n, 32), dtype=np.int64)
    positive = np.flatnonzero(d.y[: d.t])
    mask = np.arange(32)
    events = []
    for group in np.split(positive, np.flatnonzero(np.diff(positive) > 1) + 1):
        ix = [k for i in group for k in (i, i + d.t) if d.lead[k] - 3 * (i - group[0]) >= 12]
        files = d.ids[ix]
        anchor = int(files.max())
        if anchor < 0:
            continue
        need(anchor - files[files >= 0].min() < 5, "Event span")
        survives = np.zeros(32, dtype=bool)
        for _, v, q, m, _ in data:
            service = v.models.index(m)
            hit = np.zeros(32, dtype=bool)
            for k in ix:
                ids = v.ids[k]
                live = (ids >= 0) & ((mask[:, None] >> (anchor - ids).clip(0, 4) & 1) == 0)
                option = np.where(live.any(axis=1), live.argmax(axis=1), 4)
                hit |= v.p[k, option, service] > q[int(v.lead[k]) // 24 - 1, service]
            if not hit[0]:
                break
            survives |= hit
        else:
            need(len(events) < 62, "Too many common events")
            table[anchor] += (~survives).astype("i8") << len(events)
            events.append(str(d.target[group[0]])[:16] + "Z")
    return events, table


def together(calls, exe, runs=2):
    # A call consists of (label, forecast panel, cutoffs, service name, roster).
    folder = exe.parent
    inputs = {}
    first = calls[0][1]
    metrics = []
    starts = []
    gaps = {}
    for label, d, q, name, roster in calls:
        for x in ("ids", "slots", "files", "lead", "issue", "target"):
            need(np.array_equal(getattr(first, x), getattr(d, x)), "Paired calendars differ")
        data, bank = make(d, q, name, roster, runs)
        inputs[label] = (d, data, bank)
        builder.prepare(data, bank, folder)
        tab = np.fromfile(folder / "terms.bin", dtype="<i8").reshape(d.n, 32, 41)
        spec = (folder / "panel.txt").read_text().splitlines()
        for line in spec[2:]:
            i, j, margin = map(int, line.split())
            key = (d.name, data["models"][i], data["models"][j])
            term = tab[:, :, j] - tab[:, :, i]
            if key in gaps:
                prev, delta = gaps[key]
                need(prev == margin and np.array_equal(term, delta), "Different scores")
            else:
                gaps[key] = (margin, term)
        starts.append(detail(d, data, bank, {})["hits"][0])
        metrics.extend([tab[:, :, k] for k in (10, 37, 13)])
    need(len(inputs) == len(calls) and len(calls) >= 2, "Duplicate service ID")
    start = 1 + len(gaps)
    eligible, shared_masks = shared(calls, first)
    need(start + len(metrics) < 41, "Too many independent rankings")
    values = np.zeros((first.n, 32, 41), dtype="<i8")
    with (folder / "panel.txt").open("w") as f:
        cuts = np.flatnonzero(first.cuts)
        print(first.n, first.cap, len(gaps), len(cuts), runs, 0, file=f)
        print(*cuts, file=f)
        for k, (margin, delta) in enumerate(gaps.values(), 1):
            print(0, k, margin, file=f)
            values[:, :, k] = delta
    values[:, :, start : start + len(metrics)] = np.stack(metrics, axis=-1)
    values[:, :, start + len(metrics)] = shared_masks
    values.tofile(folder / "terms.bin")
    (folder / "pair.txt").write_text(f"{len(calls)} {start} {starts[0] - starts[-1]}\n")
    lines = subprocess.check_output([exe, "paired"], cwd=folder, text=True).splitlines()
    report = dict(
        services=list(inputs), eligible=eligible, intact=starts, runs=runs, conditions={}, cases={}
    )
    check = {}
    for line in lines:
        key, *fields = line.split()
        if key == "case":
            a, b, c, e, *x = map(int, fields[1:])
            ids = [*range(a, b + 1), *range(c, e + 1)]
            check[fields[0]] = (ids, x[start : start + len(metrics)], x[start + len(metrics)])
        else:
            (
                count,
                shared_two,
                shared_max,
                common,
                ties,
                two,
                affected,
                total,
                low,
                high,
                *worst,
            ) = map(int, fields)
            report["conditions"][key] = dict(
                feasible=count,
                shared_two=shared_two,
                shared_max=shared_max,
                max_common=common,
                ties=ties,
                lists_all_lose_two=two,
                max_affected=affected,
                max_sum=total,
                first_minus_last=[low, high],
                max_each=worst,
            )
    replays = {
        k: detail(*args, {v: dict(files=ls) for v, (ls, _, _) in check.items()})["cases"]
        for k, args in inputs.items()
    }
    for tag, (ids, x, mask) in check.items():
        rows = [v[tag] for v in replays.values()]
        assert x == [u for r in rows for u in (r["changed"][0], r["added"][0], r["net"][0])]
        z = dict(
            files=ids,
            net=x[2::3],
            changed=x[::3],
            added=x[1::3],
            lost=[r["lost"][0] for r in rows],
            gained=[r["gained"][0] for r in rows],
            remaining=[r["timely"][0] for r in rows],
        )
        z["shared"] = sorted(set.intersection(*map(set, z["lost"])))
        assert sum(1 << eligible.index(i) for i in z["shared"]) == mask
        report["cases"][tag] = z
    for k, s in report["conditions"].items():
        cases = report["cases"]
        if s["lists_all_lose_two"]:
            assert len(cases[k + "_ids"]["shared"]) == s["shared_max"]
        assert min(cases[k + "_common"]["net"]) == s["max_common"]
        assert sum(cases[k + "_sum"]["net"]) == s["max_sum"]
        assert sum(i > 0 for i in cases[k + "_affected"]["net"]) == s["max_affected"]
        for j, v in enumerate(s["max_each"]):
            assert cases[k + "_service" + str(j)]["net"][j] == v
        for tip, v in zip(["min", "max"], s["first_minus_last"]):
            row = cases[k + "_" + tip]["remaining"]
            assert row[0] - row[-1] == v
        if k in ("fixed", "no_new"):
            for label, r in cases.items():
                if label.startswith(k + "_"):
                    assert not any(r["changed" if k == "fixed" else "added"])
    return report
