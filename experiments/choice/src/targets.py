"""Optional version audit of the compact, post-issue target table."""

import gzip
import sys
import tempfile
from pathlib import Path

from common import grid, load, need, np, sha, write
from inputs import evaluation_labels


def rebuild(bank, output):
    targets = set()
    for name, h in load(bank / "pins.json").items():
        need(sha(bank / name) == h, "panel hash")
        with np.load(bank / name, allow_pickle=False) as f:
            targets.update(map(str, f["target"]))
    early = sorted(t for t in targets if t < "2026-10")
    late = sorted(targets - set(early))
    need(late == grid("oct"), "transport calendar")
    with tempfile.TemporaryDirectory() as d:
        src = Path(d) / "targets.csv"
        write(
            src,
            (
                dict(target_utc=t, kp_thirds=v)
                for period in (early, late)
                for t, v in zip(period, evaluation_labels(period), strict=True)
            ),
        )
        with output.open("xb") as f:
            with gzip.GzipFile(filename="", mode="wb", fileobj=f, mtime=0) as z:
                z.write(src.read_bytes())
    print("Verified targets", len(targets))


if __name__ == "__main__":
    rebuild(Path(sys.argv[1]), Path(sys.argv[2]))
