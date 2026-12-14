"""Emit the cross-study table and record the CSV rows used."""
from argparse import ArgumentParser
import csv
from hashlib import sha256
import json
from pathlib import Path


def make(root,dest):
    used = {}
    def load(name,tail):
        path = root/(name+".csv")
        used[name] = dict(sha256=sha256(path.read_bytes()).hexdigest(),rows={})
        with path.open(encoding="ascii",newline="") as fp:
            data = list(csv.DictReader(fp,strict=True))
        idx = {tuple(r[x] for x in ("suite","lead","model","scope","outcome")+tail):(j,r)
               for j,r in enumerate(data,2)}
        if len(idx)!=len(data):
            raise ValueError("Duplicate key")
        def row(*args):
            j,r = idx[args]
            used[name]["rows"][str(j)] = r
            return r
        return row
    score = load("scores",("period",))
    band = load("intervals",("unit","width","contrast"))
    lines = [r"\begin{table*}[t]",
        r"\caption{What does the second input add? Changes in loss from adding A or B to the base (first two numbers) and after the other input (next two estimates). $I$ is the latter change minus the former, the same in either order. D2 uses tree Brier scores times 1,000, A for Dst and B for wind. D6 uses scheduled MAE in sfu, A for previous predictions and B for the current one. Joint 95\% bands cover 252 comparisons for D2 (years) and 28 for D6 (56-day target blocks). Negative changes favor adding an input.}",
        r"\label{tab:second}",r"\centering\footnotesize\setlength{\tabcolsep}{1.5pt}",
        r"\begin{tabular*}{\textwidth}{@{\extracolsep{\fill}}llrrrrrrrr@{}}",r"\toprule",
        r"Task & Group & A & B & A given B & Joint 95\% & B given A & Joint 95\% & $I$ & Joint 95\%\\",
        r"\midrule"]
    def signed(x):
        return f"{float(x):+.3f}"
    def render(key,a,b):
        storm = key[0]=="D2"
        r = score(*key,"1975-2025" if storm else "all")
        line = [a,b]+["$"+signed(r[k])+"$" for k in ("A0","B0")]
        for code in ("A_given_B","B_given_A","interaction"):
            v = band(*key,"year" if storm else "target","1" if storm else "56",code)
            if v["size"]!=v["eligible"] or v["estimate"]!=r[code]:
                raise ValueError("Interval mismatch")
            line.extend(["$"+signed(v["estimate"])+"$","$["+signed(v["joint_lo"])+","+signed(v["joint_hi"])+"]$"])
        lines.append(" & ".join(line)+r"\\")
    for target in ("entry","occupancy"):
        for group in ("complete","gap"):
            render(("D2","24","tree",group,target),target.capitalize() if group=="complete" else "",group.capitalize())
    lines.append(r"\midrule")
    for lead in ("21","45"):
        for base in ("H","G"):
            render(("D6",lead,base,"all","flux"),lead+" h" if base=="H" else "",base)
    lines += [r"\bottomrule",r"\end{tabular*}",r"\end{table*}",""]
    with (dest/"paired-effects.tex").open("x",encoding="ascii",newline="\n") as f:
        f.write("\n".join(lines))
    with (dest/"paired-rows.json").open("x",encoding="ascii",newline="\n") as f:
        f.write(json.dumps(used,sort_keys=True,indent=2)+"\n")


if __name__=="__main__":
    p = ArgumentParser(description=__doc__)
    p.add_argument("folder",type=Path)
    p.add_argument("paper",type=Path)
    a = p.parse_args()
    make(a.folder,a.paper)
