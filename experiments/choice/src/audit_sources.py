"""Check clocks, train/validation release limits and the two separate issue and truth tables."""

import gzip
from pathlib import Path
from tempfile import TemporaryDirectory
from trace import prior

from clocks import rows as clocks
from common import HERE, VALID, need, np, sha, write
from inputs import historical_labels, view
from metrics import outcomes, panel
from seventh import histogram
from targets import rebuild


def main():
    bank, data = HERE / "bank", HERE / "data"
    with TemporaryDirectory() as temp:
        root = Path(temp)
        for name, records in [("clocks.csv", clocks(bank)), ("prior.csv", prior(bank))]:
            write(root / name, records)
            need(sha(root / name) == sha(data / name), "input view " + name)
        name = "targets.csv.gz"
        rebuild(bank, root / name)
        need(
            gzip.decompress((root / name).read_bytes())
            == gzip.decompress((data / name).read_bytes()),
            "target labels",
        )
    for family, name in VALID.items():
        train = view(family, "train")
        val = view(family, name.split("-")[1])
        d = outcomes(panel(bank, name))
        # Each freeze is an exclusive upper bound on retained data. The
        # first issue may coincide with that bound, never with a later input.
        for split in (train, val):
            need(max(split.evidence[:, 2]) < split.stop, "late retained copy")
        need(
            len(historical_labels(train)) == len(train.target) and train.stop <= min(val.issue),
            "training cut",
        )
        need(np.array_equal(historical_labels(val), d.kp[: d.t]), "validation release")
        for k in (
            "fixed-year25",
            "fixed-year26",
            "fixed-later",
            "rolling-later",
            "portable-later",
            "portable-oct",
        ):
            if k.split("-")[0] == family:
                need(val.stop <= min(panel(bank, k).issue), "validation boundary")
    example = histogram(bank)
    with np.load(data / "histogram.npz", allow_pickle=False) as f:
        need(
            set(f.files) == set(example)
            and all(np.array_equal(f[n], v) for n, v in example.items()),
            "seventh service",
        )
    print(
        "Reconstructed the input clocks, previous-cycle features, targets and histogram forecasts"
    )


if __name__ == "__main__":
    main()
