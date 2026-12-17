"""Fast offline verification of the frozen forecasts, calendars, policies and example decisions."""

import math
from collections import defaultdict

from common import HERE, VALID, load, need, np, read, sha
from metrics import alert_fields, cutoff, outcomes, panel, position, runs, scores, truth
from replay import table
from scan import count_by_runs
from seventh import add


def files():
    pins = HERE / "SHA256SUMS"
    entries = {
        k: h for h, k in (r.split("  ", 1) for r in pins.read_text(encoding="utf8").splitlines())
    }
    data = {"DESIGN.md", "EXTENSIONS.md", "OPERATING.md"} | {
        p.relative_to(HERE).as_posix()
        for folder in ["bank", "results", "data"]
        for p in (HERE / folder).iterdir()
        if p.is_file() and not p.name.startswith(".")
    }
    need(set(entries) == data, "Frozen file inventory differs")
    for k, h in entries.items():
        need(sha(HERE / k) == h, "Digest mismatch: " + k)
    return len(entries)


def protection_checks(bank, res, seal, seventh):
    proof = load(res / "protection.json")
    n = 0
    for r in read(res / "protection.csv"):
        name = r["panel"]
        d = outcomes(panel(bank, name))
        family = name.split("-")[0]
        if r["roster"] == "7":
            add(d)
            q = np.array(seventh[family]["thresholds"])
        else:
            q = np.array(seal[family]["thresholds"]["5"])

        def ids(key):
            return set(map(int, r[key].split()))

        rank, cover, joint = map(ids, ("rank_ids", "warning_ids", "both_ids"))
        mask = ids("index")
        need(
            not mask.intersection(rank) and len(mask) <= d.cap and runs(d, mask) <= 2,
            "protected files",
        )
        b, _, p = scores(d, mask)
        old = d.models.index(r["old"])
        j = d.models.index(r["service"])
        need(int(np.argmin(b)) == old and np.sum(b == b[old]) == 1, "protected rank")
        h = alert_fields(d, d.p[:, 0], q, combined=True).hit[0, :, j]
        after = alert_fields(d, p, q, combined=True).hit[0, :, j]
        need(
            int((h & ~after).sum()) == int(r["worst_lost"]) and int(after.sum()) == int(r["after"]),
            "warning replay",
        )
        entry = proof[name + "-" + r["roster"] + "-" + r["service"]]
        for z in entry["local"]:
            need(
                bool(cover.intersection(z))
                and bool(joint.intersection(z))
                and runs(d, set(z)) <= 2
                and len(z) <= d.cap,
                "warning set",
            )
        for key, limit in [("disjoint", len(cover)), ("joint_disjoint", len(joint))]:
            packed = entry[key]
            need(
                len(packed) <= limit
                and sum(map(len, packed)) == len(set(i for z in packed for i in z)),
                "packing",
            )
        n += 1
    need(n == len(proof), "protection records")
    print("Verified", n, "protection examples")


