"""Recompute the evidence, regenerate the reading guide and check the paper."""
from argparse import ArgumentParser
import os
import json
from pathlib import Path
import platform
import stat
import subprocess
import sys
from zipfile import ZipFile


HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import rebuild as kit

RECEIPTS = {
    "audit": ("4e83fa05847d7092683eb3439f1dc87ce9ac8cc823cfb6e13018fa6251a77b23",
              "5dd5030d2442288e359888ffddf0a953714545379d0ecb986d2d5af73c603fa7"),
    "replay": ("9d548203a4f29b809b23090fd31dc9bcd2cd347cf2a84cabf2087fa28b61fb5b",
               "6779b714923e4d04a8a50d2267ac2a19dc0bb9820e366746f3bcd05c88bafda9"),
}


def save(path, data):
    with path.open("xb") as f:
        f.write((json.dumps(data, indent=2, sort_keys=True, ensure_ascii=True) + "\n").encode("ascii"))


def members(path, count):
    with ZipFile(path) as z:
        files = z.infolist()
        names = {x.filename.casefold() for x in files}
        kit.need(len(files) == len(names) == count, "Unexpected members")
        out = {}
        for entry in files:
            bits = entry.filename.split("/")
            kit.need(not stat.S_ISLNK(entry.external_attr >> 16) and
                     all(k and k not in (".", "..") and not k.endswith((" ", ".")) and
                         not any(c in k for c in (":", "\\", "\x00")) for k in bits), "Unsafe member")
            out[entry.filename] = z.read(entry)
        return out


def unpack(key, to, count):
    src = HERE / key
    kit.need(kit.digest(src) == kit.STUDIES[key], "Changed input archive")
    to.mkdir()
    for name, buf in members(src, count).items():
        file = to / name
        file.parent.mkdir(parents=True, exist_ok=True)
        with file.open("xb") as f:
            f.write(buf)


def run(script, *args, numeric=False):
    env = os.environ.copy()
    for k in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "NUMEXPR_NUM_THREADS", "MKL_NUM_THREADS", "BLIS_NUM_THREADS"):
        env[k] = "1"
    subprocess.run([sys.executable, "-IB" if numeric else "-IBS", script, *args], check=True, env=env)


def main(out, mode):
    active = mode == "replay"
    kit.need(sys.implementation.name == "cpython" and sys.version_info[:2] == (3, 11) and __debug__,
             "Use CPython 3.11 without optimizations")
    kit.need(sys.flags.isolated and sys.dont_write_bytecode and (not active or not sys.flags.no_site),
             "Use python -IBS check.py out or python -IB check.py rerun --mode replay")
    paths = kit.inputs()
    lock = kit.verify(paths, HERE/kit.MANIFEST)
    import claims, displays, explore, quick
    out = out.resolve()
    out.mkdir(parents=True, exist_ok=False)
    previous, recent = out/"six", out/"study"
    legacy, timing = out/"legacy", out/"timing"
    print("1/5  Checking the signed differences in the two-file example and six historical questions", flush=True)
    q = quick.calculate()
    save(out/"reader.json", q)
    unpack(kit.SIX, previous, 16)
    unpack(kit.SMALL, recent, 48)
    kit.need(kit.digest(HERE/"requirements.txt") == kit.digest(previous/"requirements.txt") ==
             kit.digest(recent/"audit/requirements.txt"), "Version locks differ")
    print("2/5  Verifying prior results and the six-task evidence", flush=True)
    run(previous/"check.py", legacy, "--mode", mode, numeric=active)
    prior = kit.digest(legacy/"complete.json")
    kit.need(prior == RECEIPTS[mode][0], "Unexpected receipt for the preceding paper")
    print("3/5  Testing shared delays, sizes and the bulletin interface", flush=True)
    run(recent/"audit/run.py", recent/"data", timing, "--mode", mode, numeric=active)
    new = kit.digest(timing/"receipt.json")
    kit.need(new == RECEIPTS[mode][1], "Unexpected timing receipt")
    run(recent/"audit/parent.py", legacy/"earlier/core/study", timing)
    if active:
        trace = legacy/"earlier/core/paired/run"
        kit.need((trace/"replay/base/scores/menu/menu.csv").is_file() and
                 (trace/"revisions/breakdown.csv").is_file(), "Reader trace in appendix G")
    print("4/5  Regenerating the comparison figure, complete table and interactive guide", flush=True)
    labels = displays.render(timing)
    (out/"tables").mkdir()
    for key, data in labels.items():
        (out/"tables"/key).write_bytes(data)
    guide = explore.render(timing, q)
    (out/"Start-here.html").write_bytes(guide)
    kit.need(guide == (HERE/"Start-here.html").read_bytes(), "Offline guide")
    print("5/5  Checking manuscript claims and deliberately altered versions", flush=True)
    args = (members(HERE/kit.SOURCE, 47), members(previous/kit.SOURCE, 46), legacy, timing, q, labels, mode)
    doc = claims.compare(*args)
    negative = claims.probe(*args, doc)
    save(out/"claims.json", doc)
    save(out/"rejections.json", negative)
    kit.need(kit.verify(paths, HERE/kit.MANIFEST) == lock, "Input changed while working")
    save(out/"machine.json", dict(python=platform.python_version(), system=platform.system(),
                                  architecture=platform.machine(), mode=mode))
    tracked = ["reader.json", "Start-here.html", "claims.json", "rejections.json",
               "legacy/article.json", "legacy/complete.json", "timing/receipt.json"]
    tracked.extend("tables/"+k for k in labels)
    save(out/"complete.json", dict(edition=kit.EDITION, status="verified", manifest=lock,
         mode=mode, prior=prior, study=new, previous_groups=doc["inherited_claims"],
         current_groups=len(doc["tests"]), negative_cases=len(negative),
         paper=kit.digest(HERE/kit.PDF), source=kit.digest(HERE/kit.SOURCE),
         records={k: kit.digest(out/k) for k in tracked}))
    print("Verified", mode, "Receipt SHA-256", kit.digest(out/"complete.json"))


if __name__ == "__main__":
    ap = ArgumentParser(description=__doc__)
    ap.add_argument("out", type=Path, help="New directory, preferably in a short writable path")
    ap.add_argument("--mode", choices=("audit", "replay"), default="audit")
    opts = ap.parse_args()
    main(opts.out, opts.mode)
