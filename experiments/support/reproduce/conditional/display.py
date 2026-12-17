"""Two manuscript figures. Matplotlib 3.9.4, default DejaVu Sans."""
import os
os.environ["SOURCE_DATE_EPOCH"] = "1797174594"
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

INK = "#162C41"
TEAL = "#00675E"
RED = "#A53B14"
GREY = "#516778"
BLUE = "#16538C"
HAZE = "#EFF4F7"
LINE = "#C3CFD7"


def clean(ax):
    for spine in ax.spines.values():
        spine.set_visible(False)
    ax.set_yticks([])
    ax.tick_params(length=0,pad=3,colors=GREY,labelsize=7.6)
    ax.patch.set_alpha(0)
    ax.set_axisbelow(True)


def finish(fig,dest,name):
    fig.savefig(dest/("conditional-"+name+".pdf"),
                metadata={"Creator":"SpaceWx-Bench","Title":name.capitalize()})
    plt.close(fig)


def presence(s,dest):
    fig = plt.figure(figsize=(7.04,1.99))
    top,bottom = .805,.145
    h = top-bottom
    back = fig.add_axes([0,bottom,1,h])
    clean(back)
    back.set_xticks([])
    back.set(xlim=(0,1),ylim=(-.5,5.5))
    levels = ("0","1-24","25-48","49-72","73-95","96")
    for i in [1,3,5]:
        back.axhspan(i-.50,i+.50,color=HAZE,zorder=-5,ec="none")
    for x,title,side in [(.011,"Wind cells","left"),(.226,"Targets","right"),(.344,"Occupied","right")]:
        back.text(x,6.13,title,ha=side,va="center",weight="bold",fontsize=8.1)
    parts = [("entry",.383,.233,(-4.45,2.55),[-4,-2,0,2],"A   Entry"),
             ("occupancy",.710,.195,(-47,5),[-40,-20,0],"B   Occupancy")]
    for j,(event,left,width,xlim,ticks,label) in enumerate(parts):
        ax = fig.add_axes([left,bottom,width,h])
        clean(ax)
        ax.set(xlim=xlim,ylim=(-.5,5.5),xticks=ticks)
        for x in ticks:
            ax.axvline(x,ls="-" if not x else ":",lw=.85 if x==0 else .65,
                       color=INK if x==0 else LINE,zorder=1)
        back.text(left+width*.53,6.13,label,va="center",ha="center",weight="bold",fontsize=8.5)
        count = 0
        for k,level in enumerate(levels):
            y = 5-k
            r = s.pick("wind/severity",period="1975-2025",old="all",new=level,sample="new",event=event)
            count+=int(r["n"])
            if j:
                back.text(.011,y,level.replace("-","–"),ha="left",va="center")
                back.text(.226,y,format(int(r["n"]),","),ha="right",va="center")
                back.text(.344,y,f'{100*float(r["prevalence"]):.1f}%',ha="right",va="center")
            delta = float(r["gap"])
            c = TEAL if delta<0 else RED
            ax.plot([0,delta],[y,y],color=c,lw=2.2,zorder=2,solid_capstyle="butt")
            ax.plot(delta,y,marker="o" if delta<0 else "D",ms=4.5,mew=0,color=c,zorder=3)
            back.text(.679 if not j else .992,y,f"{delta:+.2f}".replace("-","−"),ha="right",
                      va="center",color=c,weight="bold",fontsize=7.6)
        if count!=147800:
            raise ValueError("Coverage")
    finish(fig,dest,"availability")


def contrasts(s,dest):
    fig = plt.figure(figsize=(7.04,2.64))
    top,bottom = .865,.123
    h = top-bottom
    layout = [
        ("Forecast vs observation","f-vs-x",RED,"D"),
        ("Add to history (H)","H_plus-vs-H",TEAL,"o"),
        ("With old forecasts (P)","P_plus-vs-P",TEAL,"o"),
        ("Fixed offset (G)","G_plus-vs-G",TEAL,"o"),
        ("Offset + prior issues (Q)","Q_plus-vs-Q",TEAL,"o"),
        ("Other leads known (S)","S_plus-vs-S",TEAL,"o"),
        ("G+ vs observation","G_plus-vs-x",BLUE,"s"),
        ("G+ vs trend","G_plus-vs-trend",BLUE,"s"),
        ("G+ vs midpoint","G_plus-vs-half",BLUE,"s")]
    back = fig.add_axes([0,bottom,1,h])
    clean(back)
    back.set(xlim=(0,1),ylim=(-.5,8.5),xticks=[])
    for i,(title,_,color,_) in enumerate(layout):
        y = 8-i
        if not i%2:
            back.axhspan(y-.5,y+.5,color=HAZE,ec="none")
        back.text(.006,y,title,color=INK,ha="left",va="center",fontsize=8)
    for y in (7.5,2.5):
        back.axhline(y,ls="-",lw=.7,color=LINE)
    back.text(.006,9.12,"MAE change (sfu)",weight="bold",va="center",fontsize=8.4)
    for j,lead in enumerate([21,45,69]):
        ax = fig.add_axes([.242+j*.254,bottom,.228,h])
        clean(ax)
        ax.set(xlim=(-3.68,1.5),ylim=(-.5,8.5),xticks=[-3,-2,-1,0,1])
        ax.text(-1.09,9.12,str(lead)+" h",ha="center",va="center",weight="bold",fontsize=8.7)
        for x in (-3,-2,-1,0,1):
            ax.axvline(x,color=INK if x==0 else LINE,zorder=1,lw=.85 if not x else .65,
                       ls="-" if not x else ":")
        for i,(_,key,col,mark) in enumerate(layout):
            y = 8-i
            if lead==69 and key[0] in ("P","Q"):
                ax.text(-1.09,y,"No earlier issue",ha="center",va="center",
                        fontsize=7.1,color=GREY,bbox=dict(boxstyle="square,pad=0.04",fc="white",ec="none"))
                continue
            r = s.joint(f"{lead}_{key}")
            x,low,high = (float(r[k]) for k in ("estimate","joint_lo","joint_hi"))
            if not (-3.68<low<=x<=high<1.5):
                raise ValueError("Clipped interval")
            ax.plot([low,high],[y,y],lw=1.25,color=col,solid_capstyle="butt")
            ax.plot([low,high],[y,y],ls="none",marker="|",ms=4,mew=.8,color=col)
            ax.plot(x,y,marker=mark,ms=4.5,mew=.35,mec="white",color=col)
    finish(fig,dest,"contrasts")


def render(s,dest):
    dest.mkdir(exist_ok=False)
    plt.rcdefaults()
    plt.rcParams.update({"font.family":"DejaVu Sans","font.size":8,"text.color":INK,
                         "pdf.fonttype":42,"axes.unicode_minus":True})
    presence(s,dest)
    contrasts(s,dest)
