"""Check all packaged files without network access, from inside the portable ZIP.

Verify the ZIP digest against a trusted release record before running code.
The included SHA256SUMS checks integrity after transfer and extraction.
"""

from hashlib import sha256
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]


def check():
    ledger = ROOT / "SHA256SUMS"
    if not ledger.exists():
        raise SystemExit("Run this command in the extracted SpaceWx-Bench-Deadlines kit.")
    seen = set()
    for line in ledger.read_text(encoding="utf8").splitlines():
        digest, name = line.split("  ", 1)
        p = ROOT / name
        if (
            not re.fullmatch("[0-9a-f]{64}", digest)
            or name in seen
            or not p.resolve().is_relative_to(ROOT)
            or p.is_symlink()
            or not p.is_file()
            or sha256(p.read_bytes()).hexdigest() != digest
        ):
            raise SystemExit("Invalid file " + name)
        seen.add(name)
    if not {"README.md", "benchmark/update-tasks.json", "reproduce/check_deadlines.py"} <= seen:
        raise SystemExit("Incomplete manifest")
    print(len(seen), "package checksums verified")


if __name__ == "__main__":
    check()
