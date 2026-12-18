"""Offline contract and toy-calendar regression tests. No network or compiler."""

import itertools, json, tempfile
from pathlib import Path
from tasks import unit, need, finish, load
from guarantees import solve
from interface import validate, prepare, example, report, replay


def reject(f, *args):
    try:
        f(*args)
    except ValueError:
        return
    raise AssertionError("accepted bad input")


def tiny():
    # One warning has a backup, another shares that backup at a different
    # lead. The final table includes an alert gained after both files vanish.
    units = [
        unit([0, 1], [[1, 0], [1, 1], [1, 0], [0, 0]], "first"),
        unit([1, 3], [[0, 1], [0, 0], [1, 1], [0, 1]], "second"),
        unit(
            [2, 3, 5],
            [[1, 1], [0, 0], [1, 0], [0, 1], [1, 0], [0, 0], [1, 1], [0, 1]],
            "third",
        ),
    ]

    def direct(ids):
        def score(u, j):
            row = sum(2**i for i, k in enumerate(u.keys) if k in ids)
            return int(u.v[row, j])

        return {
            n: (sum(score(u, j) for u in units), 0, set()) for j, n in enumerate("ab")
        }

    count = 0
    for cuts in [[], [1], [2, 4], [1, 2, 3, 4, 5]]:
        t = finish("KP", "toy", "ab", "abcdef", range(6), cuts, units, direct)
        for cap in range(7):
            t.cap = cap
            z = []
            for m in itertools.product([0, 1], repeat=t.n):
                if (
                    sum(m) > cap
                    or sum(
                        v and (not i or not m[i - 1] or i in cuts)
                        for i, v in enumerate(m)
                    )
                    > 2
                ):
                    continue
                ids = [i for i, v in enumerate(m) if v]
                r = direct(ids)
                z.append(r["a"][0] - r["b"][0])
            r = solve(t)[0]
            need((min(z), max(z)) == (r["low"], r["high"]), "exhaustive")
            count += 1
    print(count, "exhaustive calendar checks")


def contracts(task, root):
    data = root / "data"
    pred = root / "pred"
    ids = prepare(task, data)
    example(task, data, pred)
    a, b = [pred / (k + ".csv") for k in ("entry", "other")]
    for p in (a, b):
        validate(task, ids, p)
    bad = root / "bad.csv"
    rows = a.read_text().splitlines()
    key = rows[1].split(",")[0]
    for payload in (
        rows[:-1],
        rows + [rows[1]],
        ["id,p", "unknown,0"],
        ["id,p", key + ",NaN"],
        ["id,p", key + ",inf"],
        ["id,p", key + ",-0.1"],
        ["id,p", key + ",10001"],
        ["id,p", key + ",0,0"],
        ["ID,p"],
    ):
        if len(payload) == 2:
            payload = payload + rows[2:]
        bad.write_text("\n".join(payload) + "\n")
        reject(validate, task, ids, bad)
    if task != "D6":
        bad.write_text("id,p\n" + key + ",1.1\n" + "\n".join(rows[2:]) + "\n")
        reject(validate, task, ids, bad)
    cal = next(data.glob("files-*.csv"))
    cal.write_bytes(cal.read_bytes() + b"\n")
    reject(prepare, task, data, True)
    report(task, [a, b], root / "pass", quiet=True)
    replay(task, root / "pass", root / "verified")
    witness = root / "pass" / "witnesses.json"
    meta = json.loads(witness.read_bytes())
    next(iter(meta["periods"].values()))["low"]["indices"] = [-1]
    witness.write_text(json.dumps(meta))
    reject(replay, task, root / "pass", root / "rejected")
    # An identical entrant pair must tie for all admissible masks.
    for t in load[task]([a, a]):
        r = solve(t, ["entry", "other"])[0]
        need(r["low"] == r["high"] == 0, "identical inputs")
    print(task, "contract passed", len(ids), flush=True)


if __name__ == "__main__":
    tiny()
    with tempfile.TemporaryDirectory() as tmp:
        for task in load:
            contracts(task, Path(tmp) / task)
