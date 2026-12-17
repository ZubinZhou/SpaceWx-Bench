"""Fit one or more tasks without reading test verification. Use a fresh output."""

import os

for var in (
    "OMP_NUM_THREADS",
    "MKL_NUM_THREADS",
    "OPENBLAS_NUM_THREADS",
    "NUMEXPR_NUM_THREADS",
    "BLIS_NUM_THREADS",
):
    os.environ[var] = "1"
os.environ["HIP_VISIBLE_DEVICES"] = "-1"
os.environ["CUDA_VISIBLE_DEVICES"] = ""
import sys, argparse, json, platform, time, copy, hashlib, io, pickle
from pathlib import Path
from dataclasses import replace

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import numpy as np
import sklearn, torch
from threadpoolctl import threadpool_limits
from spacewx import load_dataset
from spacewx.core import check, SCALAR, sha
from spacewx.development import save
from spacewx.selection import values
from models import families, candidates, SEEDS

TASKS = ("D1", "D2", "D3", "D4", "D5", "D6", "KP")


def stamp():
    return np.array([time.perf_counter(), time.process_time()])


def fingerprint(v):
    return hashlib.sha256(np.ascontiguousarray(v, dtype="<f8").tobytes()).hexdigest()


def pack(f):
    """Engine-specific binary state. Never load a pickle to replay."""
    if f.tree is not None:
        return pickle.dumps(f, protocol=5)
    items = dict(mean=f.mean, task=f.task, name=f.name)
    if f.net is not None:
        items.update(loc=f.loc, std=f.std, factor=f.factor)
        items.update({"w." + k: v.detach().numpy() for k, v in f.net.state_dict().items()})
    elif hasattr(f, "linear"):

        def capture(fn):
            for name, cell in zip(fn.__code__.co_freevars, fn.__closure__):
                v = cell.cell_contents
                if callable(v):
                    capture(v)
                else:
                    items[name] = v

        capture(f.linear)
    buf = io.BytesIO()
    np.savez(buf, **items)
    return buf.getvalue()


def train_one(k, split, name, seed, out, ident):
    key = name + "_" + str(seed)
    out = out / key
    out.mkdir()
    val = replace(split.val, y=None, weight=None)
    losses = {}
    best = None
    val_seconds = np.zeros(2)
    start = stamp()
    for spec, f in candidates(k, name, split.train, seed):
        t = stamp()
        err = np.abs(values(k, f, val) - split.val.y)
        loss = float(split.val.weight @ (err if k == "D6" else err**2))
        check(np.isfinite(loss), "Nonfinite validation loss")
        losses[spec] = loss
        if best is None or loss < losses[best]:
            best = spec
            model = copy.deepcopy(f)
        val_seconds += stamp() - t
    elapsed = stamp() - start
    state = pack(model)
    if model.net is not None:
        (out / "network.npz").write_bytes(state)
    record = dict(
        task=k,
        fold=split.fold,
        model=name,
        seed=seed,
        split_id=ident,
        chosen=best,
        val_loss=losses[best],
        validation=losses,
        batch=f.batch,
        steps=f.steps,
        selected_steps=model.steps,
        train_n=len(split.train),
        val_n=len(split.val),
        test_n=len(split.test),
        parameters=sum(p.numel() for p in model.net.parameters())
        if model.net is not None
        else None,
        state_bytes=len(state),
        fit_s=float(elapsed[0] - val_seconds[0]),
        val_s=float(val_seconds[0]),
        search_s=float(elapsed[0]),
        cpu_s=float(elapsed[1]),
    )
    save(out / "choice.json", record)
    a = values(k, model, split.test)
    runs = []
    for _ in range(5):
        t = stamp()
        b = model(split.test)
        runs.append(float((stamp() - t)[0]))
        check(np.array_equal(a, b), "Non-deterministic prediction")
    median = float(np.median(runs))
    np.save(out / "prediction.npy", a, allow_pickle=False)
    save(
        out / "timing.json",
        dict(
            prediction=fingerprint(a),
            predict_s=median,
            us_per_row=1.0e6 * median / len(a),
            runs=runs,
        ),
    )
    print(k, split.fold, key, best, round(losses[best], 7), round(float(elapsed[0]), 3), flush=True)


def warm():
    from spacewx import sample

    tr = sample("D1").train
    for name in ["mlp", "boost", "ridge"]:
        next(candidates("D1", name, tr, 17))[1](tr)


def run(k, local, out, group):
    ds = load_dataset(k, local / k if k in SCALAR else None)
    folder = out / k
    folder.mkdir(parents=True)
    save(
        folder / "environment.json",
        dict(
            python=platform.python_version(),
            numpy=np.__version__,
            sklearn=sklearn.__version__,
            torch=str(torch.__version__),
            cpu_threads=torch.get_num_threads(),
            device="cpu",
            group=group,
            code={p.name: sha(p) for p in (Path(__file__), Path(__file__).with_name("models.py"))},
        ),
    )
    for s in ds.splits():
        path = folder / s.fold
        path.mkdir()
        info = s.audit()
        save(path / "split.json", info)
        ident = sha(path / "split.json")
        classical, neural = families(k)
        if group in ("all", "classic"):
            for name in classical:
                train_one(k, s, name, 0, path, ident)
        for seed in SEEDS:
            if group in ("all", str(seed)):
                for name in neural:
                    train_one(k, s, name, seed, path, ident)
    (folder / "done").write_text("complete\n")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("tasks", nargs="+", choices=TASKS)
    p.add_argument("--local", type=Path, default=Path("local"))
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--group", choices=["all", "classic", *map(str, SEEDS)], default="all")
    args = p.parse_args()
    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    torch.use_deterministic_algorithms(True)
    with threadpool_limits(limits=1):
        warm()
        for k in args.tasks:
            run(k, args.local, args.out, args.group)
