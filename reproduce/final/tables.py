"""Regenerate the new LaTeX tables directly from the published full replay."""
from collections import defaultdict
import csv
from decimal import Decimal
from pathlib import Path
import sys

H = ("21","45","69")


def read(folder, name):
    with (folder/(name+".csv")).open(encoding="utf8",newline="") as f:
        return list(csv.DictReader(f))


def row(cells):
    return " & ".join(map(str,cells))+r"\\"


def signed(v):
    return f"{Decimal(v):+.3f}"


def table(label, caption, fmt, rows, wide=True):
    tag = "table*" if wide else "table"
    width = r"\textwidth" if wide else r"\columnwidth"
    return "\n".join([r"\begin{"+tag+"}[t]",r"\caption{"+caption+"}",
        r"\label{tab:"+label+"}",r"\centering\footnotesize\setlength{\tabcolsep}{1.7pt}",
        r"\begin{tabular*}{"+width+r"}{@{\extracolsep{\fill}}"+fmt+r"@{}}",r"\toprule",
        *rows,r"\bottomrule",r"\end{tabular*}",r"\end{"+tag+"}",""])


def controls(folder):
    by = defaultdict(list)
    for r in read(folder,"expanded"):
        by[r["contrast"]].append(r)
    terms = [
        ("D-C","Split vs global"),("D-A","Split vs annual DSD"),
        ("D-x","Split vs observation"),("D-f","Split vs forecast"),
        ("D-half","Split vs midpoint"),("D-trend","Split vs half-trend"),
        ("D-G_plus",r"Split vs G$^+$"),None,
        ("C-half","Global vs midpoint"),("C-A","Global vs annual DSD"),
        ("C-B","Global vs annual report"),("C-G_plus",r"Global vs G$^+$"),
        ("B-Bm","Report vs matched report"),("Bm-Am","Matched report vs DSD"),
        ("Am-A","Matched vs all DSD"),("A-half","Annual DSD vs midpoint"),None,
        ("D-F","Split vs forecast sign"),("D-X","Split vs trend sign"),
        ("U-T","Signed trend vs global trend"),("D-U","Split vs signed trend"),
        ("D-T","Split vs global trend"),None,
        ("Dr-Cr","Smooth split vs smooth global"),("Dr-D","Smooth split vs split"),
        ("Cr-C","Smooth global vs global"),("Bmr-Amr","Smooth matched report vs DSD"),
        ("Dr-half","Smooth split vs midpoint"),("Dr-trend","Smooth split vs half-trend"),
        ("Dr-G_plus",r"Smooth split vs G$^+$")
    ]
    rows=[r"Difference & \multicolumn{2}{c}{21 h} & \multicolumn{2}{c}{45 h} & \multicolumn{2}{c}{69 h}\\",
          r"\cmidrule(lr){2-3}\cmidrule(lr){4-5}\cmidrule(l){6-7}",
          row(["",*(["MAE","Band span"]*3)]),r"\midrule"]
    for term in terms:
        if term is None:
            rows.append(r"\midrule")
            continue
        a, name=term
        items=[name]
        for h in H:
            subset=by.pop(h+"_"+a)
            if {(r["clock"],r["width"]) for r in subset}!={(x,y) for x in ["decision","target"] for y in ["28","56"]}:
                raise ValueError("Missing band")
            change=Decimal(subset[0]["estimate"])
            if not any(x["low"] for x in subset):
                if change!=0:
                    raise ValueError("Check constant row")
                items.extend(["0","--"])
            else:
                lo=min(Decimal(x["low"]) for x in subset)
                hi=max(Decimal(x["high"]) for x in subset)
                items.extend([f"$"+signed(change)+"$",f"$[{signed(lo)}, {signed(hi)}]$"])
        rows.append(row(items))
    if by:
        raise ValueError("Missing control")
    return table("policy","All 81 policy differences in MAE (sfu), first minus second, 1,004 targets per lead. Each band span runs from the lowest lower to the highest upper endpoint across four separate simultaneous families (target or decision dates, 28 or 56 days). A dash means zero empirical variation. The first two groups are the original 45 comparisons, shown here with the expanded multiplicity adjustment. Continuous denotes unrestricted weights in $[0,1]$.", "lrrrrrr",rows).replace("Smooth","Continuous").replace("smooth","continuous")


