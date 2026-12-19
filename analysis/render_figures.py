"""Redraw the two vector figures from archived scores. Python with matplotlib."""
import csv, os
from pathlib import Path
import matplotlib as mpl
mpl.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle
base=Path(__file__).resolve().parent
figpath=base.parent/'figures'
def read(name):
 with (base/'policy'/'results'/name).open(encoding='utf-8-sig') as f:return list(csv.DictReader(f))
mpl.rcParams.update({'pdf.fonttype':42,'font.family':'DejaVu Sans','font.size':8,'axes.unicode_minus':True})
ink='#152F46'; muted='#40576B'; teal='#006856';blue='#235E98';amber='#B84A14';light='#DDE6EA'
def new(w,h):
 fig=plt.figure(figsize=(w,h))
 ax=fig.add_axes([0,0,1,1]);ax.set(xlim=(0,1),ylim=(0,1));ax.axis('off')
 return fig,ax
def t(x,y,s,c=ink,ha='left',sz=8,b=False):
 ax.text(x,y,s,color=c,ha=ha,va='center',fontsize=sz,weight='bold' if b else 'normal')
def box(x,y,w,h,c):
 ax.add_patch(Rectangle((x,y),w,h,fc=c,ec='none'))
def line(x,x2,y,c=light,lw=.6):
 ax.plot([x,x2],[y,y],lw=lw,color=c,solid_capstyle='butt')
def done(name):
 fig.savefig(figpath/(name+'.pdf'),metadata={'CreationDate':None,'ModDate':None});plt.close(fig)
a=[r for r in read('r1_scores.csv') if r['scenario']=='available']
def stat(k):
 r=[s for s in a if s['model']==k and s['year'] in ('2025','2026')]
 assert len(r)==2
 val=lambda f:sum(int(s[f]) for s in r)
 return val('hits'),val('false_hours'),sum(int(s['calls'])*float(s['brier']) for s in r)/val('calls')
n,c=stat('Always_cal'),stat('Combined')
rows=[r for r in read('r1_changes.csv') if r['scenario']=='available' and r['baseline']=='Always_cal' and r['compare']=='Combined' and r['year'] in ('2025','2026')]
lost,add=[sum(int(r[k]) for r in rows) for k in ('lost','added')]
same=n[0]-lost
assert (lost,add,same,c[0],n[1]-c[1])==(19,16,5,21,318)
fig,ax=new(3.33,1.95)
t(.01,.93,'Forecasts for the same 104 storms',sz=9.5,b=True)
for x,h,ha in [(.01,'Service','left'),(.566,'Brier ↓','right'),(.723,'Hits','right'),(.995,'False h','right')]: t(x,.767,h,muted,ha)
line(.01,.99,.705,ink)
for y,s,data,col in [(.612,'Always Native',n,blue),(.462,'Combined',c,amber)]:
 t(.01,y,s,col,b=True)
 for x,val in zip([.566,.723,.995],[f'{data[2]:.5f}',data[0],f'{data[1]:,}']):t(x,y,val,ink,'right',9)
line(.01,.99,.38)
t(.01,.298,'Which storms received timely warnings?',sz=8,b=True)
x=.01
for count,col,s in [(lost,blue,'Native only'),(same,teal,'Both'),(add,amber,'Combined only')]:
 w=.98*count/40
 box(x,.096,w-.006,.13,col);t(x+w/2,.16,str(count),'white','center',8.5,True)
 t(x+w/2,.04,s,ink,'center',7.3)
 x+=w
done('storm-overlap')
fig,ax=new(3.33,2.94)
raw=[r for r in read('d2_scores.csv') if r['scope']=='all' and r['ref']==('history' if r['model'] in ('DLinear','PatchTST','TimesFM') else 'ridge')]
assert len(raw)==9
def pos(x):return .298+(x+4.2)/5.02*.407
t(.004,.96,'RMSE gain over matched ridge (nT)',sz=8.9,b=True)
t(.003,.875,'Model',muted)
for x,v in [(.835,'All'),(.998,'Kept')]:t(x,.875,v,muted,'right',7.9,True)
for k in [-4,-2,0]:
 ax.plot([pos(k)]*2,[.102,.83],lw=.8,color=ink if k==0 else light,zorder=0)
 t(pos(k),.875,str(k).replace('-','−'),muted,'center',7)
line(.003,.998,.838)
for i,r in enumerate(raw):
 y=.79-.076*i-.034*(i>=6)
 n=r['model'].replace('channel_attention','Channel').replace('MagNetAdapt','MagNet*')
 t(.003,y,n,sz=7.6)
 if i==6: line(.003,.995,y+.056)
 u,v=float(r['gap']),float(r['retained_gap']);assert abs(v)<abs(u)
 line(pos(u),pos(v),y,'#869AA8',1.4)
 for x,z,col,marker in [(.835,u,blue,'o'),(.998,v,amber,'s')]:
  ax.plot(pos(z),y,marker=marker,markersize=4.5,mec='white',mew=.4,color=col)
  t(x,y,f'{z:.2f}'.replace('-','−'),col,'right',7.6)
line(.003,.998,.104)
for x,col,s,m in [(.025,blue,'All 5,841 calls','o'),(.49,amber,'4,353 retained','s')]:
 ax.plot(x,.05,marker=m,markersize=4.4,color=col)
 t(x+.032,.05,s,col,sz=7.8)
done('coverage-gaps')
