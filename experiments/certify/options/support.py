"""Common replay helpers for the fixed option experiments."""

from pathlib import Path
import sys, os, csv, hashlib
from itertools import combinations
import numpy as np

base = Path(__file__).resolve().parent
cert = (
    base.parent
    if (base.parent / "tasks.py").is_file()
    else Path(os.environ["REP"]) / "experiments/certify"
)
sys.path.insert(0, str(cert / "shared"))
from audit import endpoints, scoring, player, objective, score, segments
from tasks import kp, unit, panel, BANK, entrant
from guarantees import check
from interface import prepare, validate

if not __debug__:
    raise RuntimeError("Use normal Python without -O")
assert (
    hashlib.sha256((base / "PLAN.md").read_bytes()).hexdigest()
    == (base / "FREEZE.txt").read_text().splitlines()[1].lower()
)


def read(f):
    with Path(f).open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def save(f, rows):
    rows = list(rows)
    with Path(f).open("x", encoding="utf8", newline="") as stream:
        wr = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator="\n")
        wr.writeheader()
        wr.writerows(rows)


def pairs(t, units, play, key, only=None, structured=False):
    z = score(play(()), key)
    choices = only or list(combinations(range(len(z)), 2))
    ab = np.array([(i, j) if z[i] >= z[j] else (j, i) for i, j in choices]).T
    rows = endpoints(t, key, units, ab, play, True)
    if structured:
        for r, v in zip(rows, segments(t, units, ab)):
            assert v <= r["low"]
            r["segment"] = int(v)
    return rows


def roster(models, rows, k):
    return " ".join(sorted(set(models) - {r["b"] for r in rows if r[k] > 0}))
