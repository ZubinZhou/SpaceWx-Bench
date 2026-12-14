"""Draw the two study clocks and check the illustrated bulletin against its source."""
from pathlib import Path
import argparse
import csv
import os
from datetime import datetime, timezone, timedelta
import json


def build(root, output):
    os.environ["SOURCE_DATE_EPOCH"] = "1797174594"
    import matplotlib
    matplotlib.use("Agg")
    from matplotlib import pyplot as plt
    from matplotlib.patches import Rectangle
    def entry(name, **q):
        with (root/"radio/data"/(name+".csv")).open(encoding="utf8") as f:
            records = [r for r in csv.DictReader(f) if all(r[k] == v for k,v in q.items())]
        if len(records) != 1:
            raise ValueError((q, len(records)))
        return records[0]
    origin, target = "2024-01-01", "2024-01-02"
    r = entry("report", date=origin, status="ready")
    metadata = entry("documents", doc=r["doc"])
    f = entry("values", date=target, doc=r["doc"])
    verification = entry("daily", date=target, primary="1")
    flux, prediction, y = [int(z["flux"]) for z in (r, f, verification)]
    def stamp(s):
        return datetime.fromisoformat(s.replace("Z", "+00:00"))
    proxy = max(stamp(metadata["issued_utc"])+timedelta(seconds=59), stamp(metadata["archive_utc"]))
    end = datetime(2024,1,1,23,tzinfo=timezone.utc)
    slack = (end-proxy).total_seconds()
    if not (slack == 3541 and proxy == stamp(r["release"]) and
            (flux, prediction, y) == (136, 140, 142) and stamp(verification["eligible_utc"])>end):
        raise ValueError("Check the illustration against this edition")
    output.mkdir(exist_ok=False,parents=True)
    plt.rcParams.update({"pdf.fonttype":42,"font.family":"DejaVu Sans","font.size":8})
    fig = plt.figure(figsize=(7.05, 2.34))
    ax = fig.add_axes([0,0,1,1])
    ax.set(xlim=(0,705),ylim=(0,234))
    ax.axis("off")
    dark, blue, rust, pale, line = "#132e46","#036b7c","#ae4214","#e7f3f5","#b7c5d0"
    def label(x, y, s, c=dark, size=8, bold=False, ha="left"):
        ax.text(x,y,s,va="center",ha=ha,fontsize=size,color=c,
                fontweight="bold" if bold else "normal")
    def box(x, y, w, h, bg):
        ax.add_patch(Rectangle((x,y),w,h,facecolor=bg,edgecolor="none"))
    def arrow(x,y,x2,y2):
        ax.annotate("",(x2,y2),(x,y),arrowprops=dict(arrowstyle="-|>",lw=.8,
                    color=dark,shrinkA=0,shrinkB=0))
    def rule(x,y,u,v,width=.65,c=line):
        ax.plot((x,u),(y,v),color=c,lw=width)
    label(5,220,"A    Choose an observation bundle",size=9.1,bold=True)
    label(370,220,"B    Admit a dated report",size=9.1,bold=True)
    label(5,198,"D2   ·   Simulated history, hours relative to target",size=7.7)
    label(370,198,"D6   ·   Recorded RSGA, 1 January 2024 UTC",size=7.7)
    rule(353,10,353,228)
    for x, txt in [(57,"Earlier window"),(190,"New window")]:
        label(x,173,txt,blue,bold=True)
    for y0, txt, new, color in [(148,"Dst","D",blue),(122,"Wind","W",rust)]:
        label(5,y0,txt)
        box(56,y0-11,123,22,"#eaf0f5")
        label(117,y0,"Kept in both",ha="center")
        box(188,y0-11,120,22,color)
        label(248,y0,"Only if choosing "+new,"white",7.7,True,"center")
    for x,s in [(56,"−73"),(159,"−50"),(190,"−49"),(282,"−26")]:
        label(x,100,s,size=7.3)
    arrow(56,87,339,87)
    for x,s in [(183,"Issue −48"), (313,"Issue −24")]:
        rule(x,82,x,91,1,dark)
        label(x,69,s,ha="center",bold=True)
    label(5,41,"Choose before seeing the new values or their gaps.",blue,7.9,True)
    label(5,19,"Each decision applies to two indices and two events.",size=7.7)
    box(371,122,204,58,pale)
    label(381,165,"22:00:59  ·  Release proxy",blue,8,True)
    label(381,141,"Observed 136    Forecast 140",dark,8)
    arrow(577,151,620,151)
    rule(626,121,626,184,1.2,rust)
    label(635,165,"23:00",rust,8.2,True)
    label(635,141,"Decision",size=7.4)
    label(371,103,"3,541 s of slack. One more second removes both values.",size=7.5)
    rule(371,88,699,88)
    label(371,68,"Verification only",rust,8,True)
    label(485,68,"2 January, nominal 20:00 UTC",size=7.6)
    label(371,41,"Target 142   ·   Absolute errors 6 and 2 sfu",dark,8.2,True)
    label(371,19,"Forecast minus carrying the observation forward = −4 sfu",size=7.35)
    fig.savefig(output/"value-clock.pdf",metadata={"Creator":"SpaceWx-Bench"})
    plt.close(fig)
    obj=dict(example=r["doc"], proxy=r["release"], slack=int(slack), observation=flux, forecast=prediction,
             verification=y, target=target, delta=abs(prediction-y)-abs(flux-y))
    (output/"trace.json").write_bytes((json.dumps(obj,indent=2,sort_keys=True)+"\n").encode("ascii"))
    print(obj)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("experiments",type=Path)
    p.add_argument("out",type=Path)
    args=p.parse_args()
    build(args.experiments,args.out)
