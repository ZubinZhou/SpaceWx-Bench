"""Generate the comparison figure and cost table directly from the audit output."""
import csv
from fractions import Fraction
from pathlib import Path

PANELS = [("radio_3542_f","Flux, direct"),("radio_3542_half","Flux, midpoint"),
          ("radio_3542_all10","Flux, ten tests"),("iem_2023-25","IEM 2023--25"),
          ("ncei_2023-25","NCEI 2023--25"),("iem_2026","IEM 2026"),("ncei_2026","NCEI 2026")]


def read(file):
    with file.open(encoding="utf8", newline="") as f:
        return list(csv.DictReader(f))


def need(condition, details):
    if not condition:
        raise ValueError(details)


def index(folder):
    test = read(folder/"matched/comparison.csv")
    limits = read(folder/"size/limits.csv")
    need(len(test)==75 and len(limits)==46,"Wrong panel grid")
    need(all(x["uniform_reversal"]=="0" for x in test),"Uniform delays")
    need(all(len({x[k+"_joint"]for k in ("all","current","zero")})==1 for x in test),"Equal budgets")
    return ({(x["panel"],x["ratio"]):x for x in test},
            {(x["panel"],x["unit"]):x for x in limits})


def picture(folder):
    cost, bound=index(folder)
    lines = [
        r"\begingroup\setlength{\unitlength}{1pt}\sffamily\footnotesize",
        r"\definecolor{ink}{HTML}{172D44}\definecolor{ocean}{HTML}{006357}",
        r"\definecolor{orange}{HTML}{A43C0C}\definecolor{grid}{HTML}{B3C5CD}",
        r"\definecolor{paperblue}{HTML}{E7F3F4}\color{ink}",
        r"\begin{picture}(501,142)"
    ]
    def put(x,y,text):
        lines.append(r"\put("+f"{x:.2f},{y:.2f}"+"){"+text+"}")
    def label(x,y,text,side="c",style=""):
        put(x,y,r"\makebox(0,0)["+side+"]{"+style+text+"}")
    def rect(x,y,w,h,color):
        put(x,y,r"\color{"+color+r"}\rule{"+f"{w:.2f}pt"+"}{"+f"{h:.2f}pt"+"}")
    def point(x,y,filled):
        if filled:
            put(x,y,r"\color{ocean}\circle*{4.4}")
        else:
            put(x,y,r"\color{orange}\linethickness{.9pt}\circle{7.1}")
    def sx(percent):
        return 256+percent*.765
    rect(0,68,500,14,"paperblue")
    rect(236,3,.5,136,"grid")
    label(3,135,"A\\quad Minimum disruption for a sign change","l",r"\bfseries ")
    label(248,135,r"B\quad Largest reverse gap (\% of original)","l",r"\bfseries ")
    label(3,119,"Comparison","l")
    for x,title,unit in [(108,"Separate","files"),(156,"Shared","files"),(207,"One run","days")]:
        label(x,123,title)
        label(x,114,unit,"c",r"\scriptsize ")
    for value in (0,50,100,150,200):
        x=sx(value)
        label(x,119,str(value))
        rect(x,4,.40,107,"grid")
    point(430,123,True)
    point(430,113,False)
    label(438,123,"Shared","l",r"\bfseries\color{ocean} ")
    label(438,113,"Separate","l",r"\color{orange} ")
    rect(0,108,229,.5,"ink")
    rect(246,108,171,.5,"ink")
    rect(0,64.7,229,.4,"grid")
    rect(246,64.7,254,.4,"grid")
    for (code,title),y in zip(PANELS,[101,88,75,57,43,29,15],strict=True):
        row=cost[code,"0.0"]
        b=bound[code,"relative"]
        lo,hi=(float(Fraction(b[k]))*100 for k in ("lower_exact","upper_exact"))
        sep=float(b["weakest_separate"])*100
        need(f"{lo:.1f}"==f"{hi:.1f}","Ambiguous rounding")
        emph = r"\bfseries " if "all10" in code else ""
        label(3,y,title,"l",emph)
        for x,f in zip([108,156,207],["all_lower","all_joint","range_days"]):
            label(x,y,row[f] or "none","c",emph)
        a,z=sx(lo),sx(sep)
        if z>a+.15:
            rect(a,y-.5,z-a,1,"ink")
        point(z,y,False)
        point(a,y,True)
        label(455,y,f"{lo:.1f}","r",r"\bfseries\color{ocean} ")
        label(463,y,"/")
        label(495,y,f"{sep:.1f}","r",r"\color{orange} ")
    rect(0,5,229,.5,"ink")
    rect(246,5,254,.5,"ink")
    lines.extend([r"\end{picture}",r"\endgroup"])
    return ("\n".join(lines)+"\n").encode()


def table(folder):
    tests, limits=index(folder)
    lines=[r"\begin{table*}[t]",
           r"\caption{Which reversals are possible? Each cell under a threshold gives the largest separate minimum and the shared minimum in files. A dash denotes impossibility. The final columns remove the file budget and report the weakest separate maximum and a bracket on the largest common reversal in sfu. Relative thresholds use each comparison's original magnitude. The 2026 panels end in September.}",
           r"\label{tab:common-size}\centering\footnotesize",
           r"\setlength{\tabcolsep}{2.5pt}",
           r"\begin{tabular*}{\textwidth}{@{\extracolsep{\fill}}llrrrll@{}}\toprule",
           r"Panel & Cap (s) & Strict sign & Beyond half & Beyond full & Separate (sfu) & Shared (sfu)\\\midrule"]
    groups=[("all10","Ten regressions"),("H","H"),("P","P"),("G","G"),("Q","Q"),("f","Direct"),("half","Midpoint")]
    def pair(name,r):
        row=tests[name,r]
        return (row["all_lower"] or "--")+" / "+(row["all_joint"] or "--")
    for number,(name,title) in enumerate([("radio_"+str(c)+"_"+code,label)
               for c in (3541,3542,10800) for code,label in groups]+PANELS[3:]):
        row=tests[name,"0.0"]
        if number in (7,14,21):
            lines.append(r"\midrule")
        vals=[title,f"{int(row['cap']):,}"]+[pair(name,r) for r in ("0.0","0.5","1.0")]
        if name.startswith("radio"):
            rec=limits[name,"sfu"]
            low,high=(Fraction(rec[k])*1000 for k in ("lower_exact","upper_exact"))
            vals.append(f"{float(rec['weakest_separate']):.3f}")
            vals.append(f"$[{(low//1)/1000:.3f},{-((-high)//1)/1000:.3f}]$")
        else:
            vals+=["mixed units","mixed units"]
        lines.append(" & ".join(vals)+r"\\")
    lines+=[r"\bottomrule\end{tabular*}",r"\end{table*}"]
    return ("\n".join(lines)+"\n").encode()


def render(folder):
    return {"audit-figure.tex":picture(folder),"audit-sizes.tex":table(folder)}


if __name__=="__main__":
    import sys
    for key,blob in render(Path(sys.argv[1])).items():
        with (Path(sys.argv[2])/key).open("xb")as f:
            f.write(blob)
