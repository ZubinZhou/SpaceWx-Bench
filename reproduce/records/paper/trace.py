"""Check the dated forecast example, compression, and named-loss comparisons."""

from pathlib import Path
import sys
import csv
import io
import json
from copy import deepcopy
from hashlib import sha256
from itertools import combinations, product
from zipfile import ZipFile

import preserve as arc
from preserve import check

HERE = Path(__file__).resolve().parent

TARGET = "2022-04-08T23:00:00Z"
LOST = ("2022-04-07", "2022-04-06")
DEMO = b"2022-04-05,2022-04-05T13:45:00Z,1,peak,2022-04-08T23:00:00Z,31580\n"


def stable(d):
    return (
        json.dumps(d, indent=2, ensure_ascii=False, sort_keys=True, allow_nan=False)
        + "\n"
    ).encode()


def sha(raw):
    return sha256(raw).hexdigest()


def exclusive(p, raw):
    with p.open("xb") as f:
        f.write(raw)


def records(raw):
    return list(csv.DictReader(io.StringIO(raw.decode("utf8"))))


def check_pair(api, dest, records_kit):
    # A single use of the three-lead schedule. Change only a hidden entry.
    demo = [
        (HERE / ("april-" + f + ".csv")).read_bytes()
        for f in ("calendar", "releases", "truth")
    ]
    cal, offers, observed = demo
    check(offers.count(DEMO) == 1, "example identity")
    with ZipFile(records_kit / "inputs.zip") as data:
        forecasts = records(data.read("NDFD.csv"))
        metered = records(data.read("INDO.csv"))
    history = [
        (r["publishTime"], int(r["demand"]))
        for r in forecasts
        if r["forecastDate"] == "2022-04-09"
    ]
    check(
        sorted(history) == [(r["issued"], int(r["forecast"])) for r in records(offers)]
        and len(history) == 13,
        "published entries",
    )
    held = {t[:10]: v for t, v in history}
    check(held["2022-04-02"] == 31300 and held["2022-04-05"] == 31580, "hidden value")
    change = offers.replace(
        DEMO, DEMO.replace(b"31580", str(held["2022-04-02"]).encode())
    )
    a = api.jsonbytes(api.seal(cal, offers))
    b = api.jsonbytes(api.seal(cal, change))
    left, right = arc.load(a, sha(a)), arc.load(b, sha(b))
    c0, _ = arc.plan(left, 1)
    c1, extra = arc.plan(left, 2)
    check(
        c0["can_restore_values"]
        and not c1["can_restore_values"]
        and extra == [("peak", TARGET, "2022-04-05", 31580)],
        "one more entry",
    )
    check(c1["example"]["lost"] == list(LOST), "lost reports")
    check(arc.plan(left, 2, keep=3)[0]["can_restore_values"], "saving the third")
    dest.mkdir(exist_ok=False)
    exclusive(dest / "observed.json", a)
    exclusive(dest / "alternate.json", b)
    exclusive(dest / "alternate-releases.csv", change)
    exclusive(dest / "CREDIT.txt", (HERE / "CREDIT.txt").read_bytes())
    # Verify the outcome using the source observations, separately from issuing.
    peaks = [r for r in metered if r["settlementDate"] == "2022-04-09"]
    check(
        sorted(int(r["settlementPeriod"]) for r in peaks) == list(range(1, 49))
        and max(int(r["demand"]) for r in peaks) == 31714,
        "observed peak",
    )
    truth = arc.outcomes(observed)
    check(truth == {("peak", TARGET): 31714}, "truth")
    same = arc.compare(left, right, 1, truth)
    diff = arc.compare(left, right, 2, truth)
    witness = diff["witness"]
    check(
        same["same_gains"]
        and witness == dict(lost=LOST, first_total_gain=82, second_total_gain=-198),
        "signs",
    )
    for data, value in ((a, 82), (b, -198)):
        result = api.assess(data, sha(data), observed, LOST)
        check(
            result["gain"] == value
            and result["reference_loss"] == 216
            and result["default_gain"] == -198,
            "direct replay",
        )
    return dict(
        observed_pin=sha(a),
        alternate_pin=sha(b),
        peak=31714,
        prior_loss=216,
        missing=c1,
        one_loss=same,
        two_losses=diff,
    )


