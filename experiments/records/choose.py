"""Quarter-ahead selection. No scoring of the quarter being chosen."""

from datetime import date
from pathlib import Path
import argparse
from records import DAY, FIRST, GATES, RATES, HERE, credit, check, write, manifest, load
from ledger import boards, evidence, outcomes, frame

CRITERIA = ("ordinary", "month", "T", "P")


def periods():
    for y in range(2023, 2026):
        for q, m in enumerate((1, 4, 7, 10), 1):
            begin = date(y, m, 1)
            end = date(y + 1, 1, 1) if q == 4 else date(y, m + 3, 1)
            yield f"{y}Q{q}", begin, end


def choose(q, begin, train):
    end = begin - 21 * DAY
    check(
        min(r.day for r in train) == FIRST and max(r.day for r in train) == end,
        "validation end",
    )
    check(max(r.target for r in train) < begin, "target embargo")
    menu = boards(train)
    logs = []
    result = []
    n = len(menu[0].ids)
    for rule, board in menu.items():
        check(
            n == (end - FIRST).days + 1
            and (board.permanent[:, 0] == board.transient.sum(1)).all(),
            "validation singleton",
        )
        a = board.nominal
        curves = ([0] * (n + 1), board.month(), board.instant(), board.robust().damage)
        for rate in RATES:
            k = n * rate // 100
            logs.append(
                dict(
                    quarter=q,
                    start=FIRST,
                    end=end,
                    latest_target=max(r.target for r in train),
                    at=str(begin) + "T00:00:00Z",
                    batches=n,
                    scored=board.count,
                    percent=rate,
                    k=k,
                    rule=rule,
                    **{
                        label: a + curve[k]
                        for label, curve in zip(CRITERIA, curves, strict=True)
                    },
                )
            )
    for rate in RATES:
        eligible = [r for r in logs if r["percent"] == rate]
        check(tuple(r["rule"] for r in eligible) == GATES, "menu order")
        result.append(
            dict(
                quarter=q,
                percent=rate,
                **{c: min(eligible, key=lambda r, c=c: r[c])["rule"] for c in CRITERIA},
            )
        )
    return logs, result


def decide(issued, root):
    root.mkdir(exist_ok=False, parents=True)
    credit(root)
    rows, y = evidence(issued), outcomes()
    validations = []
    result = []
    for q, begin, _ in periods():
        end = begin - 20 * DAY
        train = frame(rows, y, FIRST, end, asof=str(begin) + "T00:00:00Z")
        logs, chosen = choose(q, begin, train)
        validations.extend(logs)
        result.extend(chosen)
    write(root / "training.csv", validations)
    write(root / "choices.csv", result)
    return manifest(root)


def sealed(issued, root):
    a = decide(issued, root)
    check(a == load(HERE / "choices.json")["outputs"], "model choices")
    return a


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("issued", type=Path)
    p.add_argument("out", type=Path)
    a = p.parse_args()
    print(sealed(a.issued, a.out))
