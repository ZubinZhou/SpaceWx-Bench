"""Boundary tests for the unmodified ordered-forecast adapter. Synthetic, no fitted model."""

from hashlib import sha256
from itertools import combinations
from pathlib import Path
import sys


def check(ok, msg):
    if not ok:
        raise ValueError(msg)


def adapter():
    path = Path(__file__).resolve().parent / "scorer"
    for key, pin in {
        "lossbook": "509122337af4dfc4a60989d69691c067387ed362fd7d53f379cb218e546a262f",
        "outages": "467333ed2e36585e80e4b971c20c9fe838a893c5b46ab9b589eaa4e4e64db5c2",
    }.items():
        f = path / (key + ".py")
        check(sha256(f.read_bytes()).hexdigest() == pin, "unrecognized scorer")
        if key in sys.modules:
            check(Path(sys.modules[key].__file__).resolve() == f, "module collision")
    sys.path.insert(0, str(path))
    import lossbook

    return lossbook


def trial(api, n, interleaved, constant=False):
    def day(d):
        return f"2000-01-{d:02d}T12:00:00Z"

    names = ["A", "B"]
    rows = ["use,task,cutoff,target,reference,reference_at,reserve,reserve_at"]
    offers = ["release,issued,at_risk,task,target,forecast"]
    keyed = {t: [] for t in names}
    for t in names:
        rows.append(f"{t},{t},{day(18)},{day(19)},3,{day(1)},4,{day(1)}")
    for j in range(1, n + 1):
        t = names[j % 2 if interleaved else int(j > 5)]
        value = 4 if constant else j % 4
        keyed[t].append((f"r{j}", value))
        offers.append(f"r{j},{day(j)},1,{t},{day(19)},{value}")

    def encode(lines):
        return ("\n".join(lines) + "\n").encode()

    issue = api.jsonbytes(api.seal(encode(rows), encode(offers)))
    pin = sha256(issue).hexdigest()
    # Verification comes after sealing the candidate order.
    truth = encode(
        ["task,target,verified,actual", *[f"{t},{day(19)},{day(19)},0" for t in names]]
    )

    def direct(lost):
        return 6 - sum(
            next((v for k, v in reversed(values) if k not in lost), 4)
            for values in keyed.values()
        )

    ids = [f"r{j}" for j in range(1, n + 1)]
    minima = []
    total = 0
    for k in range(3):
        cur = min(minima) if minima else 6
        for lost in combinations(ids, k):
            expected = direct(lost)
            actual = api.assess(issue, pin, truth, lost=lost)
            check(
                actual["gain"] == expected and actual["scored_release_roster"] == n,
                "named replay",
            )
            cur = min(cur, expected)
            total += 1
        minima.append(cur)
    try:
        actual = api.assess(issue, pin, truth, budget=2)
    except ValueError as er:
        if not (
            interleaved
            and n == 15
            and not constant
            and str(er) == "non-contiguous history"
        ):
            raise
        engine = "refused non-contiguous history"
    else:
        engine = actual["engine"]
        check(engine == ("subsets" if n <= 14 else "interval"), "solver selection")
        check(actual["worst_gains"] == minima, "two-loss envelope")
        check(
            not (interleaved and n == 15 and not constant),
            "missed non-contiguous history",
        )
    return dict(
        exposed=n,
        interleaved=interleaved,
        constant=constant,
        named_replays=total,
        answer=engine,
        direct_minima_through_two=minima,
    )


def run(full=False):
    api = adapter()
    a = [trial(api, 14, True), trial(api, 15, True)]
    if full:
        a.extend([trial(api, 15, False), trial(api, 15, True, True)])
    return a


if __name__ == "__main__":
    import argparse
    import json

    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument(
        "--full", action="store_true", help="also check the NumPy interval solver"
    )
    print(json.dumps(run(p.parse_args().full), indent=2))
