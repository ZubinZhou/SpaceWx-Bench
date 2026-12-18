"""Regenerate in fresh directories. Run from a checkout or an extracted kit."""

from support import *
import subprocess, shutil
from tempfile import TemporaryDirectory


def run(folder, which):
    folder.mkdir()
    truth = base / "tables"

    def call(script, *args):
        subprocess.run(
            [sys.executable, "-B", base / (script + ".py"), *args], check=True
        )

    if which in ("all", "backup"):
        data = folder / "data"
        call("export", data)
        with TemporaryDirectory() as tmp:
            for filename in ("train_options.csv", "query_options.csv"):
                shutil.copyfile(data / filename, Path(tmp) / filename)
            shutil.copyfile(base / "fit_csv.py", Path(tmp) / "fit_csv.py")
            subprocess.run(
                [sys.executable, "-I", "fit_csv.py", ".", (folder / "pred").resolve()],
                cwd=tmp,
                check=True,
            )
        call("backup", data, folder / "pred", folder / "kp")
    if which in ("all", "radio"):
        call("d6", folder / "d6")
    if which in ("all", "grid"):
        call("grid", folder / "grid")
    # Integer outcomes, IDs and ordered witness rows must agree for the reference environment.
    checked = 0
    for f in truth.glob("*/*.csv"):
        if not (folder / f.parent.name).exists():
            continue
        lhs, rhs = read(f), read(folder / f.parent.name / f.name)
        assert len(lhs) == len(rhs) and lhs[0].keys() == rhs[0].keys(), f
        for x, y in zip(lhs, rhs):
            for k in x:
                if k == "mae":
                    assert abs(float(x[k]) - float(y[k])) < 1e-7
                else:
                    assert x[k] == y[k], (f, k, x[k], y[k])
        checked += 1
    assert checked
    print("Checked", checked, "reference tables")


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=["backup", "radio", "grid", "all"])
    parser.add_argument("destination", type=Path)
    args = parser.parse_args()
    run(args.destination, args.stage)
