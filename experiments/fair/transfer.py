"""Measure simultaneous Kp and flare losses on the actual union of linked files."""

import argparse, shutil, subprocess, sys, tempfile
from pathlib import Path
from comparison import (
    BASE,
    BANK,
    Calendar,
    Problem,
    Study,
    fit,
    outcomes,
    panel,
    need,
    np,
    save,
    write,
)
from flare import source, score
from dependence import dependence, influence
from common import dt


def build(tmp):
    for src in [BASE / "cross.cpp", BASE.parent / "boundary/calendar.hpp"]:
        shutil.copyfile(src, tmp / src.name)
    win = sys.platform == "win32"
    exe = tmp / ("cross.exe" if win else "cross")
    cmd = (
        ["cl", "/nologo", "/O2", "/std:c++17", "/EHsc", "cross.cpp"]
        if win and shutil.which("cl")
        else ["c++", "-std=c++17", "-O3", "cross.cpp", "-o", exe.name]
    )
    subprocess.run(cmd, cwd=tmp, check=True)
    return exe


def project(obj, cal):
    index = {f: i for i, f in enumerate(cal.files)}
    return Problem(
        cal.files,
        obj.gain,
        {tuple(index[obj.reports[j]] for j in k): v for k, v in obj.terms.items()},
    )


def scan(exe, cal, objectives):
    table = np.zeros((cal.n, 32, 2), dtype="int64")
    for j, obj in enumerate(objectives):
        for key, value in obj.terms.items():
            need(key[-1] - key[0] <= 4, "local width")
            mask = sum(1 << (key[-1] - k) for k in key)
            table[key[-1], (np.arange(32) & mask) == mask, j] -= value
    gap = " ".join(str(int(i in cal.cuts)) for i in range(cal.n))
    data = f"{cal.n} {cal.cap}\n{gap}\n" + " ".join(map(str, table.ravel()))
    rows = []
    cases = {}
    names = "size runs count kp_down flare_down both_down kp_loss_sum flare_loss_sum kp_max flare_max".split()
    for line in subprocess.check_output([exe], input=data, text=True).splitlines():
        key, *values = line.split()
        v = list(map(int, values))
        if key == "row":
            rows.append(dict(zip(names, v, strict=True)))
        else:
            r, a, b, c, d = v
            cases[r] = list(range(a, b + 1)) + list(range(c, d + 1))
    need(sum(r["count"] for r in rows) == cal.size, "calendar count")
    for j, k in enumerate(["kp_max", "flare_max"]):
        obj = objectives[j]
        need(max(r[k] for r in rows) == obj.gain - cal.optimum(obj)[0], "independent DP")
    for r in [1, 2]:
        sizes = [x["size"] for x in rows if x["runs"] == r and x["both_down"]]
        need((not sizes and r not in cases) or (sizes and min(sizes) == len(cases[r])), "shortest")
    return rows, cases


def compare(exe, kp, flare, selected):
    views = [kp, flare]
    # Enforce one-to-one time and version mapping even at panel edges.
    links = [set(zip(s.calendar.slots, s.calendar.files)) for s in views]
    cal = Calendar(links[0] | links[1])
    models = ["linear", selected]
    objs = [project(s.obj[m]["hits"], cal) for s, m in zip(views, models)]
    rows, cases = scan(exe, cal, objs)
    proof = {}
    for r, ids in cases.items():
        dropped = [cal.files[i] for i in ids]
        details = []
        for s, m, obj in zip(views, models, objs):
            sub = [i for i, f in enumerate(s.calendar.files) if f in dropped]
            x = s.detail(m, sub)
            need(x["hits"] == obj.value(ids) < obj.gain, "common loss replay")
            details.append(dict(native_ids=sub, model=m, **x))
        proof[str(r)] = dict(ids=ids, files=dropped, kp=details[0], flare=details[1])
    return rows, dict(
        **cal.rules, sha256=cal.key, count=cal.size, shared=len(links[0] & links[1]), cases=proof
    )


def main(out):
    out.mkdir(parents=True, exist_ok=False)
    days, choice = score(source(), out)
    valid = outcomes(panel(BANK, "fixed-valid24"))
    q = fit(valid, 5, False)
    # Check the validation winner, independently of both test panels.
    base = Study(valid, q).summaries()
    need(min(base, key=lambda r: r["brier_x1000"])["model"] == "linear", "Kp validation")
    rows = []
    with tempfile.TemporaryDirectory() as tmp:
        exe = build(Path(tmp))
        details = []
        delete = []
        for y in ["2025", "2026"]:
            kp = Study(outcomes(panel(BANK, "fixed-year" + y[-2:])), q)
            tab, summary = compare(exe, kp, days[y], choice)
            summary["restoration"] = dependence(kp, days[y], choice, summary)
            events, groups = influence(kp)
            details.extend(events)
            delete.extend(groups)
            rows.extend(dict(year=y, **r) for r in tab)
            save(out / ("shared-" + y + ".json"), summary)
            print(
                y,
                summary["count"],
                summary["shared"],
                sum(r["both_down"] for r in tab),
                {k: v["ids"] for k, v in summary["cases"].items()},
            )
    write(out / "frequency.csv", rows)
    write(out / "events.csv", details)
    write(out / "leave_group.csv", delete)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    main(parser.parse_args().out)
