"""Check the starter layout and the first documented score without network access."""
import csv
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[4]


def main():
    notebooks = ["D1", "D2", "D3", "D4", "D5", "D6", "KP", "Develop", "Paired"]
    for name in notebooks:
        path = ROOT / "experiments/support/examples/notebooks" / (name + ".ipynb")
        notebook = json.loads(path.read_bytes())
        for cell in notebook["cells"]:
            if cell["cell_type"] == "code":
                compile("".join(cell["source"]), str(path), "exec")

    tables = {
        "development/manifest.csv": 13,
        "stressnet/results/ranges.csv": 616,
        "stressnet/orders/results/orders.csv": 3423,
        "stressnet/orders/results/changes.csv": 63,
    }
    for name, expected in tables.items():
        with (ROOT / "experiments" / name).open(encoding="utf8", newline="") as stream:
            if sum(1 for _ in csv.DictReader(stream)) != expected:
                raise ValueError(f"Unexpected row count in {name}")

    with TemporaryDirectory() as folder:
        out = Path(folder) / "trial"
        subprocess.run(
            [sys.executable, "-BS", "-m", "spacewx", "demo", "D5", "--out", str(out)],
            cwd=ROOT, check=True,
        )
        with (out / "scores/scores.csv").open(encoding="utf8", newline="") as stream:
            if len(list(csv.DictReader(stream))) != 32:
                raise ValueError("Expected 32 D5 score rows")
    print("Verified notebook syntax, table counts and the D5 example.")


if __name__ == "__main__":
    main()
