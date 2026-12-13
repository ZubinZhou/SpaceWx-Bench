"""Exercise the public absolute command with real and invalid submissions."""
import argparse
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

from analysis_files import ROOT, check, data, read


def test(run):
    cal = run/"calendar"
    wind = cal/"input-grid/d1"
    dst = cal/"dst-grid/examples"
    spacecraft = cal/"input-grid/d3"
    ridge = run/"dst-ridge/ridge.csv"
    methods = [
        ("wind-field-grid", wind/"filled.csv", wind/"strict.csv", None),
        ("dst-grid", dst/"native_tree.csv", dst/"strict_tree.csv", ridge),
        ("psp-to-solo-grid", spacecraft/"solo-relaxed_ar_kms.csv", spacecraft/"solo-ar_kms.csv", None),
        ("solo-to-psp-grid", spacecraft/"psp-relaxed_ar_kms.csv", spacecraft/"psp-ar_kms.csv", None)]
    ref = read(run/"absolute/primary.csv")
    with TemporaryDirectory() as tmp:
        folder = Path(tmp)
        def submit(task, a, b, alt, name, expected=True):
            target = folder/name
            cmd = [sys.executable, "-B", ROOT/"reproduce/run_calendar.py", "absolute",
                   "--run", cal, "--task", task, "--a", a, "--b", b, "--out", target]
            if alt:
                cmd.extend(["--alternate", alt])
            result = subprocess.run(cmd, text=True, capture_output=True)
            if expected:
                check(result.returncode == 0 and target.is_file(), result.stderr)
                return data(target)
            check(result.returncode != 0 and not target.exists(), "Invalid submission accepted")
            check("ValueError:" in result.stderr, "Unexpected error: "+result.stderr)

        checks = 0
        for task, a, b, alt in methods:
            out = submit(task,a,b,alt,task+".json")
            labels = [r for r in ref if r["task"] == out["target"] and r["contrast"] == "control"]
            check(len(out["policies"]) == len(labels) and out["metric"] == "MAE", "Study rows")
            for entry in labels:
                item = out["policies"][entry["fallback"]]
                check(out["common"]["n"] == int(entry["common"]) and
                      abs(item["measured"]["gap"] - float(entry["gap"])) < 1.e-9, "Changed support or gap")
                check(item["unrestricted"]["winner"] == entry["winner"] and all(
                      abs(item["unrestricted"][k] - float(entry[k])) < 1.e-9 for k in ("lower","upper")),
                      "Changed bounds")
                checks += 1
        task, a, b, _ = methods[0]
        submit(task, a, b, b, "partial-fallback.json", False)
        lines = a.read_text("utf8").splitlines()
        for i, bad in enumerate((lines[1], lines[1].replace("Z", "+01:00"), lines[1].rsplit(",",1)[0]+",nan")):
            file = folder/f"bad-{i}.csv"
            raw = [lines[0], lines[1], bad] if not i else [lines[0], bad]
            file.write_text("\n".join(raw)+"\n", encoding="utf8")
            submit(task, file, b, None, f"bad-{i}.json", False)
        empty = folder/"empty.csv"
        empty.write_text(lines[0]+"\n", encoding="utf8")
        report = submit(task, empty, empty, None, "abstain.json")
        check(report["common"]["n"] == 0 and report["common"]["gap"] is None, "Empty overlap")
        for item in report["policies"].values():
            check(item["unrestricted"]["lower"] == item["unrestricted"]["upper"] == 0.,
                  "Identical service policies")
    return dict(controls=checks, rejected=4, empty_overlap=1)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--run", type=Path, required=True)
    print(test(p.parse_args().run))
