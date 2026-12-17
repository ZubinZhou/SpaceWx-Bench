"""Run with python -m spacewx.paired.test after extracting the starter."""

import csv, json, tempfile
from pathlib import Path
from .cli import compare, submit, issue, options, write, replay, check


def reject(fn, *args):
    try:
        fn(*args)
    except ValueError:
        return
    raise AssertionError("Accepted invalid data")


def tests(root):
    compare(root / "paper", paper=True)
    check(replay(root / "paper") == 9, "Missing result")
    trace = next((root / "paper").glob("*-min.csv"))
    trace.write_bytes(trace.read_bytes() + b"x")
    reject(replay, root / "paper")
    for task, year, clock, second in [
        ("KP", "2026", "wmo", "half"),
        ("D6", "2025", "header", "midpoint"),
    ]:
        data = issue(task, year, clock)
        features, form = options(task, data)
        check(
            all("prediction" not in f and "kp_ge_5" not in f and "flux" not in f for f in features),
            "Outcome in features",
        )
        f = root / (task + ".csv")
        write(f, form)
        r = compare(root / task, task, year, clock, second=second, submission=f)["records"][0]
        check(r["minimum"] == r["maximum"] == 0 and replay(root / task) == 1, "Identical model")
        for i, v in enumerate(
            [
                form[:-1],
                form[::-1],
                [dict(form[0], prediction="nan"), *form[1:]],
                [dict(form[0], prediction=-1), *form[1:]],
            ]
        ):
            wrong = root / (task + str(i) + ".csv")
            write(wrong, v)
            reject(submit, task, data, wrong)
    r = compare(root / "radio", "D6", cap=98, second="persistence")["records"][0]
    check(abs(r["minimum"] - 3825 / 5886) < 1.0e-9, "History dependency")
    for s, val in [(2, 0.28590), ("free", -0.296506)]:
        r = compare(root / str(s), year="2026", segments=s)["records"][0]
        check(abs(r["minimum"] - val) < 1.0e-5, "Second period")
    print("Paper, traces, custom states, invalid inputs and second period OK")


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as folder:
        tests(Path(folder))
