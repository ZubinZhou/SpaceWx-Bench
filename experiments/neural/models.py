"""CPU factories used by the common-calendar model study."""

from dataclasses import replace
import numpy as np
import torch
from torch import nn
from sklearn.ensemble import HistGradientBoostingRegressor
from spacewx.core import SCALAR, check
from spacewx.development import PROB
from spacewx.selection import ridge

SEEDS = (17, 43, 101)
PENALTIES = (0.001, 0.1, 1.0)
EPOCHS = (2, 6, 12)


def families(k):
    return ["mean", "rule", "ridge"] + ([] if k in PROB else ["delta_ridge"]) + ["boost"], [
        "mlp",
        "resnet",
    ] + (["patch"] if k in SCALAR else [])


def rule(k, x, m):
    if k in SCALAR:
        a = x[:, -(x.shape[1] // 24)]
        return np.where(np.isfinite(a), a, m)
    if k == "KP":
        return x[:, 0]
    if k == "D6":
        return np.where(np.isfinite(x[:, 0]), x[:, 0], x[:, 3])
    v = np.full(len(x), m, dtype=float)
    for a in x[:, :4].T:
        v = np.where(np.isfinite(a), (a >= 5).astype(float) if k == "D4" else a, v)
    return v


class Block(nn.Module):
    def __init__(self, d):
        super().__init__()
        self.fn = nn.Sequential(nn.LayerNorm(d), nn.Linear(d, d), nn.SiLU(), nn.Linear(d, d))

    def forward(self, x):
        return x + self.fn(x)


class Mixer(nn.Module):
    """Six four-hour patches. Mix time then channels, with residual connections."""

    def __init__(self, width):
        super().__init__()
        self.project = nn.Linear(width // 6, 24)
        self.time = Block(6)
        self.channel = Block(24)
        self.head = nn.Sequential(nn.Flatten(), nn.Linear(144, 32), nn.SiLU(), nn.Linear(32, 1))

    def forward(self, x):
        n = len(x)
        z = x.reshape(n, 2, 6, -1).transpose(1, 2).reshape(n, 6, -1)
        h = self.project(z)
        h = self.time(h.transpose(1, 2)).transpose(1, 2)
        return self.head(self.channel(h))


def network(name, d):
    if name == "mlp":
        return nn.Sequential(
            nn.Linear(d, 64), nn.SiLU(), nn.Linear(64, 32), nn.SiLU(), nn.Linear(32, 1)
        )
    if name == "resnet":
        return nn.Sequential(nn.Linear(d, 32), Block(32), Block(32), nn.Linear(32, 1))
    check(name == "patch", "Unknown network")
    return Mixer(d)


class Forecast:
    def __init__(self, k, name, tr):
        self.task = k
        self.name = name
        self.mean = float(tr.weight @ tr.y)
        self.prob = k in PROB
        self.net = None
        self.tree = None
        self.steps = 0
        self.batch = 0
        if name in ("mean", "rule", "ridge", "delta_ridge"):
            return
        x = tr.x.astype(float)
        w = tr.weight[:, None]
        valid = np.isfinite(x)
        self.loc = (w * np.where(valid, x, 0)).sum(0) / np.maximum((w * valid).sum(0), 1.0e-12)
        self.std = np.sqrt((w * np.where(valid, x - self.loc, 0) ** 2).sum(0))
        self.std[self.std < 1.0e-9] = 1
        self.factor = (
            1
            if self.prob
            else max(1e-6, float(np.sqrt(tr.weight @ ((tr.y - self.offset(x)) ** 2))))
        )

    def offset(self, x):
        return 0 if self.prob else rule(self.task, x, self.mean)

    def inputs(self, x):
        mask = np.isfinite(x)
        return np.column_stack([np.where(mask, (x - self.loc) / self.std, 0), ~mask]).astype(
            "float32"
        )

    @torch.no_grad()
    def __call__(self, part):
        x = part.x
        if self.name == "mean":
            return np.full(len(x), self.mean)
        if self.name == "rule":
            return rule(self.task, x, self.mean)
        if self.name in ("ridge", "delta_ridge"):
            y = self.linear(part) + (self.offset(x) if self.name == "delta_ridge" else 0)
        else:
            z = self.inputs(x)
            if self.net is not None:
                self.net.eval()
                v = self.net(torch.from_numpy(z)).flatten()
                y = (v.sigmoid() if self.prob else v).numpy().astype(float)
            else:
                y = self.tree.predict(z)
            y = self.offset(x) + self.factor * y
        return np.clip(y, 0, 1) if self.prob else np.maximum(y, 0) if self.task == "D6" else y


def candidates(k, name, tr, seed):
    """Yield validation checkpoints in the fixed order. Snapshot before resuming."""
    f = Forecast(k, name, tr)
    if name in ("mean", "rule"):
        yield "fixed", f
        return
    if name in ("ridge", "delta_ridge"):
        data = replace(tr, y=tr.y - f.offset(tr.x)) if name == "delta_ridge" else tr
        for p in PENALTIES:
            f.linear = ridge(data, p, f.prob)
            yield str(p), f
        return
    x = f.inputs(tr.x)
    y = (tr.y - f.offset(tr.x)) / f.factor
    w = tr.weight * len(tr)
    if name == "boost":
        f.tree = HistGradientBoostingRegressor(
            max_leaf_nodes=15,
            max_bins=64,
            min_samples_leaf=max(3, min(20, len(x) // 12)),
            l2_regularization=1.0,
            learning_rate=0.08,
            early_stopping=False,
            random_state=17,
            warm_start=True,
        )
        for it in (12, 36, 72):
            f.tree.set_params(max_iter=it)
            f.tree.fit(x, y, sample_weight=w)
            f.steps = it
            yield str(it), f
        return
    torch.manual_seed(seed)
    gen = torch.Generator().manual_seed(seed)
    f.net = network(name, x.shape[1])
    if f.prob:
        p = np.clip(f.mean, 0.0001, 0.9999)
        nn.init.constant_(f.net[-1].bias, float(np.log(p / (1 - p))))
    opt = torch.optim.AdamW(f.net.parameters(), lr=0.002, weight_decay=0.001)
    a, b, c = map(lambda v: torch.from_numpy(v.astype("float32", copy=False)), (x, y, w))
    f.batch = max(1, min(512, len(a) // 8))
    for epoch in range(1, 13):
        f.net.train()
        for idx in torch.randperm(len(a), generator=gen).split(f.batch):
            opt.zero_grad(set_to_none=True)
            output = f.net(a[idx]).flatten()
            if f.prob:
                output = output.sigmoid()
            err = (output - b[idx]).abs()
            loss = (c[idx] * (err if k == "D6" else err.square())).mean()
            loss.backward()
            nn.utils.clip_grad_norm_(f.net.parameters(), 1.0, error_if_nonfinite=True)
            opt.step()
            f.steps += 1
        if epoch in EPOCHS:
            yield str(epoch), f
