"""Build the two-panel figure from the worked example and certified results."""
from argparse import ArgumentParser
import csv
import json
from pathlib import Path
import matplotlib
from reportlab.lib.colors import HexColor
from reportlab.pdfbase.pdfmetrics import registerFont
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas


def plot(example, joint, out):
    data=json.loads(example.read_bytes())
    nominal,without=[list(e["states"]) for e in data["episodes"]]
    rows=[]
    for text,a,b in [("Neither",0,0),("First",1,0),("Second",0,1),("Both",1,1)]:
        left=nominal[a]["loss_sums"]
        right=without[b]["loss_sums"]
        rows.append((text,*[x+y for x,y in zip(left,right)]))
    with joint.open(encoding="utf8",newline="") as f:
        values={r["scenario"]:r for r in csv.DictReader(f)}
    font=Path(matplotlib.get_data_path())/"fonts/ttf"
    for alias,name in [("regular","DejaVuSans.ttf"),("bold","DejaVuSans-Bold.ttf")]:
        registerFont(TTFont(alias,str(font/name)))
    width,height=506,119
    c=canvas.Canvas(str(out),pagesize=(width,height),invariant=1,pageCompression=1)
    c.setTitle("Shared delays and strict reversals")
    c.setAuthor("SpaceWx-Bench")
    navy="#162C41"; teal="#006C6E"; orange="#A43A0D"; pale="#EAF1F4"; grey="#466075"
    def txt(x,y,s,color=navy,size=8.2,bold=False,align="left"):
        c.setFont("bold" if bold else "regular",size)
        c.setFillColor(HexColor(color))
        {"left":c.drawString,"right":c.drawRightString,"center":c.drawCentredString}[align](x,height-y,str(s))
    def line(x1,y1,x2,y2,color,w=.7):
        c.setStrokeColor(HexColor(color))
        c.setLineWidth(w)
        c.line(x1,height-y1,x2,height-y2)
    def box(x,y,w,h,color):
        c.setFillColor(HexColor(color))
        c.rect(x,height-y-h,w,h,fill=1,stroke=0)
    def dot(x,y,common):
        if common:
            c.setFillColor(HexColor(teal))
            c.circle(x,height-y,3.25,stroke=0,fill=1)
        else:
            c.setLineWidth(1.4)
            c.setFillColor(HexColor("#FFFFFF"))
            c.setStrokeColor(HexColor(navy))
            c.rect(x-2.6,height-y-2.6,5.2,5.2,stroke=1,fill=1)
    txt(0,10,"A   Two reports, two leads",bold=True,size=9.4)
    txt(0,25,"Report late",grey,bold=True)
    txt(92,25,"Short",grey,bold=True,align="center")
    txt(138,25,"Long",grey,bold=True,align="center")
    for j,(label,u,v) in enumerate(rows):
        y=42+j*16
        if j%2==0:
            box(0,y-11.5,159,15.9,pale)
        txt(5,y,label)
        for a,x in zip((u,v),(92,138)):
            txt(x,y,f"{a:+d}".replace("-","−") if a else "0",orange if a>0 else navy,
                bold=a>0,align="center")
    txt(0,111,"No delay pattern flips both signs.",bold=True,size=7.9,color=orange)
    line(172,1,172,115,"#B9C9D4",.65)
    txt(185,10,"B   Fewest late reports to reverse D6 comparisons",bold=True,size=9.4)
    dot(189,22,False)
    txt(197,25,"Hardest sign alone",size=8.1)
    dot(325,22,True)
    txt(333,25,"All signs in the group",size=8.1,color=teal,bold=True)
    x0,x1=297,492
    pos=lambda t: x0+(x1-x0)*t/250
    for j in range(0,251,50):
        x=pos(j)
        line(x,32,x,101,"#CFDADF",.55)
        txt(x,113,j,grey,size=7.8,align="center")
    for j,(key,label) in enumerate([("f","Forecast (3)"),("half","Midpoint (3)"),("all10","Regressions (10)")]):
        r=values["radio_3542_reverse_"+key]
        a,b=int(r["max_separate"]),int(r["minimum"])
        y=43+23*j
        txt(185,y+3,label)
        line(pos(a),y,pos(b),y,teal,1.6)
        dot(pos(a),y,False);dot(pos(b),y,True)
        txt(pos(a)-6,y+3,a,bold=True,align="right")
        txt(pos(b)+6,y+3,b,teal,bold=True)
    c.showPage()
    c.save()


if __name__=="__main__":
    p=ArgumentParser(description=__doc__)
    for name in ("example","joint","out"):
        p.add_argument(name,type=Path)
    args=p.parse_args()
    plot(args.example,args.joint,args.out)
