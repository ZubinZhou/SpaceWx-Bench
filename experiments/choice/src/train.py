"""Optional CPU refit and seal. Evaluation labels are not needed to issue any forecast."""

import argparse
import platform
import sys
import time
from pathlib import Path
from types import SimpleNamespace

from common import MODELS, ROOT, SEEDS, VALID, need, np, save, sha, write
from inputs import configs, historical_labels, key, log_odds, view
from spacewx.development import Partition
from spacewx.paired.models import KP, booster, issue

sys.path.insert(0, str(ROOT / "experiments/neural"))
from predict import pretrained


def design(x, mode):
    if mode != "hinge":
        return x
    a, v = x.T
    return np.column_stack([a, v, a * v] + [np.maximum(v - k, 0.0) for k in (3, 4, 5, 6)])


def logistic(x, y, t, mode="linear"):
    # Summed binomial log loss, unpenalized intercept. Fixed standardization.
    u = design(x, mode)
    mu = u.mean(0)
    sd = u.std(0)
    sd[sd < 1.0e-9] = 1

    def matrix(z):
        return np.column_stack([np.ones(len(z)), (design(z, mode) - mu) / sd])

    def sigmoid(v):
        return 1 / (1 + np.exp(-np.clip(v, -80, 80)))

    a = matrix(x)
    b = np.zeros(a.shape[1])
    r = np.full(len(b), 5.0 if mode == "hinge" else 1.0)
    r[0] = 0
    b[0] = log_odds(y.mean())

    def obj(q):
        z = a @ q
        return (np.logaddexp(0, z) - y * z).sum() + 0.5 * np.sum(r * q * q)

    for j in range(100):
        p = sigmoid(a @ b)
        g = a.T @ (p - y) + r * b
        if np.max(np.abs(g)) < 1.0e-7:
            break
        step = np.linalg.solve((a.T * (p * (1 - p))) @ a + np.diag(r), g)
        f = obj(b)
        for k in range(30):
            v = b - step * 2.0 ** (-k)
            if obj(v) <= f + 1.0e-12:
                b = v
                break
    need(np.max(np.abs(g)) < 1.0e-6, "logistic convergence")
    return sigmoid(matrix(t) @ b), len(b)


def panel_fields(d):
    return dict(
        files=d.files,
        slots=d.slots,
        issue=d.issue,
        target=np.tile(d.target, 2),
        lead=np.repeat([24, 48], len(d.target)),
        ids=d.ids,
    )


def emit(out, name, x):
    need(np.all((x["p"] >= 0) & (x["p"] <= 1)), "probabilities")
    need(len(x["issue"]) == len(x["p"]) == len(x["ids"]), "length")
    with (out / (name + ".npz")).open("xb") as f:
        np.savez_compressed(f, **x)
    print(name, len(x["files"]), len(x["ids"]), flush=True)


