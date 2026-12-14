"""Create an empty D4 submission or the Kp=2 baseline without reading any observations."""

import argparse
import csv
from datetime import datetime, timedelta
from pathlib import Path


def write(path, later=False, constant=False):
    day = datetime(2026, 1, 1) if later else datetime(2023, 1, 1)
    end = datetime(2026, 10, 1) if later else datetime(2026, 1, 1)
    stamp = lambda d: d.isoformat() + "Z"
    with path.open("x", newline="", encoding="utf8") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["scheduled_utc", "target_utc", "issued_utc", "prediction"])
        while day < end:
            for h in range(0, 24, 3):
                for j in range(4):
                    slot = stamp(day - timedelta(minutes=2850 - 720 * j))
                    w.writerow(
                        [
                            slot,
                            stamp(day + timedelta(hours=h)),
                            slot if constant else "",
                            2 if constant else "",
                        ]
                    )
            day += timedelta(days=1)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("out", type=Path)
    p.add_argument("--later", action="store_true")
    p.add_argument("--constant", action="store_true", help="Produce the complete no-skill example")
    a = p.parse_args()
    write(a.out, a.later, a.constant)
