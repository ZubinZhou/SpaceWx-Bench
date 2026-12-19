"""Draw the four paper figures with ReportLab from released evidence."""
import csv,sys
from pathlib import Path
from reportlab.pdfgen.canvas import Canvas
from reportlab.lib.colors import HexColor as col
from reportlab.pdfbase.pdfmetrics import stringWidth
import reportlab
from reportlab.pdfbase import pdfmetrics as fm
from reportlab.pdfbase.ttfonts import TTFont
for key,f in [('B','VeraBd'),('R','Vera')]:
 fm.registerFont(TTFont(key,str(Path(reportlab.__file__).parent/'fonts'/(f+'.ttf'))))
E=Path(sys.argv[1]).resolve()
F=E/'findings'
out=Path(__file__).resolve().parent.parent/'figures'
def rows(f):
 with f.open(encoding='utf-8-sig') as z:return list(csv.DictReader(z))
navy='#172D43';gray='#455C70';teal='#00695C';blue='#235E99';rust='#A23B13';line='#B9C8CE';ice='#EBF2F8';mint='#E2F3EF';peach='#FAEDE4'
def start(name,h):
 global c,H
 H=h;c=Canvas(str(out/(name+'.pdf')),pagesize=(506,h),invariant=True,initialFontName="R")
 c.setTitle(name);c.setLineCap(1)
def text(x,y,s,z=8.5,k=navy,b=0,a='l',width=510):
 font='B' if b else 'R';s=str(s);w=.87*stringWidth(s,font,z)
 assert w<=width and 0<=x-w*{'l':0,'c':.5,'r':1}[a]<=506-w,(s,w,x)
 c.saveState();c.translate(x,H-y);c.scale(.87,1);c.setFont(font,z);c.setFillColor(col(k))
 {'l':c.drawString,'r':c.drawRightString,'c':c.drawCentredString}[a](0,0,s);c.restoreState()
def box(x,y,w,h,k):
 c.setFillColor(col(k));c.rect(x,H-y-h,w,h,stroke=0,fill=1)
def seg(x,y,X,Y,k=line,w=.7):
 c.setStrokeColor(col(k));c.setLineWidth(w);c.line(x,H-y,X,H-Y)
def dot(x,y,k,r=3):
 c.setFillColor(col(k));c.circle(x,H-y,r,stroke=0,fill=1)
def arrow(x,y,X,Y,k):
 seg(x,y,X,Y,k,1.25)
 for s in [1,-1]:seg(X,Y,X-4,Y+s*2.5,k,1.25)
def head(x,y,label,name):
 text(x,y,label,10,teal,1);text(x+16,y,name,10,navy,1)
def end():c.showPage();c.save()
def data(n):return rows(F/(n+'.csv'))
reg=rows(E/'resource/registry.csv');assert sum(int(t['calls']) for t in reg)==67028
start('atlas',144)
head(2,10,'A','D1–D7   |   Forecast at each issue')
head(283,10,'B','R1–R3   |   Replay a shared file loss')
for x,s in [(3,'NOAA file'),(136,'Use at issue time'),(293,'Response if 31 December is missing')]:
 text(x,28,s,8.6,gray,1)
seg(0,33,506,33)
for y in [39,89]:
 box(0,y,100,39,ice);box(130,y,126,39,mint);box(285,y,221,39,peach if y==39 else ice)
for y,day,level in [(39,'31 Dec 2023','146'),(89,'1 Jan 2024','136')]:
 text(7,y+13,day+'   23 UTC',8.3,blue,1)
 text(7,y+28,'Observed '+level+' sfu')
 arrow(100,y+19,127,y+19,teal)
 text(137,y+13,'Forecast 140 sfu',9,teal,1)
 text(137,y+28,'Current 146' if y==39 else 'Current 136  /  prior 146')
 arrow(257,y+19,282,y+19,gray)
text(293,52,'Current report lost',9,rust,1)
text(293,67,'Use the reserve forecast of 100 sfu.')
text(293,102,'Only the earlier measurement is lost',9,blue,1)
text(293,117,'Keep the new report. Use the no-prior forecast.')
seg(99,69,113,69,rust,1.3);seg(113,69,113,119,rust,1.3);arrow(113,119,128,119,rust)
text(2,141,'D6 to R3    /    Both forecasts verify against the same solar radio flux measurement on 2 January 2024 at 20 UTC.',8.3,gray,1)
end()
start('backup',131)
head(2,10,'A','How much does archive coverage matter?')
head(264,10,'B','Does tracking prior use change first place?')
seg(252,0,252,131)
q=[v for v in rows(E/'atlas/archive/common.csv') if (v['task'],v['year'],v['rule'],v['extra5'])==('R1','2024','cal23','0')]
q.sort(key=lambda v:(v['common'],v['source']=='IEM'))
assert len(q)==4
text(2,27,'R1   /   36 events',8.5,gray,1);text(164,27,'Hits',8.5,gray,1,'r');text(242,27,'False hours',8.5,gray,1,'r')
for j,(r,nm) in enumerate(zip(q,['NCEI','IEM','NCEI matched','IEM matched'])):
 y=45+16*j+(5 if j>1 else 0)
 if j==2:seg(2,70,242,70)
 k=blue if j<2 else teal
 text(2,y,nm);box(69,y-6,5*int(r['H']),6,k);text(164,y,r['H'],9,k,1,'r');text(237,y,r['F'],9,k,1,'r')
