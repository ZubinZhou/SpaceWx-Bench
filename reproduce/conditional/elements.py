"""Rebuild the paper's conditional tables and figures. No raw files or network."""
import argparse
import csv
import hashlib
import json
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parent))
FULL = "1975-2025"
EARLY = "1975-1996"
LATE = "1997-2025"
LEADS = (21,45,69)
ARMS = ["H","P","G","Q","S"]
TARGETS = ("entry","occupancy")


def must(ok, why):
    if not ok:
        raise ValueError(why)


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def signed(x,p=3):
    return "$"+format(float(x),f"+.{p}f")+"$"


def band(r,p=3):
    return "$["+format(float(r["joint_lo"]),f"+.{p}f")+","+format(float(r["joint_hi"]),f"+.{p}f")+"]$"


def table(out,title,caption,cols,head,body,wide=True):
    star,w = ("*",r"\textwidth") if wide else ("",r"\columnwidth")
    lines = [r"\begin{table"+star+"}[t]",r"\caption{"+caption+"}",r"\label{tab:"+title+"}",
             r"\centering\footnotesize\setlength{\tabcolsep}{1.7pt}",
             r"\begin{tabular*}{"+w+r"}{@{\extracolsep{\fill}}"+cols+"@{}}",r"\toprule",
             head+r"\\",r"\midrule"]
    for row in body:
        if isinstance(row,str):
            lines.append(row)
        else:
            must(len(row)==len(cols),[title,row])
            lines.append(" & ".join(row)+r"\\")
    lines.extend([r"\bottomrule",r"\end{tabular*}",r"\end{table"+star+"}",""])
    (out/("conditional-"+title+".tex")).write_bytes("\n".join(lines).encode("ascii"))


class Source:
    def __init__(self,base,limits):
        self.base = base
        self.limits = limits
        self.rows = {}
        self.traces = {}
        self.cache = {}

    def load(self,key):
        if key not in self.rows:
            f = (self.limits/"bounds.csv") if key=="bounds" else self.base/(key+".csv")
            with f.open(encoding="ascii",newline="") as fp:
                self.rows[key] = list(csv.DictReader(fp,strict=True))
            self.traces[key] = dict(sha256=sha(f),rows={})
        return self.rows[key]

    def pick(self,dataset,**cond):
        query = {k:str(v) for k,v in cond.items()}
        memo = dataset,tuple(sorted(query.items()))
        if memo not in self.cache:
            found = [(i,r) for i,r in enumerate(self.load(dataset),2) if all(r[k]==v for k,v in query.items())]
            must(len(found)==1,(dataset,cond,len(found)))
            i,r = found[0]
            self.traces[dataset]["rows"][str(i)] = dict(row=r,query=query)
            self.cache[memo] = r
        return self.cache[memo]

    def score(self,c,period="all"):
        offset = c.split("_",1)[1][0] in "GQ"
        r = self.pick("stress/scores" if offset else "radio/comparisons",
                      period=period,sample="calendar",contrast=c)
        b,a,x = ("base","new","diff") if offset else ("base_mae","update_mae","mae")
        values = tuple(float(r[k]) for k in (b,a,x))
        must(abs(values[1]-values[0]-values[2])<2e-9,c)
        if period=="all":
            must(int(r["n"])==1004,c)
        return values

    def joint(self,c):
        r = self.pick("stress/intervals",contrast=c,family="combined",width=56)
        must(r["size"]==r["included"]=="56",c)
        return r


