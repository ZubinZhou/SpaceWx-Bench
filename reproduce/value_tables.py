"""Recreate the update study tables and figures from public result files.

Python 3.9+ with Matplotlib 3.9.4 for PDF figures. No archive credentials.
Pass the companions/ directory from full-materials and an empty destination.
"""
import argparse
import csv
import hashlib
import json
import os
from pathlib import Path


def check(ok, msg):
    if not ok:
        raise ValueError(msg)


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def table(out, name, caption, header, rows, spec, wide=False):
    width, star = (r"\textwidth", "*") if wide else (r"\columnwidth", "")
    lines = [r"\begin{table"+star+r"}[t]", r"\caption{"+caption+"}", r"\label{tab:"+name+"}",
             r"\centering\footnotesize\setlength{\tabcolsep}{1.7pt}",
             r"\begin{tabular*}{"+width+r"}{@{\extracolsep{\fill}}"+spec+"@{}}",
             r"\toprule", header+r"\\", r"\midrule"]
    for r in rows:
        if isinstance(r, str):
            lines.append(r)
            continue
        check(len(r) == len(spec), "Shape "+name)
        lines.append(" & ".join(r)+r"\\")
    lines += [r"\bottomrule", r"\end{tabular*}", r"\end{table"+star+"}", ""]
    (out/("value-"+name+".tex")).write_bytes("\n".join(lines).encode("utf8"))


def signed(x, n):
    return "$"+format(float(x), f"+.{n}f")+"$"


def limits(row, n, x="low", y="high"):
    return f'$[{float(row[x]):+.{n}f},{float(row[y]):+.{n}f}]$'


