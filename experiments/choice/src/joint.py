"""One CSV contract for ranking, joint event bounds and direct replay."""

import functools
import importlib.util
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
from types import SimpleNamespace

from common import HERE, ROOT, load, need, np, save, sha, write
from metrics import cutoff, outcomes, panel, runs, scores
from scan import count_by_runs

BOUNDARY = ROOT / "experiments/boundary"
BANK = HERE / "bank"
spec = importlib.util.spec_from_file_location("warning_tables", BOUNDARY / "build.py")
builder = importlib.util.module_from_spec(spec)
spec.loader.exec_module(builder)
RULES = [
    "continuous_any",
    "continuous_first",
    "quiet24_any",
    "quiet24_first",
    "all_four",
    "all_24",
]
SETTINGS = [
    dict(multiplier=s, notice_h=n, rule=r)
    for s in builder.SCALES
    for n in (12, 24)
    for r in RULES[:4]
]


def compiler(folder, cxx=None):
    """Compile only the two audited local source files. No user code is loaded."""
    for name in ["calendar.hpp", "paired.hpp", "joint.cpp"]:
        shutil.copyfile(BOUNDARY / name, folder / name)
    exe = folder / ("joint.exe" if sys.platform == "win32" else "joint")
    cxx = cxx or (shutil.which("cl") if sys.platform == "win32" else None) or shutil.which("c++")
    need(
        cxx,
        "Exact search needs C++17 (Visual Studio developer shell or c++). "
        "For replay only use joint --panel PANEL --lost FILE_IDS.",
    )
    if Path(cxx).stem.lower() == "cl":
        cmd = [cxx, "/nologo", "/O2", "/std:c++17", "/EHsc", "joint.cpp"]
    else:
        cmd = [cxx, "-O3", "-std=c++17", "joint.cpp", "-o", exe.name]
    result = subprocess.run(cmd, cwd=folder, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    need(
        result.returncode == 0,
        "C++ build failed: " + result.stdout.decode(errors="replace")[-900:],
    )
    return exe


@functools.lru_cache(None)
def controls():
    path = ROOT / "paper/Choice.html"
    need(sha(path) == load(BOUNDARY / "inputs.json")["paper/Choice.html"], "Replay digest")
    return json.loads(path.read_text("utf8").split("const bank=")[1].split(";", 1)[0])


def make(d, q, service, roster, limit=2):
    """Pack the tested service first. Every supplied entry joins every roster."""
    outcomes(d)
    j = d.models.index(service)
    perm = [j] + [k for k in range(d.m) if k != j]
    names = [d.models[k] for k in perm]
    ref = None
    if roster == "paper":
        need(d.name in ("fixed-year25", "fixed-year26"), "Five rosters require the fixed tests")
        ref = controls()[d.name[-2:]]
        need(
            np.array_equal(d.kp[: d.t], ref["y"]) and np.array_equal(d.slots, ref["slots"]),
            "Mismatched calendar",
        )
        names += ["frequency", "ridge", "logit"]
    order = [
        list(range(d.m)) + [d.m + i - 6 for i in a] for a in (builder.ROSTERS if ref else [[]])
    ]
    rows = []
    flag = d.p[:, :, j] > q[d.lead // 24 - 1, j][:, None]
    loss = np.rint((d.p[:, :, perm] - d.y[:, None, None]) ** 2 * 1e10).astype("i8") * 2
    loss[:, :, 0] += flag
    for i, ids in enumerate(d.ids):
        row = []
        for k in [*range(int(d.length[i])), 4]:
            key = int(ids[k]) if k < 4 else -1
            line = [key] + loss[i, k].tolist()
            if ref:
                old = ref["options"][i][len(row)]
                need(old[0] == key, "Different backup order")
                line.extend(old[-3:])
            row.append(line)
        rows.append(row)
    data = dict(
        name=d.name,
        n=d.t,
        cap=d.cap,
        slots=d.slots.tolist(),
        runs=limit,
        begin=str(d.target[0]),
        threshold=q[:, perm].tolist(),
        options=rows,
        y=d.kp[: d.t].tolist(),
        rosters=order,
        models=names,
        match=min(d.cap, 2 if "year25" in d.name else 4),
    )
    return data, {"ids": d.ids, "p": d.p[:, :, perm]}


def exact(d, data, bank, exe):
    """All extrema are followed by separate row and event replays."""
    builder.prepare(data, bank, exe.parent)
    lines = subprocess.check_output([exe], cwd=exe.parent, text=True).splitlines()
    summary = {"bounds": {}, "by_size": [], "group_masks": {}}
    cases = {}
    for line in lines:
        key, *tail = line.split()
        if key == "case":
            a, b, c, e, *x = map(int, tail[1:])
            cases[tail[0]] = dict(files=[*range(a, b + 1), *range(c, e + 1)], vector=x)
            continue
        v = list(map(int, tail))
        if key == "counts":
            fields = ["scanned", "ranked", "fixed", "no_new", "all24_no_new_two", "two_shared"]
            summary.update(zip(fields, v, strict=True))
        elif key == "bound":
            fields = [
                "max_fixed",
                "ties_fixed",
                "two_fixed",
                "max_no_new",
                "ties_no_new",
                "two_no_new",
                "min_changes_for_two",
            ]
            rec = dict(zip(fields, v[1:], strict=True))
            if rec["min_changes_for_two"] < 0:
                rec["min_changes_for_two"] = None
            summary["bounds"][RULES[v[0]]] = rec
        elif key == "group":
            summary["group_masks"][str(v[0])] = v[1]
        elif key == "score":
            summary.update(score_ties=v[0], score_net_range=v[1:])
        elif key == "curve":
            summary.update(joint_curve_0_to_8=v[:9], joint_unrestricted=v[9])
        elif key == "length":
            summary["by_size"].append(
                dict(
                    files=v[0],
                    feasible=v[1],
                    max_net=v[2],
                    max_delta_brier_x1000=v[3] / d.den,
                    score_ties=v[4],
                    score_net_range=v[5:],
                )
            )
        else:
            raise ValueError("Unknown output")
    counts = count_by_runs(d.n, d.cap, d.cuts)[:, : data["runs"] + 1]
    need(summary["scanned"] == int(counts.sum()), "Independent list count")
    need(sum(r["feasible"] for r in summary["by_size"]) == summary["fixed"], "Fixed count")
    result = detail(d, data, bank, cases)
    verify(summary, result["cases"])
    result.update(summary)
    return result


def detail(d, data, bank, cases):
    checked = {"intact": dict(files=[]), **cases}
    unique, original = {}, {}
    for name, row in checked.items():
        key = tuple(row["files"])
        original[name] = unique.setdefault(key, name)
        if "vector" in row:
            need(runs(d, key) <= data["runs"], "Run count")
            if name != original[name]:
                need(
                    row["vector"] == checked[original[name]].get("vector", [0] * 41),
                    "Repeated deltas",
                )
    result = builder.replay(data, bank, {k: checked[k] for k in unique.values()})
    for key, value in original.items():
        result["cases"][key] = result["cases"][value]
    result.update(
        panel=d.name,
        service=data["models"][0],
        cap=d.cap,
        runs=data["runs"],
        models=data["models"],
        rosters=[[data["models"][i] for i in r] for r in data["rosters"]],
        cutoffs=[float(q[0]) for q in data["threshold"]],
        schedule_targets=d.t,
    )
    return result


def verify(s, cases):
    def net(row, k):
        if k < 4:
            return row["net"][k]
        return min(row["net"][: 4 if k == 4 else 24])

    for k, rule in enumerate(RULES):
        b = s["bounds"][rule]
        scales = 3 if k == 5 else 1
        for kind, field in (("fixed", "changed"), ("no_new", "added")):
            ex = cases[kind + "_" + str(k)]
            assert net(ex, k) == b["max_" + kind] and not any(ex[field][:scales])
        if b["min_changes_for_two"] is not None:
            ex = cases["min_change_" + str(k)]
            assert net(ex, k) >= 2 and max(ex["changed"][:scales]) == b["min_changes_for_two"]
    assert ("shared" in cases) == bool(s["two_shared"])
    assert sum(s["group_masks"].values()) == s["all24_no_new_two"]
    assert (
        sum(v for z, v in s["group_masks"].items() if int(z).bit_count() >= 2) == s["two_shared"]
    )
    if "shared" in cases:
        ex = cases["shared"]
        assert min(ex["net"]) >= 2 and not any(ex["added"]) and len(ex["common"]) >= 2
    sizes = [r["files"] for r in s["by_size"] if r["max_net"] >= 2]
    assert bool(sizes) == ("shortest" in cases)
    if sizes:
        assert (
            len(cases["shortest"]["files"]) == len(cases["same_size_score"]["files"]) == min(sizes)
        )
        assert cases["shortest"]["net"][0] >= 2
    assert s["score_net_range"][0] <= cases["score"]["net"][0] <= s["score_net_range"][1]


def export(folder, result, d, q):
    """Write absolute and relative quantities side by side, plus audit trails."""
    home = folder / result["panel"]
    home.mkdir()
    save(home / "report.json", result)
    if "comparison" in result:
        save(home / "comparison.json", result["comparison"])
    base = result["cases"]["intact"]
    decisions = []
    labels = []
    changes = []
    trace = []
    service = result["service"]
    m = d.models.index(service)
    for k, r in result["cases"].items():
        ids = r["files"]
        labels.append(
            dict(
                case=k,
                files=" ".join(map(str, ids)),
                rank_ok=int(r["ranks_preserved"]),
                intact=base["timely"][0],
                remaining=r["timely"][0],
                net=r["net"][0],
                false_changed=r["changed"][0],
                false_added=r["added"][0],
                brier_x1000=r["brier_x1000"][service],
                delta=r["delta_brier_x1000"],
                false_hours_merged=r["false_hours"],
                false_hours_sum=sum(r["false_hours_by_lead"]),
            )
        )
        changes.extend(dict(case=k, **row) for row in r["false_changes"])
        for i, setting in enumerate(SETTINGS):
            decisions.append(
                dict(
                    case=k,
                    **setting,
                    intact=base["timely"][i],
                    remaining=r["timely"][i],
                    net=r["net"][i],
                    lost=" ".join(r["lost"][i]),
                    gained=" ".join(r["gained"][i]),
                    false_changed=r["changed"][i // 8],
                    false_added=r["added"][i // 8],
                )
            )
        want = set(ids)
        for row in np.flatnonzero(np.isin(d.ids[:, 0], ids)):
            j = next((h for h, x in enumerate(d.ids[row]) if x >= 0 and int(x) not in want), 4)
            old = d.ids[row, 0]
            new = int(d.ids[row, j]) if j < 4 else -1
            h = int(d.lead[row])
            trace.append(
                dict(
                    case=k,
                    issue=d.issue[row],
                    lead=h,
                    target=d.target[row],
                    original=int(old),
                    original_slot=d.slots[old],
                    backup=new,
                    backup_slot=d.slots[new] if new >= 0 else "Base",
                    threshold=q[h // 24 - 1, m],
                    before=d.p[row, 0, m],
                    after=d.p[row, j, m],
                    positive=int(d.y[row]),
                )
            )
    write(home / "cases.csv", labels)
    write(home / "events.csv", decisions)
    for file, items, header in [
        (
            "fallback.csv",
            trace,
            "case,issue,lead,target,original,original_slot,backup,backup_slot,threshold,before,after,positive",
        ),
        ("false.csv", changes, "case,lead_h,target,action"),
    ]:
        if items:
            write(home / file, items)
        else:
            (home / file).write_bytes((header + "\n").encode())
    if "bounds" in result:
        write(home / "by_size.csv", result["by_size"])
    return labels


def run(a, panels, digest, folder):
    from joint_report import render

    need(__debug__ and sys.byteorder == "little", "Use Python without -O on a little-endian host")
    need(not folder.exists(), "Use a fresh output folder")
    manual = getattr(a, "lost", None)
    which = getattr(a, "panel", None)
    need((which is None) == (manual is None), "Supply --panel and --lost together")
    valid = outcomes(panels[0])
    q = cutoff(valid)
    nominal = scores(valid, [])[0]
    choice = valid.models[int(nominal.argmin())]
    service = a.service or ("entry" if digest else "linear")
    if service == "selected":
        service = choice
    need(service in valid.models, "An entry requires --predictions or --demo")
    if a.compare:
        need(manual is None, "For --compare use exact search without --lost")
        need(
            a.compare in valid.models and a.compare != service,
            "Choose a different available service",
        )
    tests = panels[1:]
    if which is not None:
        tests = [d for d in tests if d.name == which]
        need(len(tests) == 1, "Choose a test panel in this policy")
        t = tests[0]
        need(
            len(manual) == len(set(manual))
            and all(0 <= k < t.n for k in manual)
            and len(manual) <= t.cap
            and runs(t, manual) <= a.runs,
            "Use distinct eligible file IDs within the file and run limits",
        )
    roster = ("paper" if a.policy == "fixed" else "core") if a.roster == "auto" else a.roster
    need(roster == "core" or a.policy == "fixed", "Use --roster core for the rolling panel")
    # Label-free predictions are validated before fitting the operating point.
    # The decision record is written before evaluating any test outcome here.
    seal = dict(
        validation=valid.name,
        policy=a.policy,
        models=valid.models,
        selection=choice,
        comparison="core plus supplied model" if digest else "core",
        service=service,
        compare=a.compare,
        thresholds=q.tolist(),
        brier=(nominal / valid.den).tolist(),
        roster=roster,
        submission_sha256=digest,
        targets_sha256=sha(HERE / "data/targets.csv.gz"),
        forecast_sha256={d.name: sha(BANK / (d.name + ".npz")) for d in panels},
        rules=SETTINGS,
        runs=a.runs,
    )
    folder.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=folder.parent) as tmp:
        work = Path(tmp)
        exe = compiler(work, a.cxx) if manual is None else None
        dest = work / "results"
        dest.mkdir()
        save(dest / "validation.json", seal)
        output = []
        summary = []
        for d in tests:
            data, bank = make(d, q, service, roster, a.runs)
            if manual is None:
                z = exact(d, data, bank, exe)
            else:
                z = detail(d, data, bank, {"replay": dict(files=sorted(manual), manual=True)})
            if a.compare:
                from paired import together

                z["comparison"] = together(
                    [(k, d, q, k, roster) for k in [service, a.compare]], exe, a.runs
                )
            export(dest, z, d, q)
            output.append(z)
            if manual is None:
                for rule, j in enumerate(RULES):
                    b = z["bounds"][j]
                    n = z["hits"][rule] if rule < 4 else None
                    summary.append(
                        dict(
                            panel=d.name,
                            service=service,
                            rule=j,
                            intact=n,
                            remaining_fixed=n - b["max_fixed"] if n is not None else None,
                            remaining_no_new=n - b["max_no_new"] if n is not None else None,
                            **b,
                        )
                    )
                m = z["bounds"][RULES[0]]
                print(
                    d.name,
                    service,
                    "intact",
                    z["hits"][0],
                    "max loss with fixed false alerts",
                    m["max_fixed"],
                    "with none added",
                    m["max_no_new"],
                )
        if summary:
            write(dest / "summary.csv", summary)
        (dest / "index.html").write_text(render(seal, output), encoding="utf8")
        need(not folder.exists(), "Output already exists")
        dest.rename(folder)
    print("Open", folder / "index.html")


def command(a, issue, prepare, example, schedule):
    if a.demo:
        with tempfile.TemporaryDirectory() as tmp:
            data = Path(tmp) / "data"
            path = Path(tmp) / "example.csv"
            prepare(SimpleNamespace(policy=a.policy, out=data))
            example(SimpleNamespace(data=data, out=path))
            panels, digest = issue(path, a.policy)
    elif a.predictions:
        panels, digest = issue(a.predictions, a.policy)
    else:
        panels = [panel(BANK, k) for k in schedule(a.policy)]
        digest = None
    run(a, panels, digest, a.out)
