"""Check all summary tables or rebuild a main comparison from the fixed inputs."""

import argparse
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "task", choices=("check", "D2", "D3", "R1"), nargs="?", default="check"
    )
    parser.add_argument(
        "--out", type=Path, help="Fresh private directory outside the repository"
    )
    parser.add_argument(
        "--prepared", type=Path, help="Path to prepared D2 or D3 folder"
    )
    parser.add_argument("--wind", type=Path, help="Three pinned SuryaBench files (D2)")
    parser.add_argument(
        "--torch-python", type=Path, help="Python interpreter with CPU PyTorch (D3)"
    )
    a = parser.parse_args()
    if not __debug__:
        parser.error("Run with assertions enabled.")

    def run(script, *args, cwd=None):
        subprocess.run(
            [sys.executable, "-B", str(script), *map(str, args)],
            cwd=cwd,
            check=True,
            env=dict(
                os.environ,
                OMP_NUM_THREADS="2",
                OPENBLAS_NUM_THREADS="1",
                MKL_NUM_THREADS="1",
                PYTHONDONTWRITEBYTECODE="1",
            ),
        )

    if a.task == "check":
        run(HERE / "check.py")
        return
    if not a.out or sys.version_info[:2] != (3, 11):
        parser.error("Provide --out and run Python 3.11 for a rebuild.")
    out = a.out.resolve()
    if out.exists() or out.is_relative_to(ROOT):
        parser.error("The output must be a new directory outside the checkout.")
    if a.task in ("D2", "D3"):
        if (
            not a.prepared
            or not a.prepared.is_dir()
            or out.is_relative_to(a.prepared.resolve())
        ):
            parser.error("Pass the prepared task directory and keep outputs separate.")
    start = time.monotonic()
    if a.task == "D2":
        if not a.wind or not a.wind.is_dir():
            parser.error("Use --wind to point to the pinned SuryaBench directory.")
        run(
            HERE.parent / "comparisons/external/reproduce_dst.py",
            "--prepared",
            a.prepared.resolve(),
            "--wind",
            a.wind.resolve(),
            "--out",
            out,
        )
        run(HERE / "storms.py", cwd=out)
    elif a.task == "D3":
        if not a.torch_python or not a.torch_python.is_file():
            parser.error("Specify a Python executable with PyTorch via --torch-python.")
        for folder in ("folds", "input-grid"):
            if not (a.prepared / folder).is_dir():
                parser.error("Expected folds and input-grid under --prepared.")
        shutil.copytree(a.prepared, out / "local/D3")
        run(HERE / "transfer.py", a.torch_python.resolve(), cwd=out)
    else:
        out.mkdir(parents=True)
        run(HERE / "warning.py", cwd=out)
    print(
        f"{a.task} verified in {time.monotonic() - start:.1f} s. Private results in {out / 'results'}"
    )


if __name__ == "__main__":
    main()
