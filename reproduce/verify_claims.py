"""Tie selected main-text numbers and qualitative statements to archived rows.

This check is for the distributed manuscript. It also tests signs after
reversing loss contrasts, scaling, and changing confidence intervals.
It cannot verify a scientific interpretation merely by matching a string.
"""

import argparse
import csv
import hashlib
import json
from pathlib import Path


def sha(f):
    return hashlib.sha256(f.read_bytes()).hexdigest()


def need(ok, label):
    if not ok:
        raise ValueError(label)


def run(companions, paper, numbers, output):
    manuscript = paper / "main.tex"
    lines = manuscript.read_text(encoding="utf8").splitlines()
    records = json.loads(numbers.read_bytes())["records"]
    need(len(records) == 41, "First run the value audit")
    tables, trace = {}, []

    def data(name):
        if name not in tables:
            with (companions / name).open(encoding="ascii", newline="") as f:
                tables[name] = list(csv.DictReader(f, strict=True))
        return tables[name]

    rows = []
    for entry in records:
        table = data(entry["file"])
        row = table[entry["line"] - 2]
        need(all(row[k] == str(v) for k, v in entry["query"].items()), entry)
        need(all(row[k] == v["actual"] for k, v in entry["values"].items()), entry)
        rows.append(row)

    def value(i, field="delta"):
        return float(rows[i][field])

    def claim(i, nums, *parts):
        text = lines[i - 1]
        for s in parts:
            need(s in text, (i, s))
        trace.append(dict(tex_line=i, records_zero_based=nums, checked=parts))

    def band(i, lo, hi, places=3):
        return f"[{value(i,lo):+.{places}f},{value(i,hi):+.{places}f}]"

    need(value(3, "W") < value(3, "D"), "Restriction")
    claim(154, [0, 1, 2, 3], f"lowers Dst RMSE by {-value(0):.3f}",
          f"[{-value(0,'high'):.3f},{-value(0,'low'):.3f}]", f"{value(1):.3f}",
          band(1, "low", "high"), band(1, "year_low", "year_high"),
          f"to $+{value(2):.3f}$", f"discards {int(value(0,'n')-value(3,'n')):,} targets")
    for first, loc in ((4, 173), (6, 174)):
        claim(loc, [first, first+1], " & ".join(f"{1000*value(j):+.3f}" for j in (first, first+1)))
    need(value(8,"year_low") < 0 < value(8,"year_high") and value(9,"year_high") < 0,
         "Year uncertainty")
    claim(184, [8, 9, 10, 11], f"{int(value(8,'affected')):,} of {int(value(8,'n')):,}",
          f"by ${value(8):.3f}", f"by ${value(9):.5f}",
          f"from {100*value(10,'constant'):.2f}\\% to {100*value(10,'rule'):.2f}\\%",
          f"margin of {100*value(10,'margin'):.2f}",
          *[f"[{100*value(j,'margin_low'):.2f},{100*value(j,'margin_high'):.2f}]" for j in (10, 11)])
    need(value(13,"low") < 0 < value(13,"high"), "Natural gaps")
    claim(189, [12, 13], f"Across {int(value(12,'n')):,}",
          *(f"{value(12,k):.3f}" for k in ("W", "intact", "dispersed")),
          f"only {-value(13):.3f}", "interval spanning zero")
    need(abs(sum(value(i) for i in (14, 15, 16)) - value(17)) < 1e-9, "Transfer path")
    claim(193, [14, 15, 16, 17], f"costs {value(17):.3f}", f"costs {value(14):.3f}",
          f"costs {value(15):.3f}", band(15,"low","high"), f"saves {-value(16):.3f}")

    grace = []
    for i in (18, 21):
        need(value(i) == value(i+1) and value(i+2) == value(i+2,"changed") == 0, "Late copies")
        spec = dict(records[i+2]["query"], clock="wmo_5")
        item, = [r for r in data(records[i]["file"]) if all(r[k] == str(v) for k,v in spec.items())]
        grace.append(f"{int(item['changed']):,} of {int(item['n']):,}")
    claim(202, list(range(18, 24)), f"increases by {value(18):.4f}", f"decreases by {-value(21):.5f}",
          r"changes \emph{zero}", *grace)
    key = records[31]["file"]
    timings = [r for r in data(key) if r["clock"] in ("iem-end","ncei-end")
               and r["period"] in ("2023-25","2026") and r["task"] in ("D4","D5")]
    need(len({(r["clock"],r["period"],r["task"]) for r in timings}) == len(timings) == 8
         and all(r["common_tie_or_flip"] and not r["common_flip"] and r["file_flip"]
                 for r in timings), "Common delay")
    kp = {r["clock"]: r for r in timings if r["task"] == "D4" and r["period"] == "2023-25"}
    need(all(r["reverse_files"] == "3" and float(r["low"]) < 0 < float(r["high"])
             for r in kp.values()), "Kp uncertainty")
    claim(217, [], "reverses none", "three delayed files",
          " and ".join(kp[k]["file_flip"] for k in ("iem-end","ncei-end")) + " seconds")

    claim(224, [24, 25, 26], *(part for i in (24,25,26) for part in
          (f"{value(i):+.3f}", band(i, "low28", "high28"))))
    need(value(27,"omit_year_min") <= 0 <= value(27,"omit_year_max"), "Leave-year-out")
    claim(238, [27, 28, 29], f"improves by {-value(27):.3f}",
          f"[{-value(27,'high28'):.3f},{-value(27,'low28'):.3f}]",
          f"scores {value(28,'mae_first'):.3f} against {value(27,'mae_first'):.3f}",
          f"{value(28):.3f}", band(28,"low28","high28"), f"{value(29):.3f}",
          band(29,"low28","high28"))
    claim(228, [30], f"by ${value(30):+.3f}")
    need(value(31,"file_flip") == value(36,"file_flip"), "Two periods")
    claim(230, [31, 36], *(f"{-value(i):.3f}" for i in (31,36)),
          f"{int(value(31,'file_flip')):,} seconds",
          " and ".join(rows[i]["reverse_files"] for i in (31,36)) + " files")
    for i in (32, 34, 37, 39):
        need(value(i,"joint_high") < 0 and value(i+1,"joint_low") < 0 < value(i+1,"joint_high"),
             "Family bands")
    claim(232, [32,33,34,35,37,38,39,40], "both block lengths",
          f"${value(33):.2f}$ and ${value(38):.2f}$", "both bands including zero")
    need(set(range(41)) == {i for item in trace for i in item["records_zero_based"]}, "Coverage")
    result = dict(manuscript=sha(manuscript), audit=sha(numbers), program=sha(Path(__file__)),
                  files={k: sha(companions/k) for k in tables}, checks=trace,
                  records=len(records), printed_fragments=sum(len(r["checked"]) for r in trace))
    with output.open("x", encoding="ascii", newline="\n") as stream:
        stream.write(json.dumps(result, sort_keys=True, indent=2, allow_nan=False) + "\n")
    print(len(trace), "source lines", result["printed_fragments"], "fragments")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ("companions", "paper", "numbers", "output"):
        parser.add_argument(arg, type=Path)
    a = parser.parse_args()
    run(a.companions, a.paper, a.numbers, a.output)
