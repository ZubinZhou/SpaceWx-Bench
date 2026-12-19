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
D=E/'comparisons'
def tab(name,**q):
 return [v for v in rows(D/(name+'.csv')) if all(v[k]==str(x) for k,x in q.items())]
def one(name,**q):
 v,=tab(name,**q);return v
def colhead(x,y,s,k=gray):text(x,y,s,8.1,k,1)
def label(x,y,s,k=navy):text(x,y,s,8.6,k)
def tile(x,y,w,h,bg,title,sub,k):
 box(x,y,w,h,bg);box(x,y,2,h,k)
 text(x+8,y+12,title,9.3,k,1);label(x+8,y+24,sub)
def dotline(x,X,y,l,h,est,co,square=False):
 conv=lambda a:x+(a-l)*(X-x)/(h-l)
 a,b,z=map(conv,est)
 seg(a,y,b,y,co,1.25)
 for t in [a,b]:seg(t,y-2,t,y+2,co,.85)
 if square:box(z-2.35,y-2.35,4.7,4.7,co)
 else:dot(z,y,co,2.65)
def num(v):return ('+' if v>0 else '')+f'{v:.2f}'
def foot(s,y):text(252,y,s,8.3,gray,0,'c')
X=D/'external'
def case(year,key):
 v,=[a for a in rows(X/'dst.csv') if a['year']==year and a['scope']==key]
 return v
def gap(v):return float(v['model_full'])
a,c1,c2,e=[case('both',k) for k in ['all','any_external','latest','external']]
sub={r['model']:r for r in rows(X/'substitute.csv') if r['year']=='both'}
assert all(abs(float(v['values']))<.0001 for v in sub.values())
start('atlas',147)
head(2,11,'A','How many targets remain?')
head(256,11,'B','How much does LightGBM lead by?')
label(2,26,'Require a full day of external solar wind history')
label(256,26,'Ridge RMSE minus LightGBM RMSE (nT)')
seg(246,4,246,115)
for j,(key,t) in enumerate([('calls','All forecasts'),('storm','Storm times')]):
 y=46+j*34
 n=int(a[key]);m=int(e[key]);f=m/n
 text(2,y,t,9,navy,1);text(231,y,f'{m:,} of {n:,}    ({100*f:.1f}%)',9,navy,1,'r')
 box(2,y+5,229,10,ice);box(2,y+5,229*f,10,teal if not j else rust)
text(2,111,'Storm times have Dst at or below −100 nT.',8.4,gray)
for j,(k,title1) in enumerate([(a,'All forecasts'),(c1,'Any hour'),(c2,'Latest hour'),(e,'All 24 hours')]):
 y=44+j*19;v=gap(k)
 co=navy if not j else rust if j==3 else blue
 text(256,y,title1,8.5,co,1);box(330,y-7,135,7,ice)
 box(330,y-7,135*v/.65,7,co)
 text(502,y,f'{v:.3f}',9,co,1,'r')
text(256,112,'Each row uses the same fitted models and predictions.',8.2,gray)
box(1,121,504,25,mint)
text(9,137,'Same 4,353 calls',9,teal,1)
text(98,137,'Replacing speed, density and Bz changes each RMSE by less than 0.001 nT.',8.9,navy)
end()
start('selection',143)
head(2,11,'A','Which forecasts survive each filter?')
head(293,11,'B','How much does LightGBM lead by?')
colhead(2,30,'Requirement')
text(161,30,'Calls',8.3,gray,1,'r')
text(226,30,'Severe targets',8.3,gray,1,'c')
colhead(293,30,'Ridge RMSE minus LightGBM RMSE (nT)')
seg(2,36,504,36)
r={v['sample']:v for v in rows(Path(__file__).parent/'controls/selection_d2_groups.csv')}
assert int(r['all']['n'])==int(a['calls']) and int(r['retained']['n'])==int(e['calls'])
assert abs(gap(a)-float(r['all']['all_gap']))<1e-8 and abs(gap(e)-float(r['retained']['all_gap']))<1e-8
for j,(k,t,co) in enumerate([('all','All scored calls',navy),('native_complete','Complete D2 inputs',blue),('retained','Also complete in SuryaBench',rust)]):
 v=r[k];y=51+j*23;n=int(v['n']);h=int(v['strong']);d=float(v['all_gap'])
 if j==2:box(0,y-12,505,20,peach)
 text(2,y,t,8.5,co,1,'l',126);text(161,y,f'{n:,}',9,co,1,'r')
 box(176,y-7,65,7,ice);box(176,y-7,h,7,co)
 text(279,y,f'{h} / 65',8.6,co,1,'r')
 box(294,y-7,170,7,ice);box(294,y-7,170*d/.65,7,co)
 text(501,y,f'{d:.3f}',9.2,co,1,'r')
