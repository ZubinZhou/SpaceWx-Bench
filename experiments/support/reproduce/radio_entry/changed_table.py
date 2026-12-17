"""Render the two-lead table from the published scheduled contrasts."""
from argparse import ArgumentParser
from hashlib import sha256
from pathlib import Path
import csv
import json

NAMES = (("direct","Issued"),("half","Midpoint"),
         ("P_total","P total"),("P_number","P number"),("P_rest","P rest"),
         ("Q_total","Q total"),("Q_number","Q number"),("Q_rest","Q rest"))


def render(folder,output):
    path=folder/"bands.csv"
    with path.open(encoding="ascii",newline="") as fp:
        rows=list(csv.DictReader(fp,strict=True))
    trace={}
    lines=[r"\begin{table}[t]",
           r"\caption{Replacing an earlier prediction for the same target. Scheduled changes in MAE (sfu), with joint 95\% bands over 16 contrasts using 56-day target blocks. Negative favors the current field. Total compares two fitted models. Number holds the augmented rule fixed. Rest is the difference, before rounding.}",
           r"\label{tab:changed}",r"\centering\footnotesize\setlength{\tabcolsep}{1pt}",
           r"\begin{tabular*}{\columnwidth}{@{\extracolsep{\fill}}lrr@{}}",
           r"\toprule",r"Contrast & 21 h & 45 h\\",r"\midrule"]
    for tag,label in NAMES:
        values=[label]
        if tag.endswith("total"):
            lines.append(r"\midrule")
        for lead in (21,45):
            kept=[(i,r) for i,r in enumerate(rows,2) if (r["alignment"],r["width"],r["contrast"],r["lead"])
                  ==("target","56",tag,str(lead))]
            if len(kept)!=1 or kept[0][1]["n"]!="1004":
                raise ValueError((tag,lead))
            i,r=kept[0]
            trace[str(i)]=r
            m,l,h=(float(r[x]) for x in ("estimate","joint_lo","joint_hi"))
            values.append(f"$ {m:+.2f}\\,[{l:+.2f},{h:+.2f}]$")
        lines.append(" & ".join(values)+r"\\")
    lines.extend([r"\bottomrule",r"\end{tabular*}",r"\end{table}"])
    meta={"bands.csv":dict(rows=trace,sha256=sha256(path.read_bytes()).hexdigest())}
    output.mkdir(exist_ok=True,parents=True)
    with (output/"changed.tex").open("x",encoding="ascii",newline="\n") as fp:
        fp.write("\n".join(lines)+"\n")
    with (output/"changed-rows.json").open("x",encoding="ascii",newline="\n") as fp:
        fp.write(json.dumps(meta,indent=2,sort_keys=True)+"\n")
    print(len(trace),"scheduled contrasts")


if __name__=="__main__":
    p=ArgumentParser(description=__doc__)
    p.add_argument("data",type=Path)
    p.add_argument("out",type=Path)
    a=p.parse_args()
    render(a.data,a.out)
