"""Load numeric neural checkpoints. Verify both validation losses and test predictions."""

from train import (
    torch,
    np,
    fingerprint,
    threadpool_limits,
    SEEDS,
    TASKS,
    SCALAR,
    load_dataset,
    Path,
    check,
    argparse,
)
from models import Forecast, network, families
from spacewx.development import PROB
from spacewx.core import write
from dataclasses import replace
import json


def restore(file):
    with np.load(file, allow_pickle=False) as z:
        f = Forecast.__new__(Forecast)
        f.task = str(z["task"])
        f.name = str(z["name"])
        f.mean = float(z["mean"])
        f.prob = f.task in PROB
        f.loc = z["loc"]
        f.std = z["std"]
        f.factor = float(z["factor"])
        f.net = network(f.name, len(f.loc) * 2)
        f.net.load_state_dict(
            {name[2:]: torch.from_numpy(z[name]) for name in z if name.startswith("w.")},
            strict=True,
        )
        f.net.eval()
    return f


def replay(k, local, root, out):
    ds = load_dataset(k, local / k if k in SCALAR else None)
    checks = []
    for split in ds.splits():
        for model in families(k)[1]:
            for seed in SEEDS:
                d = root / k / split.fold / f"{model}_{seed}"
                choice = json.loads((d / "choice.json").read_bytes())
                f = restore(d / "network.npz")
                check(f.task == k and f.name == model, "Wrong model")
                v = f(replace(split.val, y=None, weight=None))
                err = np.abs(v - split.val.y)
                diff = abs(
                    float(split.val.weight @ (err if k == "D6" else err**2)) - choice["val_loss"]
                )
                check(diff <= 1.0e-8, "Validation mismatch")
                a = f(split.test)
                check(
                    fingerprint(a) == json.loads((d / "timing.json").read_bytes())["prediction"],
                    "Checkpoint mismatch",
                )
                checks.append(
                    dict(
                        task=k,
                        fold=split.fold,
                        model=model,
                        seed=seed,
                        rows=len(a),
                        validation_error=diff,
                        test_exact=True,
                    )
                )
    write(out / k / "replay.csv", checks)
    print(k, len(checks), "restored", flush=True)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("tasks", nargs="+", choices=TASKS)
    p.add_argument("--local", type=Path, default=Path("local"))
    p.add_argument("--run", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    args = p.parse_args()
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    with threadpool_limits(limits=1):
        for k in args.tasks:
            replay(k, args.local, args.run, args.out)
