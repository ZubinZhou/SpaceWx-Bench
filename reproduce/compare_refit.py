"""Compare sealed focal refits with a separate replay of the original tree parameters."""
from argparse import ArgumentParser
from hashlib import sha256
import json
from pathlib import Path
import numpy as np

BASE = Path(__file__).resolve().parent.parent/"experiments/refresh"
TRAIN = "2a52f7919592435c82cd2027bbd11ede8b8c001bd1104c532606c259b5b352f9"
SOURCE = "320b9f2503d62d91092b00596c46630f604f0dc6dfe10a2e6c238f7f649c9d54"
RESTORE = "6923e8bc1380de118eeeba4ef7dd1e552ac18fbb81fda5128b974df0ea472d83"
OPTIONS = ("h48_24D","h48_24W")
TARGETS = ("Dst","Kp","entry","occupancy")


def require(ok,key):
    if not ok:
        raise ValueError(key)


def digest(f):
    return sha256(f.read_bytes()).hexdigest()


def read(f):
    return json.loads(f.read_bytes())


def compare(a):
    seals_path = a.refresh/"data/panel/seals.json"
    require(digest(seals_path)==SOURCE,"Reference map")
    seals = read(seals_path)
    cfg_path = a.trained/"config.json"
    frame = read(cfg_path)
    seal = read(a.trained/"sealed.json")
    last = frame["last"]
    require(last in (2025,2026) and frame["code"]==TRAIN and frame["targets"]==list(TARGETS)
            and frame["views"]==list(OPTIONS) and seal["config"]==digest(cfg_path)
            and len(seal["annual"])==last-1974,"Training scope")
    record = {}
    errors = []
    for year in range(1975,last+1):
        new = a.trained/str(year)
        full = a.reissued/"fits/main/fitted"/str(year)
        receipt = new/"completed.json"
        model = read(receipt)
        pred = new/"pair.npy"
        require(digest(receipt)==seal["annual"][str(year)] and model["year"]==year
                and model["config"]==seal["config"] and model["prediction"]==digest(pred),"Fit")
        source = read(full/"source.json")
        check = read(full/"sealed.json")
        orig = full/"predictions.npy"
        tag = f"fitted/{year}"
        require(seals[tag]==digest(full/"source.json")==check["source_receipt"] and
                check["restored_by"]==RESTORE and check["identity"]==source["identity"]
                and check["artifacts"]["predictions.npy"]==digest(orig)
                and check["artifacts"]["weights.npz"]==digest(full/"weights.npz")
                ==source["artifacts"]["weights.npz"],"Replay")
        info = check["identity"]
        clock = info["calendar"]
        require(info["models"]==["linear","tree"] and info["names"][6:8]==list(OPTIONS)
                and info["targets"]==list(TARGETS) and clock["year"]==year
                and clock["n_fit"]==model["fit"] and clock["n_test"]==model["test"]
                and clock["train_release"]==model["training_release"] and clock["cut"]==model["cutoff"],
                "Different calendar")
        x = np.load(pred,allow_pickle=False)
        y = np.load(orig,allow_pickle=False)[:,6:8,:,1]
        require(x.shape==y.shape==(model["test"],2,4) and np.isfinite(x).all()
                and np.isfinite(y).all(),"Shape")
        gap = abs(y-x)
        errors.append(gap)
        record[str(year)] = dict(test=len(x),refit=digest(pred),reissued=digest(orig),
                                 changed=int(np.count_nonzero(gap)),maximum=float(gap.max()))
    z = np.concatenate(errors)
    def describe(v):
        return dict(n=v.size,changed=int(np.count_nonzero(v)),maximum=float(v.max()),
                    larger_1e_10=int(np.sum(v>1.e-10)),larger_1e_8=int(np.sum(v>1.e-8)))
    summary = {side+"_"+task:describe(z[:,j,k]) for j,side in enumerate(OPTIONS)
               for k,task in enumerate(TARGETS)}
    report = dict(sources=SOURCE,script=digest(Path(__file__)),seal=digest(a.trained/"sealed.json"),
                  columns=summary,annual=record,all=describe(z),through_2025=describe(z[:147800]))
    require(len(z)==147800+(2160 if last==2026 else 0),"Different size")
    with a.receipt.open("x",encoding="ascii",newline="\n") as fp:
        fp.write(json.dumps(report,sort_keys=True,indent=2,allow_nan=False)+"\n")
    print(report["all"],digest(a.receipt))
    require(np.max(z)<=1.e-8,"Point discrepancy. Audit retained.")


if __name__=="__main__":
    p = ArgumentParser(description=__doc__)
    p.add_argument("trained",type=Path)
    p.add_argument("reissued",type=Path)
    p.add_argument("receipt",type=Path)
    p.add_argument("--refresh",type=Path,default=BASE)
    compare(p.parse_args())
