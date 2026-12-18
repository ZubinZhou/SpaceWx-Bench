"""Optional plot from public summary rows. Requires matplotlib."""
from pathlib import Path
import csv
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.ticker import MultipleLocator

src=Path(__file__).resolve().parent
def load(k):
    with (src/"results"/(k+".csv")).open() as f:
        return list(csv.DictReader(f))
ink="#19344C"
teal="#007B79"
muted="#506579"
orange="#BE5228"
plt.rcParams.update({"font.size":10,"text.color":ink,"axes.labelcolor":muted,"xtick.color":muted,
                     "ytick.color":ink,"font.family":"DejaVu Sans","pdf.fonttype":42})
fig=plt.figure(figsize=(10.5,7.25))
def axes(rect):
    ax=fig.add_axes(rect)
    for s in ax.spines.values():
        s.set_visible(False)
    ax.tick_params(length=0,pad=7)
    ax.set_axisbelow(True)
    ax.grid(axis="x",color="#DFE6EB",lw=.8)
    return ax
fig.text(.032,.947,"A    Equal Kp peaks, different warning times",size=15,weight="bold")
fig.text(.032,.912,"The two highest peaks reached Kp 8⅔. Each row tracks decisions for bins within one episode.",size=10.4)
a=axes([.203,.677,.717,.188])
a.axvspan(-12,0,color="#FBEEE6",zorder=-5)
a.axvline(-12,color=orange,ls="--",lw=1.25)
a.set(xlim=(-50,1.7),ylim=(-.4,3.52),yticks=[3,2,1,0],yticklabels=["48 h","24 h","48 h","24 h"],
      xticks=[-48,-42,-36,-30,-24,-18,-12,-6,0])
a.set_xlabel("Decision time relative to episode onset (hours)",labelpad=5)
a.axhline(1.5,lw=.85,color="#BFCDD4")
T=load("timeline")
for i,date in enumerate(sorted(set(r["onset"] for r in T))):
    a.text(-62,2.5-i*2,["12 Nov 2025","19 Jan 2026"][i],va="center",weight="bold")
    for r in T:
        if r["onset"]!=date or int(r["notice_at_issue"])<0:
            continue
        x=-int(r["notice_at_issue"])
        y=2-i*2+int(r["lead"]=="48")
        flag="linear" in r["alerting_services"]
        assert flag==("mlp" in r["alerting_services"]) and r["after_services"]==r["alerting_services"]
        c=(teal if x<=-12 else orange) if flag else "#ADBDC9"
        a.scatter(x,y,s=54,color=c,marker="o" if flag else "x",lw=1.6,zorder=4)
        if (i,x,y) in [(0,-42,3),(1,-3,0)]:
            a.annotate(str(-x)+" h",(x,y),(-4,10),textcoords="offset points",color=c,weight="bold",ha="center")
a.legend(handles=[Line2D([],[],marker=m,color=c,ls="none",label=k)for m,c,k in [
    ("o",teal,"Timely alert"),("o",orange,"Less than 12 h notice"),("x","#94A7B6","No alert")]],
    loc="upper center",bbox_to_anchor=(.44,-.36),ncol=3,frameon=False)
fig.text(.032,.527,"Linear and MLP agreed through onset. Removing the latest bulletin at the 24 h onset decision left both first alerts unchanged.",size=9.5,color=muted)
fig.text(.032,.455,"B    How much does longer history reduce the value of a bulletin?",size=14,weight="bold")
fig.text(.032,.419,"Short-history gain minus 27-day gain, pooled over 981 issue dates and three leads. Positive values indicate attenuation.",size=10)
a=axes([.234,.147,.58,.222])
a.set(xlim=(-.3,1),ylim=(-.65,4.65),yticks=[4,3,2,1,0],yticklabels=["Ridge","Boosted trees","MLP","Trees on changes","MLP on changes"])
a.xaxis.set_major_locator(MultipleLocator(.2))
a.axvline(0,color="#7191A7",lw=1.2)
a.axhline(1.5,lw=.8,color="#BFCDD4")
data={r["contrast"]:r for r in load("radio_checks") if r["lag"]=="27"}
for y,k in enumerate(["mlp_delta","hist_delta","mlp","hist","ridge"]):
    r=data[k+"_attenuation"]
    x,l,h=(float(r[t]) for t in ["estimate","lo","hi"])
    a.plot([l,h],[y,y],color=teal,lw=2.4)
    a.scatter(x,y,color=teal,s=50,zorder=3)
    a.text(1.025,y,f"{x:.2f}  [{l:.2f}, {h:.2f}]",va="center",fontsize=9.6)
a.set_xlabel("Difference in MAE reductions (sfu)",labelpad=5)
fig.text(.032,.032,"Bars show pointwise 95% intervals using 27 daily autocovariance lags. Change targets were added after the first comparisons.",size=9.3,color=muted)
fig.savefig(src/"findings.png",dpi=165)
fig.savefig(src/"findings.pdf",metadata={"CreationDate":None})
