"""Use the fixed Kp calendar with the development API. This is a diagnostic.

It compares the three-candidate development ridge workflow on a common test
grid. It does not replace the development leaderboard or implement serving
with older bulletins. Use experiments/choice/entrant.py for that.
"""

from dataclasses import replace
from pathlib import Path
import argparse
import csv
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "experiments/choice/src"))
from common import np, need
from inputs import view, historical_labels, evaluation_labels
from spacewx import load_split
from spacewx.development import Split
from spacewx.selection import ridge, select, values


def subset(part, periods, change_training):
    joined = {}
    for p in periods:
        d = view("fixed", p)
        y = (historical_labels(d) >= 15) if d.stop else None
        for j, t in enumerate(d.issue):
            i = j % len(d.target)
            key = (t, d.target[i], 24 * (1 + j // len(d.target)))
            kp = np.nan if d.ids[j, 0] < 0 else round(d.x[j, 0, 1] * 3)
            need(key not in joined, "duplicate")
            joined[key] = (d.native[j], kp, None if y is None else int(y[i]))
    ids = []
    rows = []
    for idx, (issue, target, x) in enumerate(zip(part.issue, part.target, part.x)):
        k = (issue, target, int(x[2]))
        if k not in joined:
            continue
        native, kp, label = joined.pop(k)
        need(x[0] == native, "upstream probability")
        need(
            (part.y is None and label is None)
            or (label is not None and part.y[idx] == label),
            "label",
        )
        if not change_training and periods != ["train"]:
            need(
                kp == x[1] or np.isnan(kp) and np.isnan(x[1]),
                "different validation/test input",
            )
        ids.append(idx)
        rows.append([native, kp if change_training else x[1], x[2]])
    need(not joined, "missing fixed dates")
    return replace(
        part,
        x=np.asarray(rows),
        issue=part.issue[ids],
        target=part.target[ids],
        group=part.group[ids],
        y=part.y[ids] if part.y is not None else None,
        weight=np.full(len(ids), 1 / len(ids)) if part.y is not None else None,
    )


def load_matched(original=None):
    """Same Partition / Split interface. Kp in thirds. Each lead and target has one row."""
    a = original if original is not None else load_split("KP")
    b = Split(
        "KP",
        "matched",
        subset(a.train, ["train"], True),
        subset(a.val, ["valid24"], False),
        subset(a.test, ["year25", "year26"], False),
        {"train_unpaired": 8, "test_unpaired": 16},
        "Both leads required. February 1 freeze before historical training and validation use. Test labels withheld.",
    )
    for x, n in zip((b.train, b.val, b.test), (2904, 2656, 4824)):
        need(
            len(x) == 2 * n
            and set(x.target[x.x[:, 2] == 24]) == set(x.target[x.x[:, 2] == 48]),
            "pairing",
        )
    return b


def audit():
    a = load_split("KP")
    fixed = load_matched(a)
    trimmed = subset(a.train, ["train"], False)
    need(
        np.count_nonzero(
            np.isfinite(trimmed.x[:, 1]) != np.isfinite(fixed.train.x[:, 1])
        )
        == 8,
        "availability",
    )
    menu = {f"ridge_{s}": lambda tr, s=s: ridge(tr, s, True) for s in (0.001, 0.1, 1.0)}
    forecasts = []
    # Do not read test labels until every validation selection and prediction is made.
    for label, train in [
        ("development", a.train),
        ("dates_only", trimmed),
        ("dates_and_lock", fixed.train),
    ]:
        pick, model, metric = select("KP", train, fixed.val, menu)
        forecasts.append(
            (label, len(train), pick, metric[pick], values("KP", model, fixed.test))
        )
    y = (evaluation_labels(fixed.test.target) >= 15).astype(float)
    for label, n, pick, score, p in forecasts:
        for year in ("2025", "2026"):
            rows = np.char.startswith(fixed.test.target, year)
            baseline = forecasts[0][-1][rows]
            loss = (p[rows] - y[rows]) ** 2
            diff = loss - (baseline - y[rows]) ** 2
            yield dict(
                training=label,
                train=n,
                chosen=pick,
                validation_x1000=f"{1000 * score:.9f}",
                test=year,
                calls=int(rows.sum()),
                brier_x1000=f"{1000 * loss.mean():.9f}",
                vs_development=f"{1000 * diff.mean():.9f}",
                max_probability_difference=f"{np.abs(p[rows] - baseline).max():.9f}",
            )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out", type=Path)
    args = p.parse_args()
    rows = list(audit())
    dest = args.out.open("x", encoding="utf8", newline="") if args.out else sys.stdout
    try:
        out = csv.DictWriter(dest, fieldnames=list(rows[0]), lineterminator="\n")
        out.writeheader()
        out.writerows(rows)
    finally:
        if args.out:
            dest.close()
