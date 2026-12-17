"""Conservative inputs for new experiments on the pinned D4, D5 and KP tables."""
import argparse
from dataclasses import replace
from pathlib import Path
import sys
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from spacewx import load_dataset
from spacewx.core import check, read
from spacewx.selection import develop

LATE = ("2023-05-27T00:30:00Z", "2023-05-27T12:30:00Z")
COUNTS = {"D4": (48, 80), "D5": (6, 10), "KP": (15, 15)}


def controlled_split(task, *, clock_feature=False, screen=True):
    """Keep the scoring calendar. Screen the training inputs and isolate clock metadata."""
    task = task.upper()
    check(task in COUNTS, "Choose D4, D5 or KP")
    s = load_dataset(task).split()
    tr = s.train
    drop = np.zeros_like(tr.x, dtype=bool)
    if task == "KP":
        lookup = {(r["issue_utc"], r["target_utc"]): r["slot_utc"] for r in read(task, "train")}
        check(tr.columns[1] == "kp_thirds", "Bulletin column")
        for i, (issue, target) in enumerate(zip(tr.issue, tr.target)):
            drop[i, 1] = lookup[issue, target] in LATE
    else:
        check(tr.columns[-1] == "modified_5", "Clock column")
        # The four cycles start 47.5 h before the UTC target day and are 12 h apart.
        days = np.array([u[:10] for u in tr.target], dtype="datetime64[D]").astype("datetime64[m]")
        slots = days[:, None] + (-2850 + np.arange(4) * 720).astype("timedelta64[m]")
        drop[:, :4] = np.isin(slots, np.array([s[:16] for s in LATE], dtype="datetime64[m]"))
    drop &= tr.mask
    rows, cells = int(drop.any(1).sum()), int(drop.sum())
    check((rows, cells) == COUNTS[task], "Archive mismatch, re-audit the bulletin keys")

    def transform(part):
        x = part.x.copy()
        if part is tr and screen:
            x[drop] = np.nan
        if task != "KP" and not clock_feature:
            x[:, -1] = 0  # preserve shape, identical to the training control
        return replace(part, x=x)

    note = f" / training cells screened {cells if screen else 0}"
    if task != "KP":
        note += " / clock column " + ("visible" if clock_feature else "fixed at zero")
    return replace(s, train=transform(tr), val=transform(s.val), test=transform(s.test),
                   policy=s.policy + note)


class Controlled:
    def __init__(self, task, **options):
        self.task = task.upper()
        self.split = controlled_split(self.task, **options)

    def splits(self):
        yield self.split

    def evaluate(self, *args, **kwargs):
        return load_dataset(self.task).evaluate(*args, **kwargs)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("task", choices=list(COUNTS))
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--clock-feature", action="store_true")
    args = p.parse_args()
    ds = Controlled(args.task, clock_feature=args.clock_feature)
    print(ds.split.policy)
    ds.split.export(args.out / "split")
    print(develop(ds, args.out / "ridge")[0]["chosen"])