def stress_fixture():
    """All masks on small, irregular histories. Independent comparison by direct replay."""

    def small(pattern):
        def clock(d):
            return f"2024-01-{d:02}T01:00:00Z"

        tasks = []
        for t, (mask, pred) in enumerate(
            zip(((3, 1), (3, 2, 1), (2, 1), (1,), ()), pattern, strict=True)
        ):
            task = f"x{t}"
            opts = [(str(k), (pred + k) % 5) for k in mask]
            tasks.append(
                dict(
                    task=task,
                    use=task,
                    target=clock(5),
                    cutoff=clock(4),
                    options=opts,
                    reference=3,
                    terminal=4,
                )
            )
        archive = dict(
            scheduled=tasks,
            schema="ordered-forecasts/1",
            reached=[[clock(i), str(i)] for i in (1, 2, 3)],
        )
        data = stable(archive)
        return arc.load(data, sha(data))

    def brute(book, mask):
        total = 0
        for r in book["scheduled"]:
            y = truth[(r["task"], r["target"])]
            v = next((v for k, v in r["options"] if k not in mask), r["terminal"])
            total += abs(3 - y) - abs(v - y)
        return total

    left = small((0, 0, 0, 0, 0))
    truth = {(r["task"], r["target"]): i % 4 for i, r in enumerate(left["scheduled"])}
    scenarios = [v for size in range(4) for v in combinations("321", size)]
    equal = diff = 0
    for pattern in product(range(3), repeat=4):
        right = small((*pattern, 0))
        gain = {s: brute(left, s) - brute(right, s) for s in scenarios}
        for k in range(4):
            result = arc.compare(left, right, k, truth)
            other = next((s for s, v in gain.items() if len(s) <= k and v), None)
            check(result["same_gains"] == (other is None), "subset equivalence")
            if other is not None:
                w = result["witness"]["lost"]
                check(len(w) == len(other) and gain[w] != 0, "smallest witness")
                diff += 1
            else:
                equal += 1

    # A missing value may have no effect on aggregate gain, including by cancellation.
    def cancel(a, b):
        old = deepcopy(left)
        small_rows = []
        for i, pred in enumerate([a, b]):
            r = deepcopy(left["scheduled"][1])
            r.update(task="z" + str(i), use="z" + str(i))
            r["options"][-1][-1] = pred
            small_rows.append(r)
        old["scheduled"] = small_rows
        raw = stable(old)
        return arc.load(raw, sha(raw))

    one, two = cancel(0, 4), cancel(1, 3)
    ys = {(r["task"], r["target"]): 0 for r in one["scheduled"]}
    check(
        not arc.plan(one, 2)[0]["can_restore_values"]
        and arc.compare(one, two, 2, ys)["same_gains"],
        "cancellation",
    )

    def reject(f):
        try:
            f()
        except ValueError:
            return 1
        raise ValueError("required rejection")

    n = reject(lambda: arc.load(stable(left), "wrong")) + reject(
        lambda: arc.compare(left, left, -1, truth)
    )
    n += reject(lambda: arc.plan(left, 4)) + reject(
        lambda: arc.compare(left, left, 2, {})
    )
    alt = deepcopy(left)
    alt["scheduled"][0]["reference"] = 0
    n += reject(lambda: arc.compare(left, alt, 1, truth))
    late = deepcopy(left)
    late["reached"][-1][0] = "2024-01-05T00:00:00Z"
    n += reject(lambda: arc.load(stable(late), sha(stable(late))))
    return dict(
        comparisons=equal + diff,
        equal=equal,
        different=diff,
        negative_controls=n,
        cancellation=True,
    )