def fit(out, family, cost, counts):
    from models import candidates

    tr = view(family, "train")
    y = (historical_labels(tr) >= 15).astype(float)
    inputs = {key(family, *cfg): view(family, *cfg) for cfg in configs(family)}
    fields = {}
    for name, d in [(family + "-train", tr), *inputs.items()]:
        for i, h in enumerate((24, 48)):
            mask = np.arange(len(d.issue)) // len(d.target) == i
            counts.append(
                dict(
                    panel=name,
                    lead=h,
                    stop=d.stop or "",
                    targets=len(d.target),
                    covered=int((d.ids[mask, 0] >= 0).sum()),
                    files=len(d.files),
                    changed_all_leads=d.changed,
                    lost_all_leads=d.empty,
                    first=d.target[0],
                    last=d.target[-1],
                )
            )
        if d is tr:
            continue
        fields[name] = dict(
            **panel_fields(d),
            models=np.array(MODELS),
            p=np.full((len(d.issue), 5, len(MODELS)), np.nan),
            seed=np.full((len(d.issue), 5, 2, 3), np.nan),
        )
    for i, h in enumerate((24, 48)):
        cut = slice(i * len(y), (i + 1) * len(y))
        covered = tr.ids[cut, 0] >= 0
        x = tr.x[cut, 0][covered]
        z = y[covered]
        need(len(z) > 100 and z.min() == 0 and z.max() == 1, "training coverage")
        part = Partition(
            x,
            z,
            np.full(len(z), 1 / len(z)),
            tr.issue[cut][covered],
            tr.target[covered],
            np.full(len(z), str(h)),
            ("age" if tr.portable else "logit", "Kp"),
        )
        ranges = {n: slice(i * len(d.target), (i + 1) * len(d.target)) for n, d in inputs.items()}
        good = {n: d.ids[ranges[n]] >= 0 for n, d in inputs.items()}
        t = np.concatenate([d.x[ranges[n]][good[n]] for n, d in inputs.items()])

        # Transformations are fit on x only. No pooling or adaptation on the prediction batch.
        def timed(method, seed, fn):
            start = time.perf_counter()
            pred, params = fn()
            cost.append(
                dict(
                    family=family,
                    lead=h,
                    method=method,
                    seed=seed,
                    train=len(y) if method == "fallback" else len(z),
                    states=len(pred),
                    seconds=round(time.perf_counter() - start, 6),
                    parameters=params,
                )
            )
            return np.array(pred)

        test_native = np.concatenate([d.native[ranges[n]] for n, d in inputs.items()])

        def fallback():
            if tr.portable:
                return np.full(len(test_native), y.mean()), 1
            return logistic(log_odds(tr.native[cut])[:, None], y, log_odds(test_native)[:, None])

        base = timed("fallback", 0, fallback)
        a = timed("linear", 0, lambda: logistic(x, z, t))
        b = timed("hinge", 0, lambda: logistic(x, z, t, "hinge"))
        c = timed("tree", 0, lambda: (booster(x, z, t), ""))

        def net(typ, s):
            states = list(candidates("KP", typ, part, s))
            tag, model = states[-1]
            need(int(tag) == 12, "epoch")
            q = model(SimpleNamespace(x=t))
            return q, sum(w.numel() for w in model.net.parameters())

        nets = np.array(
            [[timed(typ, s, lambda: net(typ, s)) for s in SEEDS] for typ in ("mlp", "resnet")]
        ).transpose(2, 0, 1)
        need(np.isfinite(nets).all(), "finite prediction")
        service = np.column_stack([a, b, c, nets.mean(axis=2)])
        start = lo = 0
        for n, d in inputs.items():
            r = ranges[n]
            v = fields[n]["p"][r]
            w = fields[n]["seed"][r]
            hi = lo + len(v)
            stop = start + int(good[n].sum())
            v[:] = base[lo:hi, None, None]
            w[:] = base[lo:hi, None, None, None]
            v[:, :4, :5][good[n]] = service[start:stop]
            w[:, :4][good[n]] = nets[start:stop]
            start = stop
            lo = hi
            need(np.allclose(v[:, :, 3:5], w.mean(3), rtol=0, atol=1.0e-15), "seed mean")
        need(start == len(t) and lo == len(base), "state count")
    for n, v in fields.items():
        emit(out, n, v)


def legacy(out, year, clock):
    files, slots, rows0 = issue("KP", year, clock)
    index = {k: i for i, k in enumerate(files)}
    ids = np.full((len(rows0), 4), -1, "i4")
    data = np.zeros((len(rows0), 4, 3))
    models = ["joint", "tuned", "boost", "half", "network", "cal"]
    p = np.zeros((len(rows0), 5, 6))
    for i, (origin, target, h, links, states, pred) in enumerate(rows0):
        p[i, :] = pred["cal"][0]
        ids[i, : len(links)] = [index[k] for k in links]
        for j, x in enumerate(states):
            data[i, j] = x["native"], x["kp_thirds"], h
        for j, m in enumerate(KP[:4]):
            p[i, : len(links), j] = pred[m][:-1]
    x = data[ids >= 0]
    d = SimpleNamespace(x=x, mask=np.isfinite(x))
    seed = np.repeat(p[:, :, 5, None], 3, axis=2)
    seed[:, :4][ids >= 0] = np.column_stack([pretrained("KP", seed=s)(d) for s in SEEDS])
    p[:, :, 4] = seed.mean(2)
    name = "legacy-" + year + "-" + clock
    emit(
        out,
        name,
        dict(
            files=np.array(files),
            slots=np.array([slots[k] for k in files]),
            target=np.array([r[1] for r in rows0]),
            issue=np.array([r[0] for r in rows0]),
            lead=np.array([r[2] for r in rows0]),
            ids=ids,
            p=p,
            seed=seed,
            models=np.array(models),
        ),
    )


def main(out):
    import sklearn
    import torch
    from threadpoolctl import threadpool_limits

    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    torch.use_deterministic_algorithms(True)
    out.mkdir(parents=True, exist_ok=False)
    cost = []
    counts = []
    start = time.perf_counter()
    with threadpool_limits(1):
        for family in VALID:
            fit(out, family, cost, counts)
        for year in ("2025", "2026"):
            for clock in ("header", "wmo", "modified"):
                legacy(out, year, clock)
    write(out / "cost.csv", cost)
    write(out / "coverage.csv", counts)
    save(
        out / "runtime.json",
        dict(
            wall_seconds=time.perf_counter() - start,
            threads=1,
            python=platform.python_version(),
            torch=str(torch.__version__),
            numpy=np.__version__,
            sklearn=sklearn.__version__,
            system=platform.system(),
            machine=platform.machine(),
        ),
    )
    save(out / "pins.json", {p.name: sha(p) for p in sorted(out.glob("*.npz"))})


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("out", type=Path)
    main(p.parse_args().out)
