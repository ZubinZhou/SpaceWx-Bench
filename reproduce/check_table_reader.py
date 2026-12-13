"""Check that the manuscript table reader rejects individual transcription errors.

Requires the checked ZIP and tables.json from the complete table check. This
test reads only the named TeX fragments and never runs code from the ZIP.
"""

import argparse
import io
import json
import re
from pathlib import Path
from zipfile import ZipFile

import check_tables as check


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--paper", required=True, type=Path)
    parser.add_argument("--tables", required=True, type=Path, help="Previously verified tables.json")
    parser.add_argument("--out", required=True, type=Path, help="New JSON file")
    args = parser.parse_args()
    source = args.paper
    cases = json.loads(args.tables.read_bytes())
    want, events = cases["rows"], cases["extension_counts"]
    check.check(
        cases["status"] == "matched"
        and cases["paper_sha256"] == check.digest(source)
        and cases["follow_ups"]
        and not cases["unchecked_events"],
        "Run check_tables.py with --follow-ups, --paper, --sep and --cme first",
    )
    with ZipFile(source) as z:
        data = {n: z.read(n).decode("utf-8") for n in ("main.tex", *check.FILES.values())}
        check.check_zip(source, want, events)

    def fake(n, v):
        buf = io.BytesIO()
        with ZipFile(buf, "w") as z:
            for p, x in data.items():
                z.writestr(p, v if n == p else x)
        buf.seek(0)
        return buf

    def negative(n, s, v):
        try:
            check.check_zip(fake(n, s), want, events)
        except ValueError:
            return
        raise ArithmeticError(v)

    evidence = {}
    for kind in want:
        n = check.FILES.get(kind, "main.tex")
        x = data[n]
        start = x.index("\\label{tab:" + kind + "}")
        start = x.index("\\midrule", start) + len("\\midrule")
        end = x.index("\\bottomrule", start)
        body = x[start:end]
        if kind == "dataset-overview":
            end = x.index("\\bottomrule", end + 1)
            ranges = [
                m.span(1)
                for m in re.finditer(r"& (\d+\\,h & [^\n]+(?:\nSolar Orbiter[^\n]+)?)", x[start:end])
            ]
            ranges.extend(
                m.span(1)
                for m in re.finditer(
                    r"(?:SEP onset|CME arrival).*?& \\shortstack\[l\]\{([0-9][^\n]+)", x[start:end]
                )
            )
            check.check(len(ranges) == 5, "Dataset and event layout has changed")
        else:
            ranges = [(0, len(body))]
        num = sign = 0
        for left, right in ranges:
            for m in re.finditer(
                r"(?<![a-zA-Z\[])(?<![0-9])[0-9][0-9,.]*|(?<!-)[+-](?=\d)",
                x[start + left : start + right],
            ):
                i = start + left + m.start()
                old = x[i]
                if old in "+-":
                    new = "-" if old == "+" else "+"
                    sign += 1
                else:
                    new = str((int(old) + 1) % 10)
                    num += 1
                s = x[:i] + new + x[i + 1 :]
                negative(n, s, (kind, i, x[i - 22 : i + 32]))
        evidence[kind] = {"numbers": num, "signs": sign}
    k = "temporal-table.tex"
    a = data[k].replace(" & ", "   &   ")
    check.check_zip(fake(k, a), want, events)
    count = sum(sum(x.values()) for x in evidence.values())
    check.check(
        count == 506 and all(r["numbers"] for r in evidence.values()), "Mutation coverage has changed"
    )
    out = dict(
        status="passed",
        sha256=cases["paper_sha256"],
        script_sha256=check.digest(Path(check.__file__)),
        rejected=count,
        by_table=evidence,
        whitespace="accepted",
    )
    with args.out.open("x", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps(out, indent=2) + "\n")
    print("Rejected", count, "edits and accepted spacing changes")


if __name__ == "__main__":
    main()