def run(directory, out, plots=True):
    out.mkdir(parents=True, exist_ok=False)
    used = {}
    sources = {}
    def one(file, **query):
        key = file+".csv"
        if key not in sources:
            path = directory/key
            with path.open(encoding="ascii", newline="") as f:
                sources[key] = list(csv.DictReader(f, strict=True))
            used[key] = {"sha256":sha(path), "rows":{}}
        request = {k:str(v) for k,v in query.items()}
        rows = [(i,r) for i,r in enumerate(sources[key], 2)
                if all(r[k]==v for k,v in request.items())]
        check(len(rows)==1, (file, query, len(rows)))
        i, row = rows[0]
        used[key]["rows"][str(i)] = row
        return row
    def refresh(name, **kwargs):
        return one("refresh/results/"+name, **kwargs)
    tasks = ("Dst", "Kp", "entry", "occupancy")
    labels = ("Dst (nT)", "Kp", "Entry", "Occupancy")
    full = "1975-2025"
    body = []
    for task, label, digits in zip(tasks, labels, (3,4,5,5)):
        sel = dict(period=full, learner="tree", task=task)
        records = [refresh("metrics/scores", view=view, **sel)
                   for view in ("h48", "h48_24D", "h48_24W", "h48_24B", "h24")]
        c = refresh("metrics/joint", span=28, old=48, new=24, **sel)
        scores = [float(x["score"]) for x in records]
        check(all(r["n"]=="147800" for r in records) and c["family"]=="12"
              and abs(scores[1]-scores[2]-float(c["delta"])) < 1e-8, "D2 task")
        body.append([label]+[f"{v:.{digits}f}" for v in scores]+
                    [signed(c["delta"], digits), limits(c, digits)])
    table(out, "view", r"Which observations should arrive next? On 147,800 D2 targets in 1975--2025, "
          r"tree models keep the 48~h history and add the new 24~h window of Dst (D), solar wind (W) "
          r"or both. New only drops the old window. Lower RMSE (first two rows) or Brier score is better. "
          r"Negative D$-$W favors D. Bands cover all four outcomes and three update pairs jointly "
          r"(28-day blocks).", r"Target & Old & Add D & Add W & Both & New only & D$-$W & Joint 95\%",
          body,"lrrrrrrr", True)
    body = []
    for learner in ("tree", "linear", "attention"):
        for sample in ("all", "midnight"):
            sel = dict(period=full, learner=learner, sample=sample, old=48, new=24)
            records = [refresh("diagnostics/nesting", comparison=k, **sel)
                       for k in ("E_E", "O_O", "ordered_E", "ordered_O")]
            body.append([learner.capitalize(), "All" if sample=="all" else "00"]+
                        [signed(1000*float(r["delta"]), 2) for r in records])
    table(out, "event", r"D$-$W Brier gaps times 1,000. The last two columns pool probabilities when "
          r"entry (E) exceeds occupancy (O). All uses 147,800 targets, 00 uses the 18,475 "
          r"disjoint midnight windows. The two event definitions need not favor the same stream.",
          "Model & UTC & E & O & E pooled & O pooled", body,"llrrrr")
    body = []
    for s, name in (("test_a","2001--04"), ("test_b","2011--13"), ("test_c","2019--20")):
        for source in ("O", "M"):
            row = [name,source]
            for model in ("tree","linear","attention"):
                v = refresh("families/joint", segment=s, feed=source, learner=model)
                check(v["gate"]=="45" and v["extra_hours"]=="0" and v["task"]=="Dst"
                      and v["first"]=="intact" and v["second"]=="plain","Transfer")
                row.append(signed(v["delta"],3)+" "+limits(v,3))
            body.append(row)
    table(out, "train", r"Training with missing intervals. Dst RMSE differences in nT, trained with "
          r"additional intact gap patterns minus ordinary training, on the same 48 to 24~h wind "
          r"update. Negative favors extra gaps. O is OMNI2 and M is MagNet (45 valid minutes). "
          r"Joint 95\% bands cover these 18 contrasts. Only the new wind history changes between O and M.",
          "Test segment & Feed & Tree & Ridge & Attention", body, "llrrr", True)
    body = []
    for p, title in (("2023-25","2023--25"), ("2026","2026")):
        for task in ("D4", "D5"):
            for clock in ("iem-end","ncei-end"):
                r=one("arrival/results/summary",clock=clock,period=p,task=task)
                check(r["file_flip"] and not r["common_flip"], "Clock")
                digits = 4 if task == "D4" else 5
                body.append([title, task, clock.split("-")[0].upper(), r["issued"],
                             signed(r["delta"], digits), r["file_flip"], r["reverse_files"]])
    table(out, "slack", r"Update at 12:35 UTC with minute-end timestamps. Issued counts eligible "
          r"new reports. $\Delta$ is Kp MAE (D4) or Brier change (D5) over the scheduled set. "
          r"Seconds and files are separate minima for a strict reversal. No common delay reverses "
          r"these signs within three hours. All pointwise 28-day intervals cover zero.",
          r"Period & & Copy & Issued & $\Delta$ & Sec. & Files", body,"lllrrrr")
    body = []
    for lead in (21,45,69):
        for p, title in (("2023-25","2023--25"),("2026","2026")):
            base=one("arrival/results/summary",period=p,clock=f"rsga-{lead}",task="D6-half")
            row=[str(lead),title,base["issued"]]
            for name in ("obs", "forecast", "trend"):
                sel=dict(lead=lead, period=p, control=name)
                r=one("arrival/alternatives/simultaneous",span=28,**sel)
                r56=one("arrival/alternatives/simultaneous",span=56,**sel)
                check(r["delta"]==r56["delta"] and (name!="obs" or base["delta"]==r["delta"]), "Controls")
                row.append(signed(r["delta"], 2)+" "+limits(r,2,"joint_low","joint_high"))
            body.append(row+[base["reverse_files"]])
    table(out,"half", r"Does a forecast add to the observation in the same report? The midpoint "
          r"minus each control in scheduled F10.7 MAE (sfu). Negative favors the midpoint. "
          r"Issued counts eligible pairs. Joint 95\% bands cover 54 comparisons (28-day blocks). "
          r"Files counts the fewest delayed files that can reverse the comparison with persistence.",
          r"Hours & Period & Issued & Observation & Forecast & Local trend & Files",body,"rlrrrrr",True)
    if plots:
        draw(out, one, refresh, tasks, labels)
    (out/"value-inputs.json").write_bytes((json.dumps(used, sort_keys=True, indent=2)+"\n").encode("ascii"))
    print(len(used), "result files", sum(len(x["rows"]) for x in used.values()), "source rows")


