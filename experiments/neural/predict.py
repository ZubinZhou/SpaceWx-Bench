"""Replay a released neural checkpoint on one of the four packaged tasks with NumPy."""

from pathlib import Path
import argparse, io, csv, sys, zipfile
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from spacewx import load_dataset
from spacewx.core import sha, check
from spacewx.selection import develop

HERE = Path(__file__).resolve().parent
WEIGHTS = "2c5c7678fcae552fcdb1f8d0f8945749685da25257c0b94aaf68fda2719d8e5f"
TASKS = ("D4", "D5", "D6", "KP")
SEEDS = (17, 43, 101)


def table(file):
    with (HERE / "results" / file).open(encoding="utf8", newline="") as f:
        return list(csv.DictReader(f))


def pretrained(task, model="selected", seed=17):
    check(task in TASKS and seed in SEEDS, "Unavailable task or seed")
    if model == "selected":
        (r,) = [
            r
            for r in table("choices.csv")
            if r["task"] == task and r["policy"] == "neural" and int(r["seed"]) == seed
        ]
        model = r["model"]
    check(model in ("mlp", "resnet"), "Unknown architecture")
    p = HERE / "weights.zip"
    check(sha(p) == WEIGHTS, "Changed weight archive")
    with (
        zipfile.ZipFile(p) as z,
        np.load(io.BytesIO(z.read(f"{task}-{model}-{seed}.npz")), allow_pickle=False) as f,
    ):
        a = dict(f)
    check(str(a["name"]) == model and str(a["task"]) == task, "Wrong state")

    def affine(x, n):
        return x @ a["w." + n + ".weight"].T + a["w." + n + ".bias"]

    def sigmoid(x):
        return 1 / (1 + np.exp(-np.clip(x, -80, 80)))

    def silu(x):
        return x * sigmoid(x)

    def predict(part):
        x = part.x
        ok = part.mask
        z = np.column_stack([np.where(ok, (x - a["loc"]) / a["std"], 0), ~ok]).astype("float32")
        z = affine(z, "0")
        if model == "mlp":
            z = affine(silu(affine(silu(z), "2")), "4")
        else:
            for n in ["1.fn.", "2.fn."]:
                t = z - z.mean(1, keepdims=True)
                u = t / np.sqrt((t * t).mean(1, keepdims=True) + 1.0e-5)
                v = u * a["w." + n + "0.weight"] + a["w." + n + "0.bias"]
                z = z + affine(silu(affine(v, n + "1")), n + "3")
            z = affine(z, "3")
        y = z.reshape(-1)
        if task == "D6":
            return np.maximum(
                0, np.where(ok[:, 0], x[:, 0], x[:, 3]) + float(a["factor"]) * y.astype(float)
            )
        return sigmoid(y).astype(float)

    return predict


def replay(k, name, seed, out):
    f = pretrained(k, name, seed)
    develop(load_dataset(k), out, {name: lambda train: f})
    target = {
        (r["panel"]): float(r["seed_losses"].split("|")[SEEDS.index(seed)])
        for r in table("scores.csv")
        if r["model"] == ("neural" if name == "selected" else name)
        and r["task"] == k
        and r["span_days"] == "28"
    }
    got = {}
    with (out / "scores/scores.csv").open(encoding="utf8", newline="") as h:
        for r in csv.DictReader(h):
            panel = "/".join(
                r[n] for n in ("period", "clock", "cycle", "lead_h", "labels") if n in r
            )
            got[panel] = float(r.get("mae", r.get("brier")))
    check(got.keys() == target.keys(), "Score panel mismatch")
    diff = max(abs(target[i] - v) for i, v in got.items())
    check(diff < (1e-4 if k == "D6" else 1.0e-6), "Score mismatch")
    print(k, name, seed, len(got), "verified panels, max absolute difference", diff, flush=True)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("task", choices=TASKS)
    p.add_argument("--model", choices=["mlp", "resnet", "selected"], default="selected")
    p.add_argument("--seed", type=int, choices=SEEDS, default=17)
    p.add_argument("--out", type=Path, required=True)
    args = p.parse_args()
    replay(args.task, args.model, args.seed, args.out)
