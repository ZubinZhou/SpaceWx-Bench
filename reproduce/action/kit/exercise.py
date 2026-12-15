"""Check the new tools against all small matchings and individual historical decisions."""

from itertools import permutations, product, combinations
from decimal import Decimal
import io
import csv
import json

import matching
import verify_matching
import quick


def need(ok, why):
    if not ok:
        raise ValueError(why)


def text_input(cols, groups):
    stream = io.StringIO()
    writer = csv.writer(stream, lineterminator="\n")
    writer.writerow(["file", "group", *cols])
    for group, rows in groups.items():
        for name, vals in rows.items():
            writer.writerow([name, group, *(format(Decimal(t).scaleb(-10), "f") for t in vals)])
    return stream.getvalue()


def enumerate_small():
    """Enumerate every loss coupling up to a relabeling of the first lead."""
    cases = 0
    for n, p in [(3, 2), (2, 3), (2, 1)]:
        options = [tuple(product((-2, 0, 3), repeat=n)) for j in range(p)]
        for cols in product(*options):
            g = {"g": {str(i): row for i, row in enumerate(zip(*cols))}}
            linked, anonymous = (matching.curve(t) for t in matching.pool(g, p))
            possibilities = (
                [cols] if p == 1 else product([cols[0]], *(permutations(col) for col in cols[1:]))
            )
            worst = [float("inf")] * (n + 1)
            for trial in possibilities:
                totals = list(map(sum, zip(*trial)))
                for k in range(n + 1):
                    score = min(
                        sum(totals[i] for i in keep)
                        for m in range(n - k, n + 1)
                        for keep in combinations(range(n), m)
                    )
                    worst[k] = min(worst[k], score)
                    if cols == trial:
                        need(score == linked[k], "Exact linked mean")
            need(anonymous == worst, "Enumeration mismatch")
            cases += 1
    return cases


def probe_inputs():
    valid = "file,group,h1,h2\na,g,3,-1\nb,g,-1,3\n"
    failures = []
    for key, changed, k in [
        ("budget", valid, 3),
        ("negative", valid, -1),
        ("decimal_budget", valid, 1.0),
        ("no_rows", valid.splitlines()[0], 0),
        ("header", valid.replace("h2", "h1"), 1),
        ("gap", valid.replace(",3,", ",,"), 1),
        ("precision", valid.replace(",3,", ",3.00000000001,"), 1),
        ("huge", valid.replace(",3,", ",9999999999999999,"), 1),
        ("duplicate", valid.replace("b,g", "a,g"), 1),
        ("group", valid.replace("a,g", "a,"), 1),
        ("identifier", valid.replace("a,g", "=1,g"), 1),
        ("short", valid.replace("3,-1", "3"), 1),
        ("wide", valid.replace("3,-1", "3,0,-1"), 1),
        ("infinite", valid.replace("3,-1", "inf,-1"), 1),
    ]:
        try:
            matching.evaluate(*matching.read(io.StringIO(changed)), k)
        except ValueError:
            failures.append(key)
        else:
            raise ValueError("Failed to reject " + key)
    return failures


def probe_proof(folder):
    src, witness, profile = [folder / k for k in ("small.csv", "small-proof.csv", "small.json")]
    # Group b cannot be joined to a. Equal row sums and ties are intentional.
    groups = {"a": {"f": (3, -1), "g": (-1, 3)}, "b": {"h": (1, 0), "i": (-1, 1)}}
    src.write_bytes(text_input(["near", "far"], groups).encode())
    record = matching.evaluate(["near", "far"], groups, 1, witness, profile)
    first = verify_matching.verify(src, witness, 1, profile)
    need(record["linked"]["remaining_ticks"] == first["linked"]["ticks"], "Linked totals")
    need(record["anonymous"]["remaining_ticks"] == first["anonymous"]["ticks"], "Anonymous totals")
    text = witness.read_text(encoding="ascii")
    failures = []
    for key, changed in (
        ("missing", "\n".join(text.splitlines()[:-1])),
        ("repeat", text + text.splitlines()[1] + "\n"),
        ("invented_file", text.replace(",f,f", ",f,x", 1)),
        ("group", text.replace("anonymous,a,", "anonymous,b,", 1)),
        ("late_flag", text.replace(",1,6,f,g", ",0,6,f,g")),
        ("wrong_sign", text.replace(",1,6,f,g", ",1,-6,f,g")),
        ("over_budget", text.replace(",0,1,h,h", ",1,1,h,h")),
        ("omitted_sum", text.replace("sum_ticks", "x")),
        ("broken_link", text.replace(",f,f", ",g,f", 1)),
    ):
        need(text != changed, key)
        path = folder / ("changed-" + key + ".csv")
        path.write_bytes(changed.encode())
        try:
            verify_matching.verify(src, path, 1, profile)
        except ValueError:
            failures.append(key)
        else:
            raise ValueError("Accepted a changed witness " + key)
    bad = folder / "bad-profile.json"
    altered = json.loads(profile.read_bytes())
    altered["positive_totals_ticks"][0] += 1
    bad.write_bytes(json.dumps(altered).encode())
    try:
        verify_matching.verify(src, witness, 1, bad)
    except ValueError:
        failures.append("curve")
    else:
        raise ValueError("Accepted a changed profile")
    return failures


def examples(scores, out):
    result = {}
    out.mkdir()
    cols = list(map(str, quick.LEADS))
    for name, k in ((quick.PRIMARY, 200), ("x-to-direction", 120)):
        here = out / name
        here.mkdir()
        src, proof, profile = (here / k for k in ("inputs.csv", "witness.csv", "profile.json"))
        groups = {}
        for d, line in scores[name].items():
            if len(line) == len(cols):
                groups.setdefault(d[:7], {})[d] = tuple(line[h] for h in quick.LEADS)
        src.write_bytes(text_input(cols, groups).encode("ascii"))
        with src.open(encoding="ascii", newline="") as f:
            record = matching.evaluate(*matching.read(f), k, proof, profile)
        checked = verify_matching.verify(src, proof, k, profile)
        for key in checked:
            need(checked[key]["ticks"] == record[key]["remaining_ticks"], "Different witness")
        result[name] = record
    tmp = out / "negative-tests"
    tmp.mkdir()
    rejects = {"inputs": probe_inputs(), "witness": probe_proof(tmp)}
    return {"examples": result, "small_panels": enumerate_small(), "rejected": rejects}