def deliveries(folder):
    data = {r["scenario"]:r for r in read(folder,"joint")}
    loss = {r["group"]: r["days"] for r in read(folder,"outages")}
    rows=[row(["Comparison group","Signs",r"\multicolumn{2}{c}{Reverse}",r"\multicolumn{2}{c}{Protect}","One outage"]),
          r"\cmidrule(lr){3-4}\cmidrule(lr){5-6}",
          row(["","","Hardest","Joint","Hardest","Joint","Days"]),r"\midrule"]
    for k,name in [("all10","All regression increments"),("H","Level and history (H)"),
                   ("P","Also earlier forecasts (P)"),("G","Fixed offset (G)"),
                   ("Q","Offset and earlier forecasts (Q)"),("f","Forecast vs observation"),
                   ("half","Midpoint vs observation")]:
        r,p=(data[f"radio_3542_{mode}_{k}"] for mode in ("reverse","protect"))
        rows.append(row([name,r["comparisons"],r["max_separate"],r["minimum"],
                         p["max_separate"],p["minimum"],loss[k] or "Impossible"]))
    return table("joint","F10.7 at a 3,542-second delay cap. Reverse counts reports delayed to change each sign strictly. Protect counts specific reports confirmed on time to preserve every sign strictly against any remaining delays. Hardest takes the largest separate minimum. Joint requires one set of reports. The last column instead minimizes calendar days in a single continuous episode that reverses all indicated signs.","lrrrrrr",rows)


def verification(folder):
    data = {r["contrast"]:r for r in read(folder,"ranges")}
    rows=[row(["Difference","21 h","45 h","69 h","Three-lead mean"]),r"\midrule"]
    for k,name in [("H","Increment H"),("P","Increment P"),("G","Increment G"),
                   ("Q","Increment Q"),("f","Forecast vs observation"),
                   ("half","Midpoint vs observation"),("adaptive","Split vs global")]:
        items=[name]
        for u in [k+h for h in H]+["mean_"+k]:
            r=data.pop(u,None)
            items.append(f"\u0024[{signed(r['low'])}, {signed(r['high'])}]\u0024" if r else "--")
        rows.append(row(items))
    if data:
        raise ValueError("Missing field range")
    return table("fields","Attainable MAE differences (sfu) using the retained verification fields, with no additional delay. Every prediction stays fixed. Each interval allows one field per target, shared across the compared forecasts. For the equal-lead mean this also holds across all three leads. The limits apply to each entry separately. Dashes indicate missing 69 h comparisons.","lrrrr",rows)


def services(folder):
    perf={(r["model"],r["lead"]):r["mae"] for r in read(folder,"performance") if r["period"]=="all"}
    changes={r["lead"]:r["change"] for r in read(folder,"policies") if r["period"]=="all" and r["contrast"].endswith("_D-C")}
    body=[row(["Action","21 h","45 h","69 h"]),r"\midrule"]
    for k,name in [("half","Midpoint"),("trend","Half-trend"),("G_plus",r"Ridge G$^+$"),
                   ("C","Global weight"),("D","Direction split")]:
        body.append(row([name,*[f"{Decimal(perf[k,h]):.3f}" for h in H]]))
    body.append(r"\midrule")
    body.append(row(["Split minus global",*["$"+signed(changes[h])+"$" for h in H]]))
    return table("action","Can a user choose the weight as forecasts arrive? MAE in sfu, all 1,004 dates per lead. Only the 45 h split improvement over the global rule excludes zero under all four expanded bands.","lrrr",body,False)


def build(folder):
    return {"joint-policy.tex":controls(folder),"joint-costs.tex":deliveries(folder),
            "joint-fields.tex":verification(folder),"joint-action.tex":services(folder)}


if __name__=="__main__":
    args = sys.argv[1:]
    if len(args)!=2:
        raise SystemExit("python -IBS tables.py results new_folder")
    dest=Path(args[1])
    dest.mkdir(parents=True)
    for k,v in build(Path(args[0])).items():
        (dest/k).write_bytes(v.encode())
