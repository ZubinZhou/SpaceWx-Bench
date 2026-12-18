import os,sys
from pathlib import Path
root=Path.cwd()
os.environ['EXPERIMENTS']=str(root/'repo/experiments')
os.chdir('time');sys.path.insert(0,'.')
from blocks import *
F=[root/'ref/model/matched.csv',root/'ref/model/with_bulletin.csv',root/'prev/aligned/chronos2.csv']
t=next(tasks.radio(F[:2]));v=next(tasks.radio(F[2:]))
u=t.units
for a,b in zip(u,v.units):
 assert a.label==b.label and list(a.keys)==list(b.keys)
 a.v=np.column_stack((a.v[:,-2:],b.v[:,-1]))
dates=[a.label[:10] for a in u]
first,last=min(dates),max(dates)
W=design(first,last)[:2998]
days=np.array([(day(x)-day(first)).days for x in dates])
G,run=optimizer(t,u,days,W,3)
den=(W@np.bincount(days,minlength=W.shape[1]))*1e7
results=[]
def add(tag,i,j,w,g,lo,hi,d):
 for b in (7,27,54) if tag=='all' else (0,):
  s=slice(1+999*blocks.index(b),1+999*(1+blocks.index(b))) if b else slice(0,1)
  x=(g[:,i]-g[:,j])/d;l=lo/d;h=hi/d
  assert np.all(l<=x) and np.all(h>=x)
  r=dict(period=tag,i=i,j=j,block=b,intact=x[0],low=l[0],high=h[0],positive=int(sum(x[s]>0)),robust=int(sum(l[s]>0)),q025=np.quantile(x[s],.025),q975=np.quantile(x[s],.975))
  print(r);results.append(r)
for i,j in [(1,0),(1,2),(0,2)]:
 lo=run((i,j));hi=-run((j,i))
 if j==0:np.testing.assert_allclose([lo[0]/den[0],hi[0]/den[0]],[.270111633,.490318426],atol=1e-8)
 add('all',i,j,W,G,lo,hi,den)
for year in ('2024','2025','2026'):
 ids=[i for i,x in enumerate(dates) if max(x[:4],'2024')==year]
 L=min(u[i].keys[-1] for i in ids);R=max(u[i].keys[-1] for i in ids)
 z=copy(t);z.n=R-L+1;z.cap=z.n//20;z.cuts=[i-L for i in t.cuts if L<=i<=R]
 U=[]
 for i in ids:
  a=u[i];keys=[x-L for x in a.keys if x>=L]
  U.append(tasks.unit(keys,a.v[::2**(len(a.keys)-len(keys))],a.label))
 w=np.ones((1,1),dtype='i4')
 g,fn=optimizer(z,U,[0]*len(U),w,3)
 add(year,1,0,w,g,fn((1,0)),-fn((0,1)),len(ids)*1e7)
os.chdir(root);write('joint',results)
