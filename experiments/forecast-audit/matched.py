"""Fit the 60 Table 3 networks and four reference regressions on CPU."""

from pathlib import Path
import numpy as np
import torch, copy, sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "findings/code"))
import fit
from torch import nn

torch.set_num_threads(1)
names = ["DLinear", "PatchTST", "iTransformer"]
seeds = [17, 43, 101, 137, 211]


class Matched(fit.Forecast):
    def __init__(self, name, flag):
        super().__init__(name, 1)
        self.flag = flag
        if name != "iTransformer":
            rnd = torch.get_rng_state()
            self.mask = (
                nn.Linear(24, 1, bias=False)
                if name == "DLinear"
                else nn.Linear(6, 32, bias=False)
            )
            nn.init.zeros_(self.mask.weight)
            torch.set_rng_state(rnd)

    def forward(self, a):
        x = a[:, :, 0]
        m = a[:, :, 1] * self.flag
        if self.name == "iTransformer":
            return super().forward(torch.stack([x, m], 2))
        if self.name == "DLinear":
            return super().forward(a) + self.mask(m).flatten()
        mu = x.mean(1, keepdim=True)
        sd = (x.var(1, keepdim=True, unbiased=False) + 1e-5).sqrt()

        def patch(z):
            return nn.functional.pad(z[:, None], (0, 3), "replicate")[:, 0].unfold(
                1, 6, 3
            )

        h = self.net(
            self.embed(patch((x - mu) / sd)) + self.pos + self.mask(patch(m))
        ).flatten(1)
        return self.out(h).flatten() * sd[:, 0] + mu[:, 0]


def prepare(d, fwd):
    mu = np.nanmean(d["x"])
    sd = np.nanstd(d["x"])

    def fill(x):
        m = ~np.isfinite(x)
        u = np.where(m, 0.0, (x - mu) / sd)
        if fwd:
            for j in range(1, 24):
                u[:, j] = np.where(m[:, j], u[:, j - 1], u[:, j])
        return np.stack([u, m], 2)

    return [fill(d[k]) for k in ["x", "V", "T"]], mu, sd


def rr(d, ab, flag, mu, sd):
    x, v, t = [a[:, :, : 1 + flag].reshape(len(a), -1) for a in ab]
    w = d["w"]
    b = w @ d["y"]
    c = w @ x
    x = x - c
    g = x.T @ (w[:, None] * x)
    h = (x.T * w) @ (d["y"] - b)

    def solve(alpha):
        z = np.linalg.solve(g + alpha * np.eye(len(h)), h)
        return d["W"] @ (((v - c) @ z + b - d["Y"]) ** 2), alpha, (t - c) @ z + b

    return min(solve(a) for a in [0.001, 0.1, 1])


def train(d, ab, mu, sd, name, seed, flag, base):
    x, v, t = [torch.tensor(a, dtype=torch.float) for a in ab]
    y = torch.tensor((d["y"] - mu) / sd, dtype=torch.float)
    w = torch.tensor(d["w"] * len(y), dtype=torch.float)
    torch.manual_seed(seed)
    net = Matched(name, flag)
    opt = torch.optim.AdamW(
        net.parameters(), lr=0.003 if name == "DLinear" else 0.001, weight_decay=0.01
    )
    best = float("inf")

    @torch.no_grad()
    def pred(z):
        net.eval()
        return (
            np.concatenate([net(b).numpy().astype(float) for b in z.split(512)]) * sd
            + mu
        )

    for ep in range(1, 41):
        net.train()
        for i in torch.randperm(len(y)).split(64):
            loss = ((net(x[i]) - y[i]).square() * w[i]).mean()
            opt.zero_grad()
            loss.backward()
            torch.nn.utils.clip_grad_norm_(
                net.parameters(), 1.0, error_if_nonfinite=True
            )
            opt.step()
        if ep in (10, 20, 40):
            score = d["W"] @ ((pred(v) - d["Y"]) ** 2)
            assert np.isfinite(score)
            if score < best:
                best = score
                pick = ep
                state = copy.deepcopy(net.state_dict())
    net.load_state_dict(state)
    p = pred(t)
    assert np.isfinite(p).all()
    np.savez_compressed(base, **{k: a.numpy() for k, a in state.items()})
    return best, pick, p


if __name__ == "__main__":
    d = dict(np.load("training.npz", allow_pickle=False))
    for fwd in (0, 1):
        ab, mu, sd = prepare(d, fwd)
        for flag in (0, 1):
            key = str(fwd) + str(flag)
            v, alpha, p = rr(d, ab, flag, mu, sd)
            out = dict(ridge=p)
            for name in names:
                for seed in seeds:
                    tag = name + "_" + str(seed)
                    val, ep, out[tag] = train(
                        d, ab, mu, sd, name, seed, flag, Path(key + "_" + tag + ".npz")
                    )
                    print(key, tag, ep, val, alpha, v, flush=True)
            np.savez_compressed(key + ".npz", **out)