text(2,124,'Matching holds all 36 event dates fixed.',8.4,gray)
q=[v for v in data('links') if v['model']=='trend']
text(264,27,'R3   /   Removed files',8.5,gray,1);text(502,27,'Changes / placements',8.5,gray,1,'r')
for i,(r,nm) in enumerate(zip(q,['One file','49 in a row','24 + 25'])):
 y=46+24*i
 t,n=int(r['top_changes']),int(r['scenarios'])
 box(320,y-7,69,7,ice);box(320,y-7,69*t/n/.04,7,rust)
 text(264,y,nm);text(503,y,f'{t:,} / {n:,}   ({100*t/n:.2f}%)',8.5,rust,1,'r')
text(264,124,'Row deletion versus linked replay, seven services.',8.4,gray)
end()
start('inputs',137)
head(2,10,'A','D3   |   Transfer between spacecraft')
head(262,10,'B','D6   |   Adding history to a flux forecast')
for j in [0,1]:
 x=260*j;seg(x+1,31,x+244,31)
 text(x+2,25,['RMSE difference from persistence (km/s)','MAE difference for the 27-day fit (sfu)'][j],8.5,gray)
 low,high=((-12,4) if not j else (-2.2,.5))
 X=lambda v:x+91+111*(v-low)/(high-low)
 seg(X(0),35,X(0),108,gray)
 for u in ([-12,-8,-4,0,4] if j==0 else [-2,-1,0,.5]):
  seg(X(u),109,X(u),112,gray);text(X(u),121,str(u),7.8,gray,0,'c')
 seg(x+91,109,x+202,109)
 for i in range(4):
  y=46+17*i
  if j==0:
   name=['DLinear','PatchTST'][i%2];direction=['PSP to SolO','SolO to PSP'][i//2]
   v,=[r for r in data('contrasts') if r['task']=='D3' and r['baseline']=='rule' and r['model']==name and r['subset']=='all' and r['panel'].startswith(['psp','solo'][i//2])]
   label=('PSP  >  SolO' if i<2 else 'SolO  >  PSP') if i%2==0 else ''
   text(x+1,y-1,'P to S' if i<2 else 'S to P',7.8,gray);text(x+32,y-1,name,8,navy,1)
  else:
   period=['main','2023'][i//2];ref=['short','long'][i%2]
   v,=[r for r in data('solar_hac') if r['contrast']=='Direct27-'+ref and r['period']==period and r['lag']=='27']
   text(x+2,y-1,period.capitalize(),8,gray);text(x+30,y-1,'vs '+ref+' ridge',8,navy,1)
  l,h,mid=[float(v[z]) for z in ['lo','hi','estimate' if j else 'delta']]
  k=teal if i<2 else blue
  seg(X(l),y-4,X(h),y-4,k,1.4);dot(X(mid),y-4,k,3)
  for u in (l,h):seg(X(u),y-6.5,X(u),y-1.5,k,1)
  text(x+241,y-1,f'{mid:+.2f}',8.8,k,1,'r')
 seg(x+2,67,x+243,67)
seg(252,0,252,124)
text(2,135,'P = Parker Solar Probe.   S = Solar Orbiter.',8.1,gray)
text(262,135,'Negative values favor the model named in each panel.',8.1,gray)
end()
start('flare',127)
head(2,10,'A','Which comparisons have a strict order?')
head(265,10,'B','What survives a change of assumptions?')
seg(254,0,254,127)
t=rows(E/'unified/time/out/summary.csv')
for x,nm in [(2,'Score'),(140,'Separate'),(190,'Shared'),(244,'Total')]:text(x,30,nm,8.2,gray,1,'l' if x==2 else 'r')
raw=rows(E/'unified/matrix/out/pairs.csv')
for i,(u,m,l) in enumerate([('T1','H','R1    Event hits'),('T2','H','R2    Flare days'),('T3','MAE','R3    Flux MAE')]):
 a,=[v for v in t if v['task']==u and v['metric'].lower()==m.lower() and v['group']=='all']
 q=[v for v in raw if v['task']==['KP','D5','D6'][i] and v['protocol']==('joint5' if i==0 else 'original') and v['pct']=='5' and v['runs']=='2' and v['metric']==('H' if i<2 else 'negMAE')]
 assert len(q)==int(a['pairs'])
 separate=sum(int(v['solo_low'])>0 or int(v['solo_high'])<0 for v in q)
 assert separate==[13,0,0][i]
 y=51+22*i
 for x,textv,k in [(2,l,navy),(140,str(separate),gray),(190,a['strict'],teal),(244,a['pairs'],navy)]:
  text(x,y,textv,9,k,x==190,'l' if x==2 else 'r')
 seg(2,y+5,244,y+5)
text(2,121,'Each comparison uses one pair in one window.',8.1,gray)
v,=[z for z in data('costs') if z['cost']=='48']
fixed=sum(int(z['strict_all_same']) for z in data('matched') if z['metric']=='H')
for i,(label,num) in enumerate([('All three allocations',fixed),('Credit 48 h per hit',int(v['same'])),('Omit any 27-day block',int(t[0]['all_deletions'])),('95% of block draws',int(t[0]['pass27']))]):
 y=46+17*i
 text(265,y,label,8.3);box(359,y-6,110,6,ice);box(359,y-6,110*num/28,6,teal)
 text(504,y,str(num)+'/28',8.4,teal,1,'r')
text(265,28,'R1   /   Same strict direction in each separate check',8.1,gray,1)
text(265,121,'All four checks start from the same 28 comparisons.',8.1,gray)
end()
