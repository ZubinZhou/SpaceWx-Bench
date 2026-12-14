"""Time, row identity, vintage and partial-submission tests for the three update tracks."""

import argparse
import csv
import importlib.util
import json
from pathlib import Path
import sys

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1] / "experiments"


def module(folder, name):
    p = ROOT / folder
    sys.path.insert(0, str(p))
    spec = importlib.util.spec_from_file_location(folder + "_" + name, p / (name + ".py"))
    result = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(result)
    return result


def run(out):
    out.mkdir(parents=True, exist_ok=False)
    kp = module("kp", "evaluate")
    build = module("kp", "build")
    revision = module("revision", "submit")
    score = module("revision", "score")
    ep = module("epochs", "submit")
    fit = module("epochs", "fit")
    early = module("epochs", "evaluate")
    bridge = module("epochs", "deadlines")
    passed = []

    def check(test, message):
        if not test:
            raise AssertionError(message)
        passed.append(message)

    def reject(fun, message):
        try:
            fun()
        except (ValueError, RuntimeError, csv.Error):
            passed.append(message)
            return
        raise AssertionError("No rejection " + message)

    def payload(columns, rows):
        path = out / ("submission-" + str(len(passed)) + ".csv")
        with path.open("x", newline="", encoding="utf8") as f:
            w = csv.writer(f)
            w.writerow(columns)
            w.writerows(rows)
        return path

    # Direct nominal deadlines, delayed archives and conflicting clocks.
    x = np.array([[[1.0, 3.0, 7.0, 8.0], [np.nan, 4.0, 6.0, 9.0]]])
    stamp = np.broadcast_to(np.array([1, 2, 3, 4]), x.shape).copy()
    ready = stamp.copy()
    ready[0, 0] = [1, 3, 4, 5]
    ready[0, 1] = [1, 4, 5, 6]
    direct, s, used = kp.policy(x, ready, stamp)
    check(
        s.tolist() == [[[1.0, 1.0, 3.0, 7.0], [2.0, 2.0, 2.0, 4.0]]],
        "Late files enter at a later deadline only",
    )
    check(used.tolist() == [[[0, 0, 1, 2], [-1, -1, -1, 1]]], "A missing copy never crosses bins")
    future = x.copy()
    future[:, :, 3] = 0
    check(
        np.array_equal(s[:, :, :3], kp.policy(future, ready, stamp)[1][:, :, :3]),
        "Later update perturbation",
    )
    check(np.isfinite(direct).sum() == 1, "Direct and complete differ")
    sub = ["scheduled_utc", "target_utc", "issued_utc", "prediction"]
    slot, target = kp.schedule().iloc[0].tolist()
    r = [slot, target, slot, "3.3"]
    k = lambda rows, columns=sub: kp.external(payload(columns, rows))
    check(np.isfinite(k([r])[0]).sum() == 1, "Partial Kp submission")
    check(np.isnan(k([])[0]).all(), "Empty Kp file is all abstentions")
    for name, rows in [
        ("duplicate", [r, r]),
        ("off-grid", [["2022-12-30T00:20:00Z", target, slot, 1]]),
        ("at target", [[slot, target, target, 1]]),
        ("wrong zone", [[slot, target, slot[:-1], 1]]),
        ("pre-cycle", [[slot, target, "2022-12-29T12:30:00Z", 1]]),
        ("NaN", [r[:3] + ["NaN"]]),
        ("negative", [r[:3] + ["-1"]]),
        ("underflow", [r[:3] + ["-1e-400"]]),
        ("rounding", [r[:3] + ["9.00000000000000001"]]),
        ("high", [r[:3] + ["10"]]),
        ("extra column", [r + ["leak"]]),
    ]:
        reject(lambda: k(rows), "Kp " + name)
    reject(lambda: k([r], sub[::-1]), "Kp header")
    # A synthetic bulletin crossing New Year. No original text is copied.
    bulletin = (
        ":Issued: 2024 Dec 31 0030 UTC\nNOAA Kp index breakdown sample 2025\nDec 31 Jan 01 Jan 02\n"
        + "".join(f"{3 * j:02d}-{(3 * j + 3) % 24:02d}UT 0.00 1.33 4.67 (G1)\n" for j in range(8))
    )
    parse = lambda data: build.bulletin("202412310030three_day_forecast.txt", data.encode("ascii"))
    check(
        list(parse(bulletin)[1].values()) == [[4] * 8, [14] * 8],
        "Non-target column ignored and thirds decoded",
    )
    for name, bad in [
        ("year", bulletin.replace("2025", "2024")),
        ("day", bulletin.replace("Jan 02", "Jan 03")),
        ("bin", bulletin.replace("00-03", "03-06")),
        ("code", bulletin.replace("1.33", "1.11")),
        ("double issue", bulletin + bulletin.splitlines()[0]),
    ]:
        reject(lambda: parse(bad), "Bulletin " + name)
    # Identical issue and target strings mean different concepts for entry and point forecasts.
    key = next(ep.clock("recent", "entry"))
    check(key[0] == key[1] and key[2] == "24", "Entry window starts at issue")
    check(next(ep.clock("recent", "Dst"))[1] != key[1], "Dst is a point at +24")
    load = lambda rows: ep.load(payload(ep.HEADER, rows), "recent", "entry")
    a = [*key, 0.5]
    check(np.isfinite(load([a])).sum() == 1, "One valid entry probability")
    for name, rows in [
        ("duplicate", [a, a]),
        ("over one", [[*key, 1.01]]),
        ("negative", [[*key, -0.01]]),
        ("precision", [[*key, "1.00000000000000001"]]),
        ("underflow", [[*key, "-1e-400"]]),
        ("separator", [[*key, "0.0_5"]]),
        ("infinite", [[*key, "inf"]]),
        ("empty", [[*key, ""]]),
        ("incorrect lead", [[key[0], key[1], 48, 0.5]]),
    ]:
        reject(lambda: load(rows), "Probability " + name)
    dst = np.zeros(240)
    dst[[35, 59, 84, 108, 133]] = -50
    check(
        np.flatnonzero(fit.entry_hours(dst)).tolist() == [35, 84, 133],
        "Entry needs 24 clear prior hours",
    )
    ix = np.array([108, 109, 110, 133, 134])
    check(
        fit.label("entry", ix, 24, dst, dst).tolist() == [0, 0, 1, 1, 0],
        "Windows are half-open and include issue",
    )
    reject(lambda: fit.label("Kp", np.array([70]), 24, dst, dst), "Invalid Kp issue")
    reject(lambda: fit.label("Dst", np.array([216]), 24, dst, dst), "Missing final hour")
    raw = np.arange(120 * 5, dtype=float).reshape(120, 5)
    feature = lambda: fit.features(0, raw, np.array([60]))
    old = feature()
    raw[59:] = 1.0e6
    check(np.array_equal(old, feature()), "Future input perturbation")
    raw[58, 0] += 15
    check(not np.array_equal(old, feature()), "Positive control for last allowed hour")
    # Fixed-target vintage selection with a prior-year issue.
    t = pd.Timestamp("2025-01-03T00:00:00Z")
    w = pd.DataFrame(
        dict(
            task=["Dst"] * 3,
            issue_utc=[(t - pd.Timedelta(hours=i)).isoformat() for i in (24, 48, 72)],
            target_utc=["2025-01-03T00:00:00Z"] * 3,
            lead=[24, 48, 72],
            strict=[np.nan, 3.0, 6.0],
            base=[1.0, 1.0, 1.0],
            constant=[2.0] * 3,
            current=[1.0] * 3,
            flex=[5.0] * 3,
            group=["x"] * 3,
        )
    )
    check(
        score.policies(w).carry.item() == 3 and early.policy(w).stale.item() == 3,
        "Latest eligible vintage",
    )
    w.loc[1, "strict"] = np.nan
    check(
        score.policies(w).carry.item() == 6 and early.policy(w).stale.item() == 6,
        "Earlier fit retained",
    )
    w.loc[2, "target_utc"] = "2025-01-04T00:00:00Z"
    check(score.policies(w).carry.item() == 1, "Different target cannot be borrowed")
    w.loc[2, "target_utc"] = "2025-01-03T00:00:00Z"
    w.loc[2, "issue_utc"] = w.loc[0, "issue_utc"]
    reject(lambda: score.policies(w), "Equal time is not earlier")
    reject(lambda: early.policy(w), "Rolling time order")
    cols = revision.HEADER
    frame = pd.DataFrame({"issue_utc": [slot], "target_utc": [target]})
    revision_input = lambda rows: revision.entry(frame, payload(cols, rows))
    check(np.isnan(revision_input([])[0]), "Registered abstention")
    v = [slot, target, 2.0]
    for name, rows in [
        ("duplicate", [v, v]),
        ("off grid", [[target, slot, 3]]),
        ("unsafe", [[slot, target, "1e300"]]),
        ("underflow", [[slot, target, "1e-400"]]),
        ("nondecimal", [[slot, target, "1_2"]]),
        ("nonfinite", [[slot, target, "nan"]]),
    ]:
        reject(lambda: revision_input(rows), "Registered " + name)
    u = pd.DataFrame(
        dict(
            target_utc=["t", "t"],
            scheduled_utc=["a", "b"],
            issued_utc=["a", "c"],
            modified_utc=["d", "c"],
            cycle=[1, 2],
            kp_thirds=[6, 15],
        )
    )
    one = pd.DataFrame(dict(target_utc=["t"], issue_utc=["b"]))
    check(
        bridge.match(one, u, "header").bulletin.item() == 2,
        "Use earlier bulletin before publication",
    )
    check(
        bridge.match(one, u, "modified").bulletin.isna().item(), "Do not use late archive revision"
    )
    check(
        bridge.match(one.assign(issue_utc="0"), u, "header").structural.item(), "No scheduled cycle"
    )
    d = pd.DataFrame(
        dict(
            task=["psp", "psp"],
            group=["g", "g"],
            truth=[np.nan, np.nan],
            issue_utc=["a", "b"],
            target_utc=["u", "u"],
            lead=[24, 48],
            x=[250.0, 500.0],
            y=[500.0, 250.0],
        )
    )
    bounds = score.bounds(d, "x", "y", True)
    check(
        bounds["upper"] == bounds["lower"] == 0 and bounds["separate_upper"] > 0,
        "One physical unknown",
    )
    doc = dict(status="passed", count=len(passed), cases=passed)
    (out / "report.json").write_bytes((json.dumps(doc, indent=2) + "\n").encode())
    print(len(passed), "input, clock and support checks passed")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("out", type=Path)
    run(p.parse_args().out)
