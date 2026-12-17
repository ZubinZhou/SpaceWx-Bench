"""Artificial smoke-test fixtures, in arbitrary units. No physical interpretation."""

import numpy as np
from .development import Split, Partition, iso
from .core import check

CHANNELS = {
    "D1": ("field_nt", "speed_kms", "density_cm3", "bz_gsm_nt"),
    "D2": ("dst_nt", "speed_kms", "density_cm3", "bz_gsm_nt", "field_nt"),
    "D3": ("radial_speed_kms",),
}


def artificial(task):
    check(task in CHANNELS, "Choose D1, D2 or D3 for artificial windows")
    rng = np.random.default_rng(817)
    cols = tuple(f"{v}_lag{h}" for h in range(25, 1, -1) for v in CHANNELS[task])

    def part(i, n):
        t = (
            np.datetime64("2000-01-01T00")
            + np.timedelta64(180 * i, "D")
            + np.arange(n) * np.timedelta64(24, "h")
        )
        x = rng.normal(size=(n, len(cols)))
        y = x[:, -1] + rng.normal(size=n)
        x[rng.random(x.shape) < 0.03] = np.nan
        return Partition(
            x,
            y if i < 2 else None,
            np.full(n, 1 / n) if i < 2 else None,
            iso(t),
            iso(t + np.timedelta64(72 if task == "D1" else 24, "h")),
            np.full(n, f"artificial-{i}"),
            cols,
        )

    return Split(
        task,
        "artificial",
        part(0, 64),
        part(1, 16),
        part(2, 16),
        {},
        "Artificial data only. No benchmark scores.",
    )
