"""Run and verify the secondary MAE study after an extended CPU replay."""
import argparse
import os
from pathlib import Path
import subprocess
import sys

from analysis_files import HERE, ROOT, verified


def run(a):
    root = a.run.absolute()
    cache = a.cache.absolute() if a.cache else root/"inputs"
    expected = a.expected.absolute() if a.expected else cache/"expected"
    out = root/"absolute"
    checked = root/"absolute-comparison.json"
    if out.exists() or checked.exists():
        raise FileExistsError("Use a fresh replay or verify existing results with compare_results.py --absolute")
    verified(root)
    env = dict(os.environ, LOKY_MAX_CPU_COUNT="1", OMP_NUM_THREADS="1", MKL_NUM_THREADS="1",
               OPENBLAS_NUM_THREADS="1", PYTHONUTF8="1", PYTHONHASHSEED="0", PYTHONNOUSERSITE="1")
    for script in ("select_quarters","score_quarters","study","check"):
        subprocess.run([sys.executable, "-B", HERE/(script+".py"), "--run", root, "--cache", cache,
                        "--expected", expected, "--out", out], check=True, env=env)
    subprocess.run([sys.executable, "-B", ROOT/"reproduce/compare_results.py", "--absolute",
                    "--run", root, "--reference", expected, "--out", checked,
                    *([] if a.offline else ["--download", "--revision", a.revision])], check=True, env=env)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--run", type=Path, required=True)
    p.add_argument("--cache", type=Path, help="Defaults to RUN/inputs")
    p.add_argument("--expected", type=Path, help="Defaults to CACHE/expected")
    p.add_argument("--revision", default="full-materials", help="Optional full materials commit")
    p.add_argument("--offline", action="store_true", help="All 58 references must be present")
    run(p.parse_args())
