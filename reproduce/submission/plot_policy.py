"""Draw a vector figure in TeX directly from the four final policy bands."""
import csv
from decimal import Decimal
from pathlib import Path
import sys

def draw(file):
    with file.open(encoding="utf8",newline="") as stream:
        table = [r for r in csv.DictReader(stream) if r["family"] == "93"]
    if len(table)!=372:
        raise ValueError("Wrong family")
    lines = [r"\begin{figure*}[t]",r"\centering",r"\begingroup",
             r"\definecolor{Ink}{HTML}{173047}",r"\definecolor{Sea}{HTML}{00696B}",
             r"\definecolor{Muted}{HTML}{425D72}",r"\definecolor{Pale}{HTML}{EDF3F5}",
             r"\definecolor{Grid}{HTML}{C5D2DA}",r"\definecolor{Edge}{HTML}{903E13}",
             r"\sffamily\small\color{Ink}",r"\setlength{\unitlength}{.002\textwidth}",
             r"\begin{picture}(500,114)"]
    def put(x, y, content):
        lines.append(r"\put("+f"{x:.3f},{114-y:.3f}"+"){"+content+"}")
    def text(x, y, label, color="Ink", bold=False, align="l"):
        put(x,y,r"\makebox(0,0)["+align+r"]{\color{"+color+"}"+(r"\bfseries " if bold else "")+label+"}")
    def line(x, y, length, color, lw=.65, vertical=False):
        direction = "0,-1" if vertical else "1,0"
        put(x,y,r"\color{"+color+r"}\linethickness{"+str(lw)+r"pt}\line("+direction+"){"+f"{length:.3f}"+"}")
    for origin, title, rows in [
        (1, "A\\quad Compared with the global blend", [("D-C","Split"),("fixed-C","Fixed")]),
        (257, "B\\quad Compared with the online split", [("fixed-D","Fixed"),("frozen-D","Frozen")])]:
        text(origin,6,title,bold=True)
        x0=origin+75
        pos=lambda value: x0+(float(value)+1.0)*82
        line(origin,54,241,"Pale",25)
        for tick,label in [(-1,"$-1.0$"),(-.5,"$-0.5$"),(0,"0"),(.5,"$+0.5$")]:
            line(pos(tick),15,79,"Ink" if tick==0 else "Grid",.75 if tick==0 else .5,True)
            text(pos(tick),103,label,"Muted",align="c")
        for i,h in enumerate([21,45,69]):
            top=21+27*i
            text(origin,top+6,str(h)+" h",bold=True)
            for j,(key,label) in enumerate(rows):
                y=top+j*12
                cell=[r for r in table if r["contrast"]==f"{h}_{key}"]
                if (len(cell)!=4 or len({r["estimate"] for r in cell})!=1 or
                    {(r["clock"],r["width"]) for r in cell}!={(a,b) for a in ["target","decision"] for b in ["28","56"]}):
                    raise ValueError("Incomplete contrast "+key)
                low=min(Decimal(r["low"]) for r in cell)
                high=max(Decimal(r["high"]) for r in cell)
                mean=Decimal(cell[0]["estimate"])
                if not Decimal("-1")<low<=mean<=high<Decimal(".5"):
                    raise ValueError("Axes")
                resolved=high<0 or low>0
                color="Sea" if high<0 else "Edge" if low>0 else "Muted"
                text(origin+29,y,label,color,resolved)
                a,b,m=map(pos,(low, high, mean))
                line(a,y,b-a,color,1.6 if resolved else 1)
                line(a,y-2.3,4.6,color,1,True)
                line(b,y-2.3,4.6,color,1,True)
                put(m,y,r"\color{"+color+r"}\circle*{4.8}")
                if not resolved:
                    put(m,y,r"\color{white}\circle*{2.4}")
                text(origin+241,y,f"$"+f"{mean:+.3f}"+"$",color,resolved,"r")
    line(249,1,108,"Grid",.65,True)
    lines.extend([r"\end{picture}",r"\endgroup",
        r"\caption{Grouping by direction and continuing to fit weights answer different questions. Points give the named rule's MAE minus the panel comparator's (sfu). Lines span the outer endpoints of four simultaneous 95\% bands over 93 contrasts. A filled point means all four bands exclude zero. At 45~h both rules in A beat the global blend. None in B separates from the online split.}",
        r"\Description{Two panels on the same scale. Split and Fixed have differences near minus 0.52 and minus 0.53 at 45 hours against Global. The six Fixed or Frozen contrasts against Split are near zero with spans crossing zero.}",
        r"\label{fig:direction}",r"\end{figure*}",""])
    return "\n".join(lines)


if __name__=="__main__":
    Path(sys.argv[2]).write_bytes(draw(Path(sys.argv[1])).encode())
