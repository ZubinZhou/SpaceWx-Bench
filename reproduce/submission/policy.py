"""Regenerate the final policy tables from frozen, publicly downloadable records."""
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
    for r in read(folder,"bands"):
        if r["family"] != "93":
            continue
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
        ("Dr-Cr","Continuous split vs continuous global"),("Dr-D","Continuous split vs split"),
        ("Cr-C","Continuous global vs global"),("Bmr-Amr","Continuous matched report vs DSD"),
        ("Dr-half","Continuous split vs midpoint"),("Dr-trend","Continuous split vs half-trend"),
        ("Dr-G_plus",r"Continuous split vs G$^+$"),None,
        ("fixed-C","Fixed vs global"),("fixed-half","Fixed vs midpoint"),
        ("fixed-D","Fixed vs split"),("frozen-D","Frozen vs split")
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
            if len(subset) != 4 or len({x["estimate"] for x in subset}) != 1:
                raise ValueError("Inconsistent family")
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
    return table("policy",r"All 93 policy contrasts. Each entry is the first MAE minus the second (sfu) on 1,004 days per lead. Each span gives the lowest lower and highest upper endpoints across four simultaneous 95\% bands (target or decision days in 28- or 56-day blocks). A dash denotes zero empirical variation. Continuous weights range over $[0,1]$. The last group adds the two post hoc rules. The underlying CSV also retains the earlier multiplicity adjustments.", "lrrrrrr", rows)


def actions(folder, study):
    prior = {(r["lead"], r["model"]): r["mae"] for r in read(study, "performance")
             if r["period"] == "all"}
    by = {r["lead"]: r for r in read(folder, "mae") if r["period"] == "all"}
    rows = [row(["Rule", "21 h", "45 h", "69 h"]), r"\midrule"]
    for key, title in [("half", "Midpoint"), ("trend", "Half-trend"), ("G_plus", r"Ridge G$^+$"),
                       ("C", "Global"), ("D", "Split"), ("fixed", "Fixed"), ("frozen", "Frozen")]:
        if key == "C":
            rows.append(r"\midrule")
        def value(h):
            if key in by[h]:
                v = Decimal(by[h][key])
                if key in ("C", "D", "half") and abs(v-Decimal(prior[h,key])) > Decimal("1e-8"):
                    raise ValueError("Prior value")
            else:
                v = Decimal(prior[h,key])
            return f"{v:.3f}"
        rows.append(row([title]+[value(h) for h in H]))
    return table("action",r"Radio flux MAE (sfu) on all 1,004 days at each lead. Global and Split update their weights. Fixed uses a sign rule. Frozen holds the first Split weights.", "lrrr", rows, False)


def history(folder):
    by = {(r["lead"], r["period"]): r for r in read(folder,"mae")}
    rows = [row(["Lead","Period","Days","Pairs","Equal","Observation","Midpoint","Global","Split","Fixed","Frozen"]),
            r"\midrule"]
    for h in H:
        if h != "21":
            rows.append(r"\midrule")
        for yr in ("2024", "2025", "2026", "all"):
            r = by.pop((h,yr))
            errs = [f"{Decimal(r[name]):.3f}" for name in ("x","half","C","D","fixed","frozen")]
            rows.append(row([h+" h" if yr == "2024" else "", "Jan--Sep 2026" if yr == "2026"
                             else "Pooled" if yr == "all" else yr, r["n"],r["pairs"],
                             r["fixed_matches_D"], *errs]))
    if by:
        raise ValueError("Extra years")
    return table("history", r"Annual and pooled MAE (sfu) on all scheduled target days. Pairs counts days with both the current observation and the requested prediction. Equal counts identical Fixed and Split forecasts, including common fallbacks. Pooled scores weight each target day equally.", "llrrrrrrrrr", rows)


def build(folder,study):
    return {"joint-policy.tex": controls(folder), "joint-action.tex": actions(folder,study),
            "direction-years.tex": history(folder)}


def label_legacy(source):
    """Clarify labels of two published tables. All numerical body cells stay intact."""
    changed = {}
    for name in ("conditional-fusion.tex", "value-view.tex"):
        content=source[name].decode("utf8").splitlines()
        if not content[1].startswith(r"\caption{"):
            raise ValueError("Original caption")
        if name == "value-view.tex":
            content[1]=r"\caption{Tree models on 147,800 targets in 1975--2025. Old uses the 24-hour window available at 48~h lead. Add D, Add W and Both keep it and add a 24-hour update of Dst, wind or both. New only omits Old. Lower RMSE (first two rows) or Brier loss is better. Negative D$-$W favors Dst. Bands cover four outcomes and three update pairs jointly (28-day blocks).}"
        else:
            content[1]=r"\caption{Solar flux MAE (sfu) on 1,004 dates per lead. Above the line, replace observation persistence ($x$). Below, add the current forecast to a regression. Prior denotes earlier forecasts for this target, unavailable at 69~h. Offset removes the learned coefficient on $x$. Siblings are the other two leads issued today. Changes use unrounded scores.}"
            labels={"H":"History","P":"History + prior","G":"Offset","Q":"Offset + prior","S":"With siblings"}
            for i,s in enumerate(content):
                if s and s[0] in labels and s[1:].startswith(r"$\to$"):
                    content[i] = labels[s[0]] + " ("+s[0]+") &" + s.partition("&")[2]
        changed[name] = "\n".join(content)+"\n"
    return changed

if __name__=="__main__":
    if len(sys.argv)!=4:
        raise SystemExit("python -IBS policy.py direction/results joint_results new_folder")
    dest=Path(sys.argv[3])
    dest.mkdir(parents=True)
    for key,content in build(Path(sys.argv[1]),Path(sys.argv[2])).items():
        (dest/key).write_bytes(content.encode())
