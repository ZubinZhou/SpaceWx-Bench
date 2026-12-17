"""Recheck an observation replay in a new folder without editing the study or frozen files.

The released audit used multiply-then-sum for equal-weight donor mixtures.
At the absolute active-block cutoff that order can change an integer count.
Retain its independent einsum, but divide after accumulating the included
losses in donor order. No resampling, tolerance, score or protocol changes.
"""

import argparse
import hashlib
import json
from pathlib import Path
import shutil
import sys


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def require(ok, detail):
    if not ok:
        raise ValueError(detail)


def stage(src, target):
    p = src / "audit_tables.py"
    require(sha(p) == "34353a54af342e24e8f15c0d3949929c78f8856bc32d8329634810ae3f408632",
            "Unexpected verifier version")
    old = 'losses = np.einsum("ab,ijbcd->ijacd", chunk, raw[:, :, :, ids, :])'
    new = """# Accumulate in donor order before normalizing, including the pooled masks.
            include = (chunk > 0).astype(float)
            count = include.sum(1)
            need(np.array_equal(chunk, include / count[:, None]), "Unequal donor weights")
            losses = np.einsum("ab,ijbcd->ijacd", include, raw[:, :, :, ids, :])
            losses /= count[None, None, :, None, None]"""
    code = p.read_text(encoding="utf8")
    require(code.count(old) == 1, "No unique expression")
    target.mkdir()
    for f in src.iterdir():
        if f.is_file() and f.suffix in (".py", ".md", ".json"):
            if f == p:
                (target / f.name).write_text(code.replace(old, new), encoding="utf8", newline="\n")
            else:
                shutil.copyfile(f, target / f.name)
    return {"original": sha(p), "recheck": sha(target / p.name)}


def main(src, run, out):
    require(not any(out.is_relative_to(p) for p in (src, run)), "Use a separate output")
    study = json.loads((run / "study.json").read_bytes())
    require(study["mode"] == "parameters", "Expected stored parameters")
    proofs = sorted((run / "receipts").glob("*.json"))
    require(len(proofs) == 22, "Use --audit and complete all stages")
    for f in proofs:
        item = json.loads(f.read_bytes())
        require(item["study"] == sha(run / "study.json") and item["status"] == 0 and
                item["log"] == sha(run / "logs" / (f.stem + ".log")), f.stem)
    sys.path.insert(0, str(src))
    from replay import execute, verify_files
    from fidelity import compare
    verify_files(src, json.loads((src / "freeze.json").read_bytes())["files"])
    for k in ("audit_tables", "resistance", "replay", "fidelity", "research", "inference"):
        require(sha(src / (k + ".py")) == study["version"][k + ".py"], k)
    out.mkdir(parents=True)
    verifier = out / "verifier"
    changes = stage(src, verifier)
    execute(out / "summary", source=verifier, freeze=False, alternate=run / "data")
    report = out / "summary/report.json"
    files = json.loads(report.read_bytes())["files"]
    previous = run / "summary/tables"
    if previous.exists():
        verify_files(previous, files)
    compare(src / "data", run / "data", out / "fidelity.json", pretrained=True)
    receipt = dict(study=sha(run / "study.json"), verifier=changes, stages=len(proofs),
                   rechecked_files=len(files) if previous.exists() else 0, report=sha(report),
                   fidelity=sha(out / "fidelity.json"), program=sha(Path(__file__)))
    with (out / "verified.json").open("x", encoding="ascii", newline="\n") as f:
        f.write(json.dumps(receipt, sort_keys=True, indent=2) + "\n")
    print(receipt)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("source", "run", "out"):
        parser.add_argument(name, type=Path)
    a = parser.parse_args()
    main(a.source.resolve(), a.run.resolve(), a.out.resolve())
