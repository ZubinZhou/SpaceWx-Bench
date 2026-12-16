"""Evaluate the sealed quarterly choices, including costs on identical loss sets."""

from collections import defaultdict
from fractions import Fraction
from itertools import product
from records import HERE, GATES, RATES, check, parse, manifest, load, write, rounded
from ledger import actual, boards, frame
from outages import solve
from choose import CRITERIA, periods

FIXED = tuple("fixed" + str(r) for r in GATES)


def policies(record):
    return {
        **{c: int(record[c]) for c in CRITERIA},
        **dict(zip(FIXED, GATES, strict=True)),
    }


def worst_pairs(board, control):
    c = board.permanent - control.permanent
    return solve(c, trace=True), solve(-c, trace=True)


def fmt(n):
    return format(float(n), ".8f")


def text(k):
    return "/".join(str(v) for v in k)


def quarter(q, uses, decisions):
    choices = boards(uses)
    ids = choices[0].ids
    results = {}
    for key, b in choices.items():
        inst = b.instant()
        worst = b.robust(trace=True)
        results[key] = dict(T=inst, P=worst)
    curves = {}
    checks = set()
    output = []
    examples = []
    for rate in RATES:
        menu = policies(decisions[q, rate])
        ordinary = menu["ordinary"]
        k = len(ids) * rate // 100
        for label, rule in menu.items():
            board = choices[rule]
            control = choices[ordinary]
            if (rule, ordinary) not in curves:
                curves[rule, ordinary] = worst_pairs(board, control)
            more, less = curves[rule, ordinary]
            d = board.nominal - control.nominal
            high = d + more.damage[k]
            low = d - less.damage[k]
            env = results[rule]["P"]
            ids_high = tuple(ids[i] for i in more.witness(k))
            ids_low = tuple(ids[i] for i in less.witness(k))
            ids_rule = tuple(ids[i] for i in env.witness(k))
            if (rule, ordinary, k) not in checks:
                checks.add((rule, ordinary, k))
                for expected, lost in ((high, ids_high), (low, ids_low)):
                    check(
                        len(lost) <= k
                        and actual(uses, set(lost), rule)
                        - actual(uses, set(lost), ordinary)
                        == expected,
                        "paired quarter witness",
                    )
                check(
                    len(ids_rule) <= k
                    and actual(uses, set(ids_rule), rule) == env.damage[k] - board.gain,
                    "quarter witness",
                )
                examples.append(
                    dict(
                        quarter=q,
                        rule=rule,
                        ordinary=ordinary,
                        k=k,
                        maximum=text(ids_rule),
                        paired_low=text(ids_low),
                        paired_high=text(ids_high),
                    )
                )
            new = board.nominal + env.damage[k]
            ref = control.nominal + results[ordinary]["P"].damage[k]
            check(low <= new - ref <= high, "common and separate extrema")
            n, den = board.expectation(rate)
            output.append(
                dict(
                    quarter=q,
                    percent=rate,
                    k=k,
                    batches=len(ids),
                    uses=board.count,
                    selection=label,
                    rule=rule,
                    ordinary=ordinary,
                    nominal2=board.nominal,
                    T2=board.nominal + results[rule]["T"][k],
                    P2=new,
                    iid_num2=n,
                    iid_den=den,
                    iid_mw=fmt(Fraction(n, 2 * board.count * den)),
                    delta_P2=new - ref,
                    paired_low2=low,
                    paired_high2=high,
                )
            )
    return output, examples


def remove(records, key):
    vals = []
    for k in sorted(set(key(v["quarter"]) for v in records)):
        sample = [v for v in records if key(v["quarter"]) != k]
        vals.append(
            Fraction(
                sum(r["delta_P2"] for r in sample), 2 * sum(r["uses"] for r in sample)
            )
        )
    return [
        fmt(min(vals)),
        fmt(max(vals)),
        sum(v < 0 for v in vals),
        sum(v == 0 for v in vals),
        sum(v > 0 for v in vals),
    ]


def pooled(all_rows):
    grouped = defaultdict(list)
    for row in all_rows:
        grouped[row["percent"], row["selection"]].append(row)
    for (rate, c), v in grouped.items():
        check(len(v) == 12, "quarter count")
        n = sum(r["uses"] for r in v)

        def total(key, v=v, n=n):
            return rounded(sum(r[key] for r in v), 2 * n)

        iid = sum(Fraction(r["iid_num2"], r["iid_den"]) for r in v)
        yield dict(
            percent=rate,
            selection=c,
            uses=n,
            budget=sum(r["k"] for r in v),
            changed=sum(r["rule"] != r["ordinary"] for r in v),
            nominal=total("nominal2"),
            T=total("T2"),
            P=total("P2"),
            iid=fmt(iid / (2 * n)),
            delta_P=total("delta_P2"),
            paired_min=total("paired_low2"),
            paired_max=total("paired_high2"),
        )


def stability(all_rows):
    panel = [
        [r for r in all_rows if r["percent"] == p and r["selection"] == "P"]
        for p in RATES
    ]
    totals = [sum(r["delta_P2"] for r in v) for v in panel]
    n = sum(r["uses"] for r in panel[0])
    check(
        all(sum(r["uses"] for r in v) == n and len(v) == 12 for v in panel),
        "sensitivity roster",
    )
    # Standardize contributions with a common denominator 2*n*n.
    residuals = [
        [n * r["delta_P2"] - s * r["uses"] for r in v]
        for s, v in zip(totals, panel, strict=True)
    ]
    check(all(sum(v) == 0 for v in residuals), "center")
    maxima = sorted(
        max(
            abs(sum(a * b for a, b in zip(pattern, values, strict=True)))
            for values in residuals
        )
        for pattern in product((-1, 1), repeat=12)
    )
    rad = Fraction(maxima[(95 * len(maxima) + 99) // 100 - 1], 2 * n * n)
    for p, t, v in zip(RATES, totals, panel, strict=True):
        diff = Fraction(t, 2 * n)
        stamps = {}
        for key, fun in [("year", lambda x: x[:4]), ("quarter", lambda x: x)]:
            stamps.update(
                {
                    key + "_" + label: c
                    for label, c in zip(
                        ("low", "high", "lower", "same", "higher"),
                        remove(v, fun),
                        strict=True,
                    )
                }
            )
        yield dict(
            percent=p,
            change=fmt(diff),
            radius=fmt(rad),
            low=fmt(diff - rad),
            high=fmt(diff + rad),
            **stamps,
        )


def run(rows, y, choices, root):
    check(manifest(choices) == load(HERE / "choices.json")["outputs"], "selector seal")
    selections = {
        (r["quarter"], int(r["percent"])): r
        for r in parse((choices / "choices.csv").read_bytes())
    }
    records = []
    witnesses = []
    for q, a, b in periods():
        scores, examples = quarter(q, frame(rows, y, a, b), selections)
        records.extend(scores)
        witnesses.extend(examples)
    write(root / "quarters.csv", records)
    write(root / "quarter_sets.csv", witnesses)
    write(root / "selection.csv", pooled(records))
    write(root / "sensitivity.csv", stability(records))