def main():
    n = files()
    res = HERE / "results"
    bank = HERE / "bank"
    seal = load(res / "seal.json")
    need(
        sha(HERE / "DESIGN.md") == seal["design"] and sha(bank / "pins.json") == seal["pins"],
        "plan or bank",
    )
    menu = load(res / "lists.json")
    rows = read(res / "validation.csv") + read(res / "front.csv")
    replay = {(r["panel"], r["case"], r["model"]): r for r in read(res / "replay.csv")}
    metadata = defaultdict(list)
    for r in read(HERE / "data/clocks.csv"):
        metadata[r["panel"]].append(r)
    total = 0
    forecasts = load(bank / "pins.json")
    for path in forecasts:
        name = path[:-4]
        d = outcomes(panel(bank, name))
        counts = int(count_by_runs(d.n, d.cap, d.cuts).sum())
        if not d.legacy:
            evidence = metadata[name]
            need([r["file"] for r in evidence] == list(d.files), "release order")
            times = np.array([r["eligible_utc"] for r in evidence])
            need(np.all((d.ids < 0) | (times[d.ids] <= d.issue[:, None])), "release past issue")
            for r in evidence:
                use = max(r["scheduled_utc"], r["printed_utc"])
                if name.endswith(("-modified", "-wmo")):
                    use = max(use, r["evidence_utc"])
                need(r["eligible_utc"] == use <= r["first_link_utc"], "availability clock")
                if r["retained_before_utc"]:
                    need(r["evidence_utc"] < r["retained_before_utc"], "retention cutoff")
            need(
                np.allclose(d.seed.mean(-1), d.p[:, :, 3:5], atol=1.0e-15, rtol=0),
                "seed probability mean",
            )
        full = [
            z
            for z in rows
            if z["panel"] == name and z["roster"] == "6" and z["clock_rule"] == "strict"
        ]
        brier = [z for z in full if z["score"] == "brier"]
        need(len(brier) == 6 and all(int(z["total"]) == counts for z in full), "strict list count")
        # Ordinary floating-point scores, computed without the integer solver.
        baseline = (
            np.mean(
                [np.mean((d.p[d.lead == h, 0] - d.y[d.lead == h, None]) ** 2, 0) for h in [24, 48]],
                0,
            )
            * 1000
        )
        for j, r in enumerate(brier):
            need(
                d.models[j] == r["model"] and abs(float(r["nominal"]) - baseline[j]) <= 5.01e-8,
                "nominal score",
            )
        if d.legacy:
            continue
        policy = seal[name.split("-")[0]]
        if name in VALID.values():
            need(policy["validation"] == name, "choice calendar")
            for rate, q in policy["thresholds"].items():
                need(np.array_equal(cutoff(d, int(rate)), q), "threshold")
            for field, chosen in policy["choice"].items():
                metric = "cost3" if field.startswith("alert") else "brier"
                key = field.split("_")[-1]
                opt = min((r for r in full if r["score"] == metric), key=lambda r: float(r[key]))
                need(opt["model"] == chosen, "validation policy")
            continue
        for bad in [[-1], [d.n], [0, 0]]:
            try:
                position(d, bad)
            except ValueError:
                pass
            else:
                raise ValueError("invalid list accepted")
        for case, mask in menu[name].items():
            if case != "archive":
                need(len(mask) <= d.cap and runs(d, set(mask)) <= 2, "outside constraints")
            data, _ = table(d, np.asarray(policy["thresholds"]["5"]), mask)
            for row in data:
                ref = replay[name, case, row["model"]]
                for key, col in [
                    ("brier_x1000", "brier"),
                    ("brier_rank", "rank"),
                    ("timely24", "hit24"),
                    ("timely48", "hit48"),
                    ("either", "either"),
                    ("false_runs", "false"),
                    ("false_hours", "hours"),
                    ("cost3", "cost"),
                    ("merged_false_runs", "unique_false"),
                    ("merged_false_h", "unique_h"),
                ]:
                    need(
                        math.isclose(row[key], float(ref[col]), abs_tol=1.0e-11, rel_tol=0),
                        f"{name} {case} {key}",
                    )
                total += 1
    need(total == len(replay), "incomplete replay")
    policy = load(res / "alarm_selection.json")
    reference = load(res / "operating.json")
    need(
        reference["plan"] == sha(HERE / "OPERATING.md") and reference["bank"] == seal["pins"],
        "direct reference policy",
    )
    need(
        policy["protocol"] == sha(HERE / "EXTENSIONS.md")
        and policy["pins"] == seal["pins"]
        and policy["forecast"] == sha(HERE / "data/histogram.npz"),
        "alarm budget seal",
    )
    examples = {(r["panel"], r["case"], r["model"]): r for r in read(res / "seventh_examples.csv")}
    seventh = load(res / "seventh.json")
    extra = 0
    for name, lists in load(res / "seventh_lists.json").items():
        d = outcomes(add(panel(bank, name)))
        family = name.split("-")[0]
        q = np.asarray(seventh[family]["thresholds"])
        need(np.array_equal(q[:, :6], seal[family]["thresholds"]["5"]), "threshold change")
        if name in VALID.values():
            need(np.array_equal(cutoff(d), q), "example threshold")
        for tag, idx in lists.items():
            values, _ = table(d, q, idx)
            for r in values:
                ref = examples[name, tag, r["model"]]
                need(
                    abs(r["brier_x1000"] - float(ref["brier"])) < 1.0e-11
                    and int(ref["either"]) == r["either"]
                    and int(ref["rank"]) == r["brier_rank"],
                    "roster replay",
                )
                extra += 1
    need(extra == len(examples), "incomplete seventh roster")
    protection_checks(bank, res, seal, seventh)
    print("Verified", extra, "additional decisions in the seven-service comparison")
    print(
        "Verified",
        n,
        "files,",
        len(forecasts),
        "panels,",
        len(truth()),
        "distinct targets,",
        total,
        "service replays",
    )


if __name__ == "__main__":
    main()