def storm(s,out):
    b = []
    for period,group,label in [
        (FULL,"all","All years"),(FULL,"complete","Both complete"),(FULL,"any_gap","Any gap"),
        (FULL,"old_gap","Old gap only"),(FULL,"new_gap","New gap only"),(FULL,"both_gap","Both have gaps"),
        (EARLY,"all","1975--96"),(LATE,"all","1997--2025")]:
        if label in ("Old gap only","1975--96"):
            b.append(r"\midrule")
        e,o = [s.pick("storm/risks",period=period,learner="tree",sample=group,event=t) for t in TARGETS]
        must(e["n"]==o["n"] and int(e["positives"])<=int(o["positives"]),"Nested targets")
        b.append([label,format(int(o["n"]),","),format(100*float(o["prevalence"]),".1f"),
                  signed(e["diff_1000"]),signed(o["diff_1000"])])
    table(out,"coverage",
        r"Where does the tree gain? Differences in Brier loss, D minus W, multiplied by 1,000. Negative favors Dst. O is the percentage of occupied windows. The middle rows partition the gaps. The last two rows divide the full calendar by period.",
        "lrrrr",r"Windows & Targets & O (\%) & Entry & Occupancy",b,False)
    b = []
    for i,(k,t) in enumerate([("tree","Tree"),("linear","Ridge"),("attention","Attention")]):
        if i:
            b.append(r"\midrule")
        for g,l in [("all","All"),("complete","Complete"),("any_gap","Gap"),("gap_minus_complete","Gap minus complete")]:
            line = [t if g=="all" else "",l]
            for event in TARGETS:
                r = s.pick("storm/intervals",family="annual",contrast=f"{g}_{k}_{event}")
                must(r["included"]=="24","Annual width")
                line.extend([signed(r["estimate"]),band(r)])
            b.append(line)
    table(out,"years",r"Historical stability of D2. D minus W Brier difference times 1,000, 1975--2025. Resampling uses the same whole years for all cells. Bands cover all 24 entries. A gap can be in either history.",
          "llrrrr","Model & Coverage & Entry & Joint 95\\% & Occupancy & Joint 95\\%",b)
    b = []
    for k,t in [(EARLY,"1975--96"),(LATE,"1997--2025"),("2026-prefix","2026 prefix")]:
        if b:
            b.append(r"\midrule")
        for sample,v in [("all","All"),("complete","Complete"),("any_gap","Gap")]:
            r = s.pick("storm/risks",period=k,learner="tree",sample=sample,event="occupancy")
            line = [t if sample=="all" else "",v,format(int(r["n"]),",")]
            for event in TARGETS:
                x = s.pick("wind/intervals",contrast=f"{k}_{sample}_{event}",width=56)
                must(x["included"]=="18","Period comparisons")
                line.extend([signed(x["estimate"]),band(x)])
            b.append(line)
    table(out,"eras",r"Disjoint periods in the tree comparison. D minus W Brier difference times 1,000. Bands span all 18 comparisons with 56-day blocks. The provisional 2026 evaluation ends on 30 September.",
          "lllrrrr",r"Period & Coverage & Targets & Entry & Joint 95\% & Occupancy & Joint 95\%",b)
    b = []
    for key,t in [("1997-2009","1997--2009"),("2010-2022","2010--22"),("2023-2025","2023--25"),
                  (LATE,"1997--2025"),("2026-prefix","2026 prefix")]:
        if key==LATE:
            b.append(r"\midrule")
        line = [t]
        for evt in TARGETS:
            r = s.pick("storm/masks",period=key,event=evt,donor="average")
            must(int(r["donors"])==22,"Mask population")
            if evt=="entry":
                line.append(format(int(r["n"]),","))
            line.extend([signed(r["original"]),signed(r["diff_1000"]),r["flipped"]])
        b.append(line)
    table(out,"masks",r"Covering the later wind update with earlier gaps. Observed and masked tree differences (D minus W, times 1,000) on identical targets. Reversals count donor years that change the sign, out of 22. The 1997--2025 row pools the three periods above it.",
        "llrrrrrr",r"Period & Targets & Entry & Masked & Reversals & Occupancy & Masked & Reversals",b)

