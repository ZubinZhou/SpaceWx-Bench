"""Small replacement models. Every fit returns a function of one forecast case."""

from collections import defaultdict

from .core import baseline


def alternative(train):
    """A second model for each data type. No method reads evaluation outcomes."""
    if hasattr(train, "x"):
        # Use only the last six readings of the first channel, in physical units.
        import numpy as np

        def mean6(row):
            a = row.x[-6:, 0]
            return float(np.nanmean(a)) if np.isfinite(a).any() else None

        return mean6
    if not train:

        def midpoint(row):
            return (
                (float(row["forecast"]) + float(row["current"])) / 2
                if row["report"]
                else float(row["reserve"])
            )

        return midpoint
    if "native" in train[0]:
        # Minimize training Brier among convex combinations, independently by lead.
        sums = defaultdict(lambda: [0.0, 0.0])
        for r in train:
            if not r["kp_thirds"]:
                continue
            p = float(r["native"])
            diff = int(int(r["kp_thirds"]) >= 15) - p
            a = sums[r["lead"]]
            a[0] += diff * (float(r["event"]) - p)
            a[1] += diff**2
        coef = {h: max(0, min(1, a / b)) if b else 0.0 for h, (a, b) in sums.items()}

        def fitted(row):
            p = float(row["native"])
            if not row["kp_thirds"]:
                return p
            return p + coef.get(row["lead"], 0.0) * (float(int(row["kp_thirds"]) >= 15) - p)

        return fitted

    # One conditional rate per clock, cycle and available value bin.
    def key(row):
        v = next(
            (row[f"value_{j}"] for j in range(int(row["cycle"]), -1, -1) if row[f"value_{j}"]),
            None,
        )
        return (
            row["clock"],
            row["cycle"],
            None if v is None else int(float(v) * (1 if row["task"] == "D4" else 10)),
        )

    cells = defaultdict(list)
    for r in train:
        if r["event"]:
            cells[key(r)].append(int(r["event"]))
    rates = {k: (sum(a) + 1) / (len(a) + 2) for k, a in cells.items()}
    fallback = baseline(train)
    return lambda r: rates[key(r)] if key(r) in rates else fallback(r)


def torch_fit(train):
    """Optional small network for a scalar fold. Requires a local torch installation."""
    import numpy as np
    import torch
    from torch import nn

    torch.manual_seed(17)
    mu = np.nanmean(train.x, axis=(0, 1))
    sd = np.nanstd(train.x, axis=(0, 1)).clip(1e-6)

    def features(x):
        z = (x - mu) / sd
        a = np.concatenate((np.nan_to_num(z), np.isfinite(x)), axis=-1)
        return torch.tensor(a.reshape(len(a), -1), dtype=torch.float32)

    x = features(train.x)
    w = torch.tensor(train.weight, dtype=torch.float32)
    loc = float(train.y.mean())
    scale = max(float(train.y.std()), 1e-6)
    y = torch.tensor((train.y - loc) / scale, dtype=torch.float32)
    net = nn.Sequential(nn.Linear(x.shape[1], 16), nn.ReLU(), nn.Linear(16, 1))
    opt = torch.optim.Adam(net.parameters(), lr=0.01)
    for _ in range(15):
        opt.zero_grad()
        loss = ((net(x).flatten() - y).square() * w).sum()
        loss.backward()
        opt.step()
    net.eval()

    @torch.no_grad()
    def predict(row):
        return float(net(features(row.x[None])).item() * scale + loc)

    return predict
