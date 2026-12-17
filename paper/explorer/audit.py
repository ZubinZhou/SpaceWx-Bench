"""Check shortest shared losses directly from the embedded integer scores and alert flags.

The default uses only the Python standard library. It executes no page code and
does not use the page's saved cases, scores, boundaries or event definitions.
With --bank also check the six primary forecasts against the frozen NumPy files.
"""

import argparse
import csv
import gzip
import json
from collections import defaultdict
from datetime import datetime, timedelta
from hashlib import sha256
from itertools import combinations, groupby
from pathlib import Path

HERE = Path(__file__).resolve().parent
PAGE = (HERE if (HERE / "Choice.html").is_file() else HERE.parent) / "Choice.html"
DIGEST = "8c40d686034f4547b05e66e1d56c7c8b36c01ede5768e83583b4293a769fd8c7"
LEADS = (24, 48)
CLOCK = "%Y-%m-%dT%H:%M:%SZ"
ROSTERS = [tuple(range(6)) + ids for ids in [(), (6,), (7,), (8,), (6, 8)]]
EXPECTED = {
    "25": ([175, 535], [45, 45], (662, 218791), 3, [187, 1242]),
    "26": ([100, 101, 264, 265], [48, 21], (542, 146611, 290524, 432293), 1, [135, 837]),
}


def require(value, reason):
    if not value:
        raise ValueError(reason)


def load_inputs(page):
    text = page.read_text(encoding="utf8")
    chunk = text.partition("const bank=")[2].partition(";")[0]
    require(
        sha256(chunk.encode()).hexdigest() == DIGEST,
        "Use the matching Choice.html with the unchanged data block",
    )
    return json.loads(chunk)


