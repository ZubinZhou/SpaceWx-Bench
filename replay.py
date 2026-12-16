"""Check the file manifest, run a no-install Kp audit or issue the reference participant."""
import argparse
import hashlib
from pathlib import Path
import subprocess
import sys
import tempfile
import zipfile


ROOT = Path(__file__).resolve().parent


def verify():
    seen = set()
    for line in (ROOT / "SHA256SUMS").read_text(encoding="utf8").splitlines():
        expected, name = line.split("  ", 1)
        target = (ROOT / name).resolve(strict=True)
        if not target.is_relative_to(ROOT) or target in seen:
            raise ValueError("unsafe or repeated manifest entry")
        seen.add(target)
        with target.open("rb") as source:
            if hashlib.file_digest(source, "sha256").hexdigest() != expected:
                raise ValueError(name)
    if not seen:
        raise ValueError("empty manifest")
    print(f"File verification passed for {len(seen)} files.", flush=True)


def execute(folder, file, *args):
    subprocess.run([sys.executable, "-IBS", file, *args], cwd=folder, check=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("task", nargs="?", choices=("demo", "linked"))
    args = parser.parse_args()
    verify()
    if args.task == "demo":
        with tempfile.TemporaryDirectory() as tmp:
            with zipfile.ZipFile(ROOT / "kits/SpaceWx-Bench-Decisions.zip") as z:
                z.extractall(tmp)
            execute(tmp, "experiments/decisions/participant.py", "reference", Path("demo").resolve())
    elif args.task == "linked":
        study = ROOT / "experiments/linked"
        thresholds = ROOT / "experiments/thresholds"
        execute(study, "quick.py")
        execute(study, "claims.py")
        execute(thresholds, "check.py")
        for sample in ("Kp.2025.wmo.chain.matched.31.json", "D6.N24.triples.never.persistence.111.json"):
            execute(thresholds, "receipt.py", sample)


if __name__ == "__main__":
    main()
