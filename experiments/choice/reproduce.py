"""Run the reproduce command from either the repository or the extracted kit."""

from pathlib import Path
import runpy
import sys

if __name__ == "__main__":
    folder = Path(__file__).resolve().parent / "src"
    sys.path.insert(0, str(folder))
    runpy.run_path(str(folder / Path(__file__).name), run_name="__main__")