def verify_bank(both, study):
    """Check row order, validation choice, cutoffs and each initial or reserve option."""
    import numpy as np

    with gzip.open(study / "data/targets.csv.gz", "rt", encoding="utf8") as data:
        truth = {r["target_utc"]: int(r["kp_thirds"]) for r in csv.DictReader(data)}
    with np.load(study / "bank/fixed-valid24.npz", allow_pickle=False) as v:
        val = v["p"][:, 0, :]
        y = np.array([truth[t] >= 15 for t in v["target"]])
        winner = v["models"][np.mean((val - y[:, None]) ** 2, axis=0).argmin()]
        require(winner == "linear", "Validation choice changed")
        thresholds = []
        for hours in LEADS:
            neg = val[(v["lead"] == hours) & ~y]
            thresholds.append([sorted(col, reverse=True)[len(col) // 20] for col in neg.T])

    for year, d in both.items():
        with np.load(study / "bank" / ("fixed-year" + year + ".npz"), allow_pickle=False) as stream:
            data = {
                k: stream[k] for k in ("p", "ids", "target", "issue", "slots", "lead", "models")
            }
        start = datetime.strptime(d["begin"], CLOCK)
        n = d["n"]
        dates = [(start + timedelta(hours=3 * i)).strftime(CLOCK) for i in range(n)]
        require(d["models"][:6] == data["models"].tolist(), "Roster")
        require(d["y"] == [truth[t] for t in dates], "Kp truth")
        require(
            data["target"].tolist() == dates + dates
            and data["lead"].tolist() == [24] * n + [48] * n,
            "Target grid",
        )
        require(thresholds == [r[:6] for r in d["threshold"]], "Validation thresholds")
        require(data["slots"].tolist() == d["slots"], "File slots")
        for j, rows in enumerate(d["options"]):
            ids = [int(x) for x in data["ids"][j] if x >= 0] + [-1]
            require([r[0] for r in rows] == ids, "Priority order")
            require(
                datetime.strptime(data["issue"][j], CLOCK) + timedelta(hours=LEADS[j // n])
                == datetime.strptime(dates[j % n], CLOCK),
                "Forecast horizon",
            )
            for a, r in enumerate(rows):
                for m, p in enumerate(data["p"][j, a, :]):
                    label = int(d["y"][j % n] >= 15)
                    score = round(1e10 * float(p - label) ** 2)
                    alert = int(p > thresholds[j // n][m])
                    require(
                        r[m + 1] == 2 * score + alert,
                        f"Incorrect option in {year}, row {j}, model {m}",
                    )


def windows(times, count):
    """Enumerate by actual UTC separation, including adjacent indices across a gap."""
    segment = defaultdict(list)
    for length in range(1, count + 1):
        for i in range(len(times) - length + 1):
            if all(
                times[j + 1] - times[j] == timedelta(hours=12) for j in range(i, i + length - 1)
            ):
                segment[length].append(tuple(range(i, i + length)))
    yield from segment[count]
    for left in range(1, count):
        for a in segment[left]:
            for b in segment[count - left]:
                if a[-1] < b[0] and times[b[0]] - times[a[-1]] != timedelta(hours=12):
                    yield a + b


def audit(year, d):
    expected, advances, totals, merged_count, burden = EXPECTED[year]
    start = datetime.strptime(d["begin"], CLOCK)
    n = d["n"]
    y = [kp >= 15 for kp in d["y"]]
    slots = [datetime.strptime(t, CLOCK) for t in d["slots"]]
    opts = d["options"]
    active = [r[0] for r in opts]
    impacts = defaultdict(list)
    for j, r in enumerate(active):
        if r[0] >= 0:
            impacts[r[0]].append(j)
    groups = []
    for positive, run in groupby(range(n), lambda i: y[i]):
        block = list(run)
        if positive and block[0] > 0 and block[-1] < n - 1:
            groups.append(block)

    def lead(j, first):
        return LEADS[j // n] - 3 * (j % n - first)

    def detections(flags):
        return {
            g[0]: max((lead(j, g[0]) for i in g for j in (i, i + n) if j in flags), default=None)
            for g in groups
        }

    def timely(events):
        return {k for k, hours in events.items() if hours is not None and hours >= 12}

    def false(flags):
        return {i for i in flags if not y[i % n]}

    def alarms(bins):
        return [sum(i - 1 not in bins for i in bins), 3 * len(bins)]

    # Entry zero is the file index. The low bit of each service field is
    # its alarm. The other bits store the integer squared error.
    codes = [sum(r[i + 1] // 2 for r in active) for i in range(9)]
    pairs = set()
    for roster in ROSTERS:
        for a, b in combinations(roster, 2):
            require(codes[a] != codes[b], "A tie on the intact grid")
            pairs.add((a, b) if codes[a] < codes[b] else (b, a))
    flags = {j for j, r in enumerate(active) if r[1] % 2}
    intact = detections(flags)
    hits = timely(intact)
    fneg = false(flags)
    merged = {i % n for i in fneg}
    require(alarms(merged) == burden, "Baseline false burden")

    # A lost event must lose all its existing timely decisions. A decision
    # cannot change if its initially selected file survives. If Base supplied
    # the decision in the first place, deleting files cannot remove it.
    check_at = defaultdict(list)
    for g in groups:
        if g[0] not in hits:
            continue
        necessary = {
            active[j][0] for i in g for j in (i, i + n) if j in flags and lead(j, g[0]) >= 12
        }
        if -1 not in necessary:
            check_at[min(necessary)].append(necessary)
    summary = dict(
        events=len(groups),
        intact=len(hits),
        false=burden,
        lead_specific_false=[sum(j // n == u for j in fneg) for u in (0, 1)],
        pairs=len(pairs),
        counts={},
    )
    for k, total_expected in enumerate(totals, start=1):
        total = possible = ordered = equal = merged_equal = 0
        proof = []
        for window in windows(slots, k):
            total += 1
            gone = set(window)
            if sum(s <= gone for i in window for s in check_at.get(i, ())) < 2:
                continue
            possible += 1
            now = flags.copy()
            after = codes.copy()
            for i in window:
                for j in impacts[i]:
                    row = next(r for r in opts[j] if r[0] not in gone)
                    if row[1] % 2:
                        now.add(j)
                    else:
                        now.discard(j)
                    for m in range(1, 10):
                        after[m - 1] += row[m] // 2 - active[j][m] // 2
            events = detections(now)
            final = timely(events)
            if len(hits) - len(final) < 2 or any(after[a] >= after[b] for a, b in pairs):
                continue
            ordered += 1
            current_false = false(now)
            bins = {j % n for j in current_false}
            if alarms(bins) != burden:
                continue
            equal += 1
            if bins != merged:
                continue
            merged_equal += 1
            if current_false != fneg:
                continue
            lost = sorted(hits - final)
            require(
                not final - hits and all(events[i] is None for i in lost),
                "Remaining alert or new detection",
            )
            proof.append(
                dict(
                    ids=list(window),
                    targets=[(start + timedelta(hours=3 * i)).strftime(CLOCK) for i in lost],
                    early_hours=[intact[i] for i in lost],
                    timely=len(final),
                )
            )
        summary["counts"][k] = dict(
            all=total,
            possible=possible,
            ordered=ordered,
            count_equal=equal,
            merged_equal=merged_equal,
            full=proof,
        )
        print(
            f"20{year} {k:6d} {total:9,d} {possible:9,d} {ordered:8,d} {equal:7,d} {merged_equal:7,d} {len(proof):8d}"
        )
        require(total == total_expected and len(proof) == int(k == len(totals)), "Wrong list count")
        if proof:
            require(merged_equal == equal == merged_count, "Merged counts")
            require(
                proof[0]["ids"] == expected and proof[0]["early_hours"] == advances,
                "Different shortest list",
            )
            print(
                f"     Missing {expected}. Timely detections fall from {len(hits)} to {proof[0]['timely']} of {len(groups)}."
            )
            for t, hours in zip(proof[0]["targets"], advances):
                print(f"     Event {t} lost {hours} h of warning.")
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--html", type=Path, default=PAGE, help="Path to a local copy of Choice.html"
    )
    parser.add_argument(
        "--bank",
        action="store_true",
        help="Also check the original six forecasts against the NumPy files in the checkout",
    )
    parser.add_argument("--out", type=Path, help="Optional new JSON file")
    args = parser.parse_args()
    both = load_inputs(args.html)
    if args.bank:
        study = PAGE.parent.parent / "experiments/choice"
        if not (study / "bank/fixed-valid24.npz").is_file():
            parser.error("--bank needs the matching full checkout. Omit it for the quick check.")
        verify_bank(both, study)
        print("Checked frozen forecasts and validation cutoffs for six services.")
    print("year  files     lists  possible  ordered   equal  merged  by lead")
    results = {year: audit(year, both[year]) for year in EXPECTED}
    if args.out:
        with args.out.open("x", encoding="utf8", newline="\n") as f:
            json.dump(results, f, indent=2)
    print("Both periods have exactly one shortest list. This check stops at that length.")


if __name__ == "__main__":
    main()