def draw(out, one, refresh, tasks, labels):
    os.environ["SOURCE_DATE_EPOCH"]="1797174594"
    import matplotlib
    matplotlib.use("Agg")
    from matplotlib import pyplot as plt
    import numpy as np
    from matplotlib.lines import Line2D
    from matplotlib.ticker import MaxNLocator
    plt.rcParams.update({"font.family":"DejaVu Sans","font.size":8,"pdf.fonttype":42,
                         "axes.spines.top":False,"axes.spines.right":False,
                         "axes.spines.left":False,"axes.edgecolor":"#9dabbe",
                         "axes.labelcolor":"#183450", "axes.titlecolor":"#183450",
                         "text.color":"#183450","xtick.color":"#183450","ytick.color":"#183450",
                         "xtick.major.size":2,"ytick.major.size":0,"legend.frameon":False})
    blue, orange, ink = "#006d84", "#b1420a", "#183450"
    figdir=out/"figures"
    figdir.mkdir()
    def finish(fig, name):
        fig.savefig(figdir/("value-"+name+".pdf"),metadata={"Creator":"SpaceWx-Bench"})
        plt.close(fig)
    def point(ax, y, r, color, marker, scale=1., low="low", high="high"):
        est, a, b = [float(r[k])*scale for k in ("delta", low, high)]
        ax.hlines(y,a,b,color=color,linewidth=1.1)
        ax.plot(est,y,marker=marker,color=color,markersize=4.2)
    fig, ax = plt.subplots(figsize=(3.38,2.33))
    fig.subplots_adjust(left=.14,bottom=.19,right=.98,top=.80)
    ax.axvline(0, color=ink,linewidth=.8)
    ax.set_yticks(list(range(6)),["72 h","69 h","48 h","45 h","24 h","21 h"])
    ax.set_ylim(5.55,-.56)
    ax.set_xlim(-5.35,5.5)
    for j in (0,2,4):
        ax.axhspan(j-.5,j+.5,color="#eef4f7",zorder=-5)
    for i,h in enumerate((72,69,48,45,24,21)):
        pair = []
        for study, ref, shift, color, marker in (("original","original",-.16,orange,"o"),
                                                ("available","current",.16,blue,"s")):
            r = one("radio/results/info/contrasts", era="2023-25", study=study,
                    lead=h, first="combined", second=ref, sample="all")
            pair.append(r["mae_first"])
            point(ax,i+shift,r,color,marker,low="low28",high="high28")
        check(pair[0]==pair[1],"Same forecast")
    ax.set_xlabel("Combined − persistence, MAE (sfu)",labelpad=2)
    ax.legend(handles=[Line2D([],[],color=orange,marker="o",lw=1,label="DAYIND"),
                       Line2D([],[],color=blue,marker="s",lw=1,label="Allow RSGA")],
              loc="lower center",bbox_to_anchor=(.5,1),ncol=2,fontsize=7.5,columnspacing=1.3)
    finish(fig,"flux")
    fig, axes=plt.subplots(1,4,figsize=(7.04,2.46))
    fig.subplots_adjust(wspace=.19,left=.104,right=.985,bottom=.25,top=.8)
    for j,(task,ax) in enumerate(zip(tasks,axes)):
        scale = 1000 if j>=2 else 1
        ax.set_title((labels[j] if j<2 else labels[j]+r" ($\times 10^3$)"),fontsize=8.5,weight="bold")
        ax.axvline(0,color=ink,lw=.8)
        ax.set_ylim(4.44,-.5)
        ax.set_yticks(range(5),["1975–84","1985–96","1997–09","2010–22","2023–25"] if not j else [])
        for i,era in enumerate(("1975-1984","1985-1996","1997-2009","2010-2022","2023-2025")):
            if i%2==0:
                ax.axhspan(i-.49,i+.49,color="#eef4f7",zorder=-5)
            for mod,shift,color,mark in (("tree",-.25,blue,"o"),("linear",0,orange,"^"),
                                          ("attention",.25,ink,"s")):
                r=refresh("metrics/differences",period=era,span=28,learner=mod,
                          task=task,first="h48_24D",second="h48_24W")
                point(ax,i+shift,r,color,mark,scale)
        ax.xaxis.set_major_locator(MaxNLocator(nbins=4))
        ax.tick_params(axis="x",labelsize=7.5)
    fig.legend(handles=[Line2D([],[],color=c,marker=m,lw=1,label=name)
                        for c,m,name in ((blue,"o","Tree"),(orange,"^","Ridge"),(ink,"s","Attention"))],
               loc="upper center",bbox_to_anchor=(.53,.18),ncol=3)
    finish(fig,"eras")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("companions", type=Path)
    p.add_argument("out", type=Path)
    p.add_argument("--tables-only", action="store_true")
    args=p.parse_args()
    run(args.companions, args.out, not args.tables_only)