box(1,112,504,29,mint)
text(9,130,'Swap values on the same 4,353 calls',9,teal,1)
text(202,130,'Each model’s RMSE changes by less than 0.001 nT.',8.9,navy)
end()
start('backup',156)
for j,(p,title,sub) in enumerate([('psp-to-solo-grid','PSP to Solar Orbiter','419 verified  /  304 complete'),('solo-to-psp-grid','Solar Orbiter to PSP','349 verified  /  180 complete')]):
 x=2+j*256
 head(x,11,chr(65+j),title);text(x+16,24,sub,8.6,gray);text(x+239,23,'3 reversals' if not j else '0 reversals',8.4,rust if not j else teal,1,'r')
 X=x+64;Y=x+196;low=-18;high=14
 for t in [-16,-8,0,8]:
  xx=X+(t-low)*(Y-X)/(high-low);seg(xx,33,xx,119,gray if not t else line,.8 if not t else .4)
  text(xx,129,str(t),7.8,gray,0,'c')
 for i,m in enumerate(['PatchTST','DLinear','iTransformer']):
  u=one('modern',panel=p,model=m);y=46+i*30
  text(x,y+3,m,8.4,navy,1)
  for dy,a,b1,d,k in [(-5,'lo','hi','ridge_minus_model',teal),(6,'filtered_lo','filtered_hi','filtered_gap',rust)]:
   vals=[float(u[g]) for g in [a,b1,d]]
   assert min(vals)>=low and max(vals)<=high,vals
   dotline(X,Y,y+dy,low,high,vals,k,dy>0)
   text(x+237,y+dy+3,num(vals[-1]),8.6,k,1,'r')
seg(251,3,251,126,line,.55)
dot(7,147,teal);text(14,150,'All verified',8.6,teal,1)
box(75,144.5,5,5,rust);text(84,150,'Complete inputs',8.6,rust,1)
text(185,150,'Ridge RMSE minus model RMSE (km/s)     Positive favors the model',8.5,navy)
end()
start('inputs',157)
for j,(k,tit,low,high,ticks) in enumerate([('D1','Wind field, 72 h',-.14,.16,[-.1,0,.1]),('D2','Dst, 24 h',-.3,1.3,[0,.5,1])]):
 x=2+j*256;head(x,11,chr(65+j),tit)
 text(x+16,24,'RMSE reduction (nT)',8.6,gray)
 X=x+63;Y=x+194
 for v in ticks:
  xx=X+(v-low)*(Y-X)/(high-low)
  seg(xx,32,xx,117,gray if not v else line,.8 if not v else .45);text(xx,128,str(v),8,gray,0,'c')
 for i,(s,tag) in enumerate([('6 to 24 h','6_to_24'),('18 to 24 h','18_to_24'),('6 h fresher','restore_freshness_18')]):
  y=45+i*30
  text(x,y+3,s,8.6,navy,1)
  for dy,m,co in [(-5,'ridge',blue),(6,'tree',teal)]:
   u=one('windows',task=k,year='all',model=m,contrast=tag)
   v=[float(u[g]) for g in ['lo','hi','gain']]
   assert min(v)>=low and max(v)<=high,v
   dotline(X,Y,y+dy,low,high,v,co,dy>0)
   text(x+242,y+dy+3,f'{v[-1]:+.3f}',8.4,co,1,'r')
seg(251,3,251,127,line,.5)
dot(7,146,blue);text(14,149,'Ridge',8.7,blue,1)
box(56,143.5,5,5,teal);text(65,149,'LightGBM',8.7,teal,1)
text(136,149,'The last row shifts an 18-hour window from lags 25–8 h to 19–2 h.',8.6,gray)
end()
start('flare',161)
head(2,11,'A','From a D4 outlook to a D7 input')
head(277,11,'B','R1 warnings from two leads')
text(2,26,'24 h Brier loss   /   lower is better',8.7,gray)
text(277,26,'Add the latest outlook to the native model',8.7,gray)
for i,(yr,co) in enumerate([('2025',teal),('2026',blue)]):
 x=105+i*80;colhead(x,43,yr,co)
 v=one('kp',year=yr,lead=24)
 for j,(a,g) in enumerate([('Native','native'),('Earliest outlook','first'),('Latest outlook','latest'),('Native + latest','both')]):
  y=60+19*j
  if i==0:
   if j==2:box(1,y-12,252,17,mint)
   text(5,y,a,8.9,navy,int(j==2))
  text(x,y,format(float(v[g]),'.5f'),9,co,int(j==2))
 a=one('translation',task='R1',year=yr,scenario='available',effect='info_ridge')
 y=57+i*40
 box(277,y-8,226,34,ice if i else mint)
 text(284,y+12,yr,9.5,co,1)
 text(340,y+13,'+'+a['extra_hits'],14,co,1)
 text(404,y+13,'+'+a['extra_false'],14,co,1)
colhead(340,43,'Hits');colhead(404,43,'False hours')
seg(264,2,264,132,line,.6)
seg(1,137,504,137,line,.6)
foot('9,664 D7 calls      /      9,656 share D4 targets      /      9,648 form 4,824 pairs for R1      /      104 events',152)
end()
