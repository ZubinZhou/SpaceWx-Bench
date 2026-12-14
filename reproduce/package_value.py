"""Build an offline study kit from exact files in the two public branches."""
import argparse
from hashlib import sha256
from pathlib import Path
import sys
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/"reproduce"))
from check_value import archives

README = """# SpaceWx-Bench · The value of updates

[Source](https://github.com/ZubinZhou/SpaceWx-Bench) · [Results and parameters](https://github.com/ZubinZhou/SpaceWx-Bench/tree/full-materials/companions)

Verify the ZIP SHA-256 against the release. Extract into a short path. Use a clean CPython 3.11 environment with NumPy 2.2.6 and threadpoolctl 3.6.0. An installation from PyPI needs connectivity. The verification does not.

~~~sh
python -m pip install --only-binary :all: --no-deps --require-hashes -r requirements.txt
python -B reproduce/check_value.py run
~~~

Run from this directory, with a new output path. The pinned environment was tested on x86-64. A successful run creates +run/verified.json+ only after all stages. Allow time for repeated paired resampling. Keep the working directory when diagnosing failures. For exact vector figures call +python -B reproduce/value_tables.py run/results plots+ separately with Matplotlib 3.9.4. The primary commands require neither Matplotlib nor TeX.

The four original archives remain unchanged. The script checks all D2 policy results, runs a different policy, checks the D4 and D5 template scores, rebuilds the archive inspection and radio studies, and joins dated inputs from the two kits to recompute the delay bounds and observation controls. Five new paper tables are generated in +run/paper+. Consult the trace in +value-inputs.json+ for the input files and rows. Signed values favor the first service when negative.

For timing checks and the four forecast families use [the study description](https://github.com/ZubinZhou/SpaceWx-Bench/tree/main/experiments/arrival) and read the individual kit notices. The deadlines package includes additional instructions to reconstruct 108 older tables. Independent model fitting, D1 and D3 observation reconstruction, and issuing a new D2 model on real inputs are separate workflows. They require pinned provider files. This package does not download or distribute those archives. Historical simulation does not certify real-time availability.

License and provider credits accompany each inner package. Retain those notices. The software license does not supersede the data terms.
""".replace("+", chr(96))


def build(src, dest):
    files = {"README.md":README.encode(), "LICENSE":(ROOT/"LICENSE").read_bytes(),
             "requirements.txt":(ROOT/"experiments/refresh/requirements.txt").read_bytes()}
    for name in ("check_value.py","check_refresh.py","vote_refresh.py","value_tables.py",
                 "value_expected.json"):
        key = "reproduce/"+name
        files[key] = (ROOT/key).read_bytes()
    for name in ("flow.py","bounds.py","controls.py","audit.py","family.py",
                 "check_controls.py","controls.md","protocol.md"):
        key = "experiments/arrival/"+name
        files[key] = (ROOT/key).read_bytes()
    for key in ("vintages/increment.md","vintages/precision.md","radio/information.md"):
        path = "experiments/"+key
        page = "https://github.com/ZubinZhou/SpaceWx-Bench/blob/36ac025e643fe8267f2a830e904967f3068e2747/"+path
        files[path] = ("The [related protocol]("+page+") is in the source archive. The local task uses its own plan.\n").encode()
    for _, file in archives(src).items():
        files["companions/"+file.relative_to(src).as_posix()] = file.read_bytes()
    files["SHA256SUMS"] = "".join(sha256(b).hexdigest()+"  "+k+"\n"
                                  for k,b in sorted(files.items())).encode()
    with ZipFile(dest, "x") as z:
        for k,b in sorted(files.items()):
            info = ZipInfo("SpaceWx-Bench-Value/"+k, (2026,12,14,0,0,0))
            info.create_system = 3
            info.external_attr = 0o100644 << 16
            z.writestr(info, b, compress_type=ZIP_DEFLATED, compresslevel=9)
    print(len(files), dest.stat().st_size, sha256(dest.read_bytes()).hexdigest())


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("companions", type=Path)
    p.add_argument("zip", type=Path)
    args = p.parse_args()
    build(args.companions, args.zip)