def large(api, folder):
    cal, offers, raw = [
        (folder / (f + ".csv")).read_bytes() for f in ("calendar", "releases", "truth")
    ]
    for data, k in ((cal, "calendar"), (offers, "releases"), (raw, "truth")):
        lines = data.splitlines(keepends=True)
        lookup = set(lines)
        check(
            all(
                line in lookup
                for line in (HERE / ("april-" + k + ".csv"))
                .read_bytes()
                .splitlines(keepends=True)
            ),
            "subset " + k,
        )
    full = api.jsonbytes(api.seal(cal, offers))
    check(full == (folder / "ledger.json").read_bytes(), "adapter replay")
    book = arc.load(full, sha(full))
    all_budget = len(book["reached"])
    check(all_budget == 1461, "budget")
    dense = arc.plan(book, all_budget)[0]
    # Sparse schedule is the stated subset of the dense schedule. IDs end with the lead.
    sparse = b"".join(
        line
        for line in cal.splitlines(keepends=True)
        if line.startswith(b"use,")
        or line.split(b",", 1)[0].rsplit(b"-", 1)[-1] in (b"2", b"7", b"13")
    )
    before = api.jsonbytes(api.seal(sparse, offers))
    sparse_book = arc.load(before, sha(before))
    compact, add = arc.plan(sparse_book, all_budget)
    pair, short = arc.plan(sparse_book, 2)
    check(
        (dense["uses"], dense["exposed_keys"], dense["additional_keys"])
        == (17532, 18992, 0),
        "dense union",
    )
    check(
        (
            compact["uses"],
            compact["saved_keys"],
            compact["exposed_keys"],
            len(add),
            len(short),
        )
        == (4383, 8763, 18967, 10204, 2918),
        "sparse union",
    )
    check(
        ("peak", TARGET, "2022-04-05", 31580) in set(short) and set(short) <= set(add),
        "repair",
    )
    check(arc.plan(sparse_book, 1)[0]["can_restore_values"], "first two suffice")
    change = offers.replace(DEMO, DEMO.replace(b"31580", b"31300"))
    other = api.jsonbytes(api.seal(sparse, change))
    alt = arc.load(other, sha(other))
    ys = arc.outcomes(raw)
    comp = arc.compare(sparse_book, alt, 2, ys)
    w = comp["witness"]
    check(
        w["lost"] == LOST and w["first_total_gain"] - w["second_total_gain"] == 280,
        "two losses, sparse",
    )
    check(arc.compare(sparse_book, alt, 1, ys)["same_gains"], "singles")
    # Recover the actual April 5 entry on the dense roster, from a different cutoff.
    records2 = {
        (r["task"], r["target"], k): v
        for r in book["scheduled"]
        for k, v in r["options"][:2]
    }
    check(all(records2[t, g, i] == v for t, g, i, v in add), "all lost dense joins")
    return dict(dense=dense, sparse=compact, sparse_two=pair, sparse_comparison=comp)


def run(kit, output, adapter=None):
    # The parent driver verifies this immutable directory before the import.
    sys.path.insert(0, str(kit))
    import lossbook as api

    import try_archive as simple
    import deletion

    for name in ("lossbook.py", "outages.py", "expected.json"):
        check(
            (HERE / name).read_bytes() == (kit / name).read_bytes(),
            "public example " + name,
        )
    grouped = deletion.compare(kit)
    check(stable(grouped) == (HERE / "deletion.json").read_bytes(), "grouped removal")
    audit = json.loads((HERE / "worked.json").read_bytes())
    check(
        stable(simple.single(False)) == stable(audit["single"]), "single decision check"
    )
    if adapter is not None:
        check(
            stable(simple.full(adapter.parent.parent)) == stable(audit["sparse"]),
            "complete calendar minima",
        )
    answer = dict(
        april=check_pair(api, output, kit), fixtures=stress_fixture(), envelopes=audit
    )
    if adapter is not None:
        answer["projection"] = large(api, adapter)
    answer["deletion"] = grouped
    if adapter is not None:
        import deletion_sql

        answer["sql"] = deletion_sql.run(adapter.parent.parent, grouped)
    exclusive(output / "trace.json", stable(answer))
    return answer
