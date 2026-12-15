"""Recompute D2 validation choices and future costs from the locked annual loss cube.
Use the Python standard library. The two decoders below accept only these two known
NumPy headers. No pickle, expression evaluation or installed numerical code.
"""

from collections import Counter, defaultdict
from hashlib import sha256
from io import BytesIO
from math import sqrt, fsum
from struct import iter_unpack
from zipfile import ZipFile
import json

CUBE = "9cfa37217bfc465587d7bf791dd11b7934c809d18d2366f7f6f0ad2e6144862a"
KEYS = ("old", "new", "target", "menu", "year")
TARGETS = ("Dst", "Kp", "entry", "occupancy")


def need(valid, message):
    if not valid:
        raise ValueError(message)


def close(actual, stored):
    need(abs(actual - float(stored)) < 1.1e-9, (actual, stored))


def numeric(source, key, size, shape):
    payload = source.read(key + ".npy")
    spec = "{'descr': '<%s', 'fortran_order': False, 'shape': %s, }" % (size, shape)
    need(
        payload[:10] == b"\x93NUMPY\x01\x00v\x00" and payload[10:128].decode().strip() == spec,
        "Cube header",
    )
    return [x for (x,) in iter_unpack("<q" if size == "i8" else "<d", payload[128:])]


def audit(archive, table):
    with ZipFile(archive) as dist:
        raw = dist.read("data/losses.npz")
        axes = json.loads(dist.read("data/axes.json"))["axes"]
        trace = json.loads(dist.read("data/clocks.json"))
    need(sha256(raw).hexdigest() == CUBE, "Cube identity")
    with ZipFile(BytesIO(raw)) as cube:
        n = numeric(cube, "subset_n", "i8", (52, 11))
        loss = numeric(cube, "subset_sq", "f8", (52, 11, 6, 13, 4))
    need(len(n) == 572 and len(loss) == 52 * 11 * 6 * 13 * 4, "Cube size")
    need(axes["year"] == list(range(1975, 2027)) and tuple(axes["target"]) == TARGETS, "Axis")
    need(axes["subset"][:8] == [f"{i:03b}" for i in range(8)], "Mask order")
    methods = axes["estimator"][:3]
    need(methods == ["tree", "linear", "attention"], "Method order")
    all_cells = [(yr, mask) for yr in axes["year"] for mask in range(8)]

    def cell(yr, mask):
        return 11 * (yr - 1975) + mask

    def size(rows):
        return sum(n[cell(y, m)] for y, m in rows)

    def value(item, model, view, task):
        block = cell(*item)
        col = (block * 6 + methods.index(model)) * 13 + axes["view"].index(view)
        return loss[col * 4 + TARGETS.index(task)]

    for yr in axes["year"]:
        obj = trace[str(yr)]
        need(
            obj["train_release"] < obj["cut"] == f"{yr - 1}-12-05T00:00:00Z"
            and obj["cut"] < obj["first_issue"] < obj["first_v"],
            "Temporal boundary",
        )
        need(size((yr, m) for m in range(8)) == int(obj["n_test"]), "Annual denominator")

    coverage = []
    full = [(y, m) for y, m in all_cells if y <= 2025]

    def diff(rows, goal):
        return fsum(
            value(row, "tree", "h48_24D", goal) - value(row, "tree", "h48_24W", goal)
            for row in rows
        )

    for records in (
        full,
        [(y, m) for y, m in full if m % 4 == 3],
        [(y, m) for y, m in full if m % 4 != 3],
    ):
        coverage.append(
            [size(records)]
            + [round(1000 * diff(records, g) / size(records), 3) for g in TARGETS[2:]]
        )
    early = [(y, m) for y, m in full if y < 1997]
    fraction = diff(early, "occupancy") / diff(full, "occupancy")
    cover = {str(yr): size((yr, i) for i in range(8)) for yr in axes["year"]}
    issued = {}
    switches = defaultdict(list)
    totals = defaultdict(list)
    for r in table("choices/d2"):
        year = int(r["year"])
        need(int(r["first"]) == year - 6 and int(r["last"]) == year - 2, "Validation years")
        need(f"{year - 2}-12-31" < trace[r["year"]]["cut"], "Release boundary")
        selector = r["selector"]
        slots = [] if selector == "scheduled" else [r["old"]]
        if selector == "complete":
            slots.append(r["new"])
        masks = [
            i
            for i, s in enumerate(axes["subset"][:8])
            if all(s[{"72": 0, "48": 1, "24": 2}[t]] == "1" for t in slots)
        ]
        rows = [(y, m) for y in range(year - 6, year - 1) for m in masks]
        need(size(rows) == int(r["validation_keys"]), "Validation coverage")
        options = [
            (model, label)
            for model in methods
            if r["menu"] in ("all", model)
            for label in ("D", "W")
        ]
        views = "h" + r["old"] + "_" + r["new"]
        costs = [
            fsum(value(row, model, views + label, r["target"]) for row in rows)
            for model, label in options
        ]
        pos = costs.index(min(costs))
        model, label = options[pos]
        choice = model + "_" + label
        need(choice == r["selected"] and abs(costs[pos] - float(r["best_sum"])) < 1e-5, "Selection")
        key = tuple(r[k] for k in KEYS) + (selector,)
        need(key not in issued, "Duplicate choice")
        issued[key] = choice

    # Join to the selected year only after the whole validation pass.
    need(len(issued) == 6624, "D2 choice roster")
    for r in table("d2-years"):
        key = tuple(r[k] for k in KEYS)
        goal, year = r["target"], int(r["year"])
        count = cover[str(year)]
        need(count == int(r["keys"]), "Keys")
        for label in ("complete", "scheduled", "older"):
            selected = issued.pop(key + (label,))
            need(selected == r["pick_" + label], "Replaced decision")
            model, update = selected.split("_")
            view = "h" + r["old"] + "_" + r["new"] + update
            s = fsum(value((year, m), model, view, goal) for m in range(8))
            annual = sqrt(s / count) if goal in TARGETS[:2] else s / count
            close(annual, r[label])
            close(annual, r[selected])
            if key[0:2] == ("48", "24") and key[3] == "all" and year < 2026:
                totals[goal, label].append((s, count))
        if key[0:2] == ("48", "24") and key[3] == "all" and year < 2026:
            a, b = (r["pick_" + k].split("_") for k in ("scheduled", "complete"))
            change = ["same", "model", "input", "both"][(a[0] != b[0]) + 2 * (a[1] != b[1])]
            switches[goal].append((year, change, float(r["scheduled"]) - float(r["complete"])))
    need(not issued, "Missing deployment year")
    result = {}
    for goal in TARGETS:
        costs = []
        for label in ("scheduled", "complete"):
            sums, counts = zip(*totals[goal, label])
            need(len(sums) == 45 and sum(counts) == 130408, "Test panel")
            mean = fsum(sums) / sum(counts)
            costs.append(sqrt(mean) if goal in TARGETS[:2] else mean)
        ys = sorted(switches[goal])
        typ = Counter(c for yr, c, x in ys)
        changed = [typ[c] for c in ("model", "input", "both")]
        result[goal] = dict(
            types=changed,
            different=sum(changed),
            lower=sum(x < 0 for y, c, x in ys),
            higher=sum(x > 0 for y, c, x in ys),
            after=sum(c != "same" for y, c, x in ys if y > 1996),
            costs=[round(k, 9) for k in costs],
            cost=round(costs[0] - costs[1], 9),
        )
    return dict(coverage=coverage, early_percent=round(100 * fraction, 3), future=result)
