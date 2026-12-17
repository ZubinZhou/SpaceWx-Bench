"""Which files occur together on lists changing the strict winner?

Keep a witness packing (disjoint lists, a lower bound) and a minimum cover
(files intersecting every switching list). These use hindsight.
"""

import argparse
import subprocess
from pathlib import Path

from common import HERE, need, np, read, save, write
from compile_scores import compiled, store
from metrics import outcomes, panel, runs, scores
from seventh import add


def bits(mask):
    while mask:
        b = mask & -mask
        yield b.bit_length() - 1
        mask ^= b


def unpack(row):
    a, n, b, m = map(int, row[:4])
    return tuple(range(a, a + n)) + tuple(range(b, b + m))


def covering(files, mat):
    mat = mat[np.argsort(mat[:, 1] + mat[:, 3], kind="stable")]
    start, length, second, width = mat.T[:4]
    weights = {}
    counts = []
    intersection = []
    for i in range(files):
        hit = ((i >= start) & (i < start + length)) | ((i >= second) & (i < second + width))
        n = int(hit.sum())
        counts.append(n)
        if n:
            weights[i] = int.from_bytes(np.packbits(hit, bitorder="little").tobytes(), "little")
        if n == len(mat):
            intersection.append(i)
    full = (1 << len(mat)) - 1

    def packing(remaining, limit):
        ids = []
        while remaining and len(ids) <= limit:
            first = (remaining & -remaining).bit_length() - 1
            ids.append(first)
            for j in unpack(mat[first]):
                remaining &= ~weights[j]
        return ids

    # Greedy incumbent, then branching on an uncovered list. A complete cover
    # has to contain at least one of its files. Skip dominated branches.
    current = []
    u = full
    while u:
        f = max(weights, key=lambda i: (weights[i] & u).bit_count())
        current.append(f)
        u &= ~weights[f]
    initial = packing(full, len(current))
    steps = 0

    def solve(left, budget):
        nonlocal steps
        if not left:
            return []
        steps += 1
        need(steps <= 200000, "branch limit")
        pack = packing(left, budget)
        if len(pack) > budget:
            return None
        row = unpack(mat[pack[0]])
        cand = sorted(row, key=lambda k: -(weights[k] & left).bit_count())
        done = []
        for j in cand:
            rest = left & ~weights[j]
            if any(old & rest == old for old in done):
                continue
            v = solve(rest, budget - 1)
            if v is not None:
                return [j] + v
            done.append(rest)
        return None

    for cost in range(len(initial), len(current)):
        alt = solve(full, cost)
        if alt is not None:
            current = alt
            break
    remaining = full
    for i in current:
        remaining &= ~weights[i]
    need(not remaining, "not a cover")
    packed = [unpack(mat[i]) for i in initial]
    need(sum(map(len, packed)) == len(set(j for row in packed for j in row)), "not disjoint")
    return counts, intersection, sorted(current), packed, steps


def panel_rows(a, name, seventh):
    d = outcomes(panel(a.bank, name))
    if seventh:
        add(d)
    z = compiled(d)
    tag = name + "-" + str(d.m)
    inp = a.out / "raw" / (tag + ".bin")
    raw = a.out / "raw" / (tag + "-switch.bin")
    store(z, d, inp)
    subprocess.run([a.exe.resolve(), inp, raw], check=True)
    data = np.fromfile(raw, dtype="<i8").reshape(-1, 6)
    front = read(a.roster / "seventh.csv" if seventh else a.front / "front.csv")
    expected = [
        r
        for r in front
        if r["panel"] == name
        and int(r["roster"]) == d.m
        and r["clock_rule"] == "strict"
        and r["score"] == "brier"
    ]
    old = d.models[int(np.argmin(z.base[0]))]
    need(len(expected) == d.m and all(r["tied"] == "0" for r in expected), "tie")
    for r in expected:
        if r["model"] == old:
            continue
        j = d.models.index(r["model"])
        need(int((data[:, 4] == j).sum()) == int(r["wins"]), "switch count")
    records = []
    ledger = []
    evidence = {}
    for delta in [0, 1, 10]:
        for model in ["all"] + d.models:
            keep = data[:, 5] > (d.den * delta) // 100
            if model != "all":
                keep &= data[:, 4] == d.models.index(model)
            arr = data[keep]
            if not len(arr):
                continue
            cnt, core, cover, pack, steps = covering(d.n, arr)
            key = f"{tag}-{model}-{delta}"
            entry = dict(
                panel=d.name, roster=d.m, old=old, winner=model, delta=delta / 100, lists=len(arr)
            )
            records.append(
                dict(
                    **entry,
                    common=len(core),
                    common_ids=" ".join(map(str, core)),
                    top_file=int(np.argmax(cnt)),
                    top_count=max(cnt),
                    cover=len(cover),
                    cover_ids=" ".join(map(str, cover)),
                    disjoint=len(pack),
                    steps=steps,
                )
            )
            for j, n in enumerate(cnt):
                if n:
                    ledger.append(dict(**entry, index=j, utc=d.slots[j], count=n))
            for idx in pack:
                b, den, _ = scores(d, idx)
                need(
                    runs(d, set(idx)) <= 2
                    and len(idx) <= d.cap
                    and sorted(b)[1] - min(b) > d.den * delta // 100,
                    "packing",
                )
                winner = d.models[b.argmin()]
                need(winner != old and model in ("all", winner), "wrong winner")
            evidence[key] = pack
            print(
                key,
                len(arr),
                "intersection",
                len(core),
                "cover",
                len(cover),
                "disjoint",
                len(pack),
                steps,
                flush=True,
            )
    return records, ledger, evidence


def main(a):
    (a.out / "raw").mkdir(parents=True)
    rows = []
    files = []
    audit = {}
    for name in [
        "fixed-year25",
        "fixed-year26",
        "fixed-year25-wmo",
        "fixed-year26-wmo",
        "rolling-later",
    ]:
        for extra in [False, True] if name in ["fixed-year25", "fixed-year26"] else [False]:
            records, ledger, evidence = panel_rows(a, name, extra)
            rows += records
            files += ledger
            audit.update(evidence)
    write(a.out / "concentration.csv", rows)
    write(a.out / "inclusion.csv", files)
    save(a.out / "disjoint.json", audit)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for k in ["bank", "exe", "out"]:
        p.add_argument(k, type=Path)
    p.add_argument("--front", type=Path, default=HERE / "results")
    p.add_argument("--roster", type=Path, default=HERE / "results")
    main(p.parse_args())
