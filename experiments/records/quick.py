"""Small read-only check. No NumPy, network, installation or saved optimizer required."""

from pathlib import Path
import json
import sys
import zipfile
from datetime import date, timedelta

sys.path.insert(0, str(Path(__file__).resolve().parent))
from check_data import inputfiles, ledger
from records import HERE, sha, check, parse, load, check_lock

PIN = "dd6d1a4d1f69bd616feb8112d529f61397f38296cd5d8ba2961d2d11c67052bb"
D = timedelta(days=1)


def contents():
    check_lock()
    check(sha((HERE / "expected.json").read_bytes()) == PIN, "reference list")
    check(
        sha((HERE / "inputs.json").read_bytes()) == load(HERE / "seal.json")["inputs"],
        "input digests",
    )
    with zipfile.ZipFile(HERE / "inputs.zip") as source:
        data = load(HERE / "inputs.json")
        check(sorted(source.namelist()) == sorted(data), "input roster")
        for k, v in data.items():
            check(sha(source.read(k)) == v, k)
    expected = {
        a + "/" + k: h
        for a, items in load(HERE / "expected.json").items()
        if a != "offered"
        for k, h in items.items()
        if not k.startswith("adapter/") or k == "adapter/result.json"
    }
    expected["CREDIT.txt"] = sha((HERE / "CREDIT.txt").read_bytes())
    with zipfile.ZipFile(HERE / "tables.zip") as f:
        check(sorted(f.namelist()) == sorted(expected), "table index")
        files = {k: f.read(k) for k in expected}
        for k, h in expected.items():
            check(sha(files[k]) == h, k)
    return files


def at_most_two(single, double, k):
    """The interval ends with a survivor, one miss or two misses after a survivor."""
    zero = [0] * (k + 1)
    a = b = c = zero
    for x, y in zip(single, double, strict=True):
        end = a[:]
        for j in range(1, k + 1):
            end[j] = max(end[j], b[j - 1] + x)
            if j >= 2:
                end[j] = max(end[j], c[j - 2] + y)
        c, b, a = b, a, end
    return a


def core(files):
    """No emergency value or compiled terms enter the two-day case."""
    raw, new = inputfiles()
    peaks, _ = ledger(raw)
    z = {
        (
            date.fromisoformat(r["publishTime"][:10]),
            date.fromisoformat(r["forecastDate"]),
        ): int(r["demand"])
        for r in new
        if r["publishTime"][11:19] <= "18:00:00"
    }
    days = sorted({d for d, t in z if d.year >= 2022})
    cert = next(
        v
        for v in parse(files["years/same_loss.csv"])
        if v["scope"] == "main" and v["last_lead"] == "12"
    )
    lost = {date.fromisoformat(s) for s in cert["dates"].split("/")}
    budget = len(days) // 10
    check(
        lost <= set(days)
        and len(lost) <= budget
        and all(d - D not in lost or d - 2 * D not in lost for d in lost),
        "two-day cap",
    )
    single = []
    extend = []
    observed = initial = transient = permanent = 0
    for d in days:
        x = tail = 0
        for h in range(2, 13):
            t = d + h * D
            predictions = [z[d - i * D, t] for i in (0, 1, 2)]
            if t not in peaks:
                continue
            observed += 1
            today, yesterday, older = (abs(v - peaks[t][1]) for v in predictions)
            initial += yesterday - today
            transient += yesterday - (yesterday if d in lost else today)
            actual = (
                today if d not in lost else yesterday if d - D not in lost else older
            )
            permanent += yesterday - actual
            x += yesterday - today
            tail += older - today
        single.append(x)
        extend.append(tail)
    t_cost = at_most_two(single, [a + b for a, b in zip([0] + single, single)], budget)
    p_cost = at_most_two(single, [a + b for a, b in zip([0] + single, extend)], budget)
    check(
        (observed, transient * 2, permanent * 2, 2 * (initial - t_cost[-1]))
        == tuple(int(cert[k]) for k in ["scored", "T_here2", "P_here2", "T_low2"]),
        "common shock",
    )
    check(
        permanent == initial - p_cost[-1] < 0 < initial - t_cost[-1] <= transient,
        "signs",
    )
    return dict(
        observed=observed,
        missing=len(days) * 11 - observed,
        lost=len(lost),
        same_days_MW=[round(v / observed, 4) for v in (transient, permanent)],
        worst_MW=[
            round((initial - cost[-1]) / observed, 4) for cost in (t_cost, p_cost)
        ],
    )


def history(files):
    """Direct verification of the adverse permanent sets on the calendar records."""
    masks = {
        (r["panel"], int(r["k"])): r
        for r in parse(files["mechanisms/solar_sets.csv"])
        if r["scope"] == "calendar"
    }
    tables = [
        r for r in parse(files["mechanisms/solar.csv"]) if r["scope"] == "calendar"
    ]
    result = {}
    with zipfile.ZipFile(HERE / "inputs.zip") as z:
        y = {
            r["day"]: int(r["flux"]) * 2
            for r in parse(z.read("target.csv"))
            if r["flux"]
        }
        for r in tables:
            panel = r["panel"]
            k = int(r["persistent"])
            keys = {
                u["batch"]: u["id"]
                for u in parse(files["mechanisms/solar_terms.csv"])
                if u["panel"] == panel and u["scope"] == "calendar"
            }
            q = []
            for b in (0, k - 1, k):
                m = masks[panel, b]
                unavailable = {keys[s] for s in m["dates"].split("/") if s}
                gain = 0
                for row in parse(z.read(panel + "-base.csv")):
                    if (
                        row["target"] not in y
                        or row["active"] == "0"
                        or row["forecast"] in unavailable
                    ):
                        continue
                    val = int(
                        row["mid"]
                        if row["history"] in unavailable
                        else row["direction"]
                    )
                    target = y[row["target"]]
                    gain += abs(int(row["x"]) - target) - abs(val - target)
                check(
                    gain == int(m["remaining2"]) and len(unavailable) <= b, "solar mask"
                )
                q.append(gain)
            check(q[0] >= q[1] > 0 >= q[2], "solar boundary sets")
            result[panel] = dict(k=k, witness_gains_half_sfu=q)
    return result


def run():
    files = contents()
    return dict(GB=core(files), solar=history(files), tables_checked=len(files))


if __name__ == "__main__":
    print(json.dumps(run(), sort_keys=True, indent=2))
