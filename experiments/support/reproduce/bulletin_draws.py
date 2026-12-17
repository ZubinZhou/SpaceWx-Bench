"""Recreate the four public sets of 28-day block multiplicities in one file."""

import argparse
import csv
from hashlib import sha256
from pathlib import Path
import numpy as np


def generate(out):
    with out.open("x", encoding="ascii", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["task", "period", "draw", "multiplicities"])
        for task, seed in (("D4", 140326), ("D5", 141201)):
            for period, sizes in (("2023-25", (14, 14, 14)), ("2026", (10,))):
                rng = np.random.default_rng(seed)
                pieces = [rng.multinomial(n, np.full(n, 1.0 / n), size=10000) for n in sizes]
                for i, row in enumerate(np.column_stack(pieces)):
                    w.writerow([task, period, i, " ".join(map(str, row))])
    return sha256(out.read_bytes()).hexdigest()


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("out", type=Path)
    print(generate(p.parse_args().out))