def radio(s,out):
    b = []
    entries = [("f-vs-x",r"$x\to f$"),("half-vs-x",r"$x\to$ midpoint"),
               ("trend-vs-x",r"$x\to$ trend")]+[(k+"_plus-vs-"+k,k+r"$\to$"+k+r"$^+$") for k in ARMS]
    for comp,label in entries:
        if label.startswith("H"):
            b.append(r"\midrule")
        line = [label]
        for h in LEADS:
            if comp[0] in "PQ" and h==69:
                line.extend(["--"]*3)
                continue
            if comp=="trend-vs-x":
                before = s.score(f"{h}_f-vs-x")[0]
                after = s.score(f"{h}_G_plus-vs-trend")[0]
                diff = after-before
            else:
                before,after,diff = s.score(f"{h}_{comp}")
            if comp[0] in ARMS:
                r = s.joint(f"{h}_{comp}")
                must(abs(float(r["estimate"])-diff)<1e-8,comp)
            line.extend([f"{before:.3f}",f"{after:.3f}",signed(diff)])
        b.append(line)
    table(out,"fusion",r"Flux MAE in solar flux units on all 1,004 dates per lead. Above the line, replace the observation $x$ with another rule. Below, add the current forecast to the named model. Changes use unrounded scores. P and Q have no earlier same-target forecast at 69~h.",
        "lrrrrrrrrr",r"Comparison & \multicolumn{3}{c}{21 h} & \multicolumn{3}{c}{45 h} & \multicolumn{3}{c}{69 h}\\"
        "\n"+r"\cmidrule(lr){2-4}\cmidrule(lr){5-7}\cmidrule(l){8-10}"+ "\n"+r" & Before & After & Change & Before & After & Change & Before & After & Change",b)
    b = []
    lines = [("f-vs-x",r"$f-x$")]
    for arm in ARMS:
        lines.append((arm+"_plus-vs-"+arm,arm+r"$^+$ vs "+arm))
    for contrast,word in [("innovation","Residual"),("copy","Copy")]:
        for arm in ("H","P"):
            lines.append((arm+"_"+contrast+"-vs-"+arm,word+" vs "+arm))
    for arm in ("G","Q","H","P"):
        for test,l in (("x","$x$"),("half","midpoint"),("trend","trend")):
            lines.append((arm+"_plus-vs-"+test,arm+r"$^+$ vs "+l))
    count = 0
    for j,(c,t) in enumerate(lines):
        if j in (1,6,10,16):
            b.append(r"\midrule")
        row = [t]
        for h in LEADS:
            if c[0] in ("P","Q") and h==69:
                row.extend(["--"]*2)
            else:
                field = f"{h}_{c}"
                r = s.joint(field)
                count += 1
                row.extend([signed(r["estimate"]),band(r)])
        b.append(row)
    must(count==56,"Missing controls")
    table(out,"simul",r"All 56 joint comparisons of the radio stress test. Difference in scheduled MAE (sfu), first minus second. Bands use 56-day target blocks. Residual adds only the part of $f-x$ orthogonal to the base design in training. Copy adds another $x$. A dash is structural.",
        "lrrrrrr",r"Contrast & 21 h & Joint 95\% & 45 h & Joint 95\% & 69 h & Joint 95\%",b)
    b = []
    for comp,label in entries+[(k+"_plus-vs-half",k+"$^+$ vs midpoint") for k in ("G","Q")]:
        if comp=="trend-vs-x":
            continue
        if comp[0] in "HG" and comp.endswith(("vs-H","vs-half")):
            b.append(r"\midrule")
        row = [label]
        for h in LEADS:
            if h==69 and comp[0] in "PQ":
                row.extend(["--"]*3)
            else:
                row.extend(signed(s.score(f"{h}_{comp}",y)[2]) for y in ("2024","2025","2026"))
        b.append(row)
    table(out,"folds",r"Annual differences in MAE (sfu). Each entry is the new score minus the reference. The final year has nine months. These splits are descriptive and share training data.",
        "lrrrrrrrrr",r"Comparison & \multicolumn{3}{c}{21 h} & \multicolumn{3}{c}{45 h} & \multicolumn{3}{c}{69 h}\\"
        "\n"+r"\cmidrule(lr){2-4}\cmidrule(lr){5-7}\cmidrule(l){8-10}"+"\n"+r" & 2024 & 2025 & 2026 & 2024 & 2025 & 2026 & 2024 & 2025 & 2026",b)
    b = []
    for k in ("f",*ARMS):
        r = s.pick("bounds",contrast="all_"+k)
        values = [r["estimate"],r["lower_3000"],r["upper_3000"],r["lower_10800"],r["upper_10800"]]
        col = [r"$f$ vs $x$" if k=="f" else k+"$^+$ vs "+k]+[signed(x) for x in values]
        counts = []
        for h in LEADS:
            if k in "PQ" and h==69:
                counts.append("--")
            else:
                c = f"{h}_f-vs-x" if k=="f" else f"{h}_{k}_plus-vs-{k}"
                counts.append(s.pick("bounds",contrast=c)["files_cap"])
        b.append(col+[r["files_cap"]]+counts)
    table(out,"files",r"Robustness to extra delay. Average MAE difference over three leads (sfu). Low and high are attainable limits if each report can be delayed by the stated number of minutes. The last four columns count the fewest reports delayed to reverse each sign at 180~min, for the pooled score or a single lead. P and Q use H and G at 69~h in the pooled score.",
        "lrrrrrrrrr",r"Comparison & No delay & \multicolumn{2}{c}{50 min} & \multicolumn{2}{c}{180 min} & \multicolumn{4}{c}{Files for reversal}\\"
        "\n"+r"\cmidrule(lr){3-4}\cmidrule(lr){5-6}\cmidrule(l){7-10}"+"\n"+r" & & Low & High & Low & High & Pooled & 21 h & 45 h & 69 h",b)


def generate(base,delays,out,plots=True):
    out.mkdir(exist_ok=False,parents=True)
    s = Source(base,delays)
    storm(s,out)
    radio(s,out)
    if plots:
        from display import render
        render(s,out/"figures")
    (out/"queries.json").write_bytes((json.dumps(s.traces,indent=2,sort_keys=True)+"\n").encode("ascii"))
    print("Verified",len(s.cache),"queries,",len(list(out.glob("*.tex"))),"tables")


if __name__=="__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for k in ("increment_results","limits","out"):
        p.add_argument(k,type=Path)
    p.add_argument("--tables-only",action="store_true")
    a = p.parse_args()
    generate(a.increment_results,a.limits,a.out,not a.tables_only)
