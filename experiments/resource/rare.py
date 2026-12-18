from pathlib import Path
import os,sys,csv
from datetime import date
import numpy as np
root=Path.cwd()
prev=(root/'prev').resolve()
sys.path.insert(0,str(prev))
from prep import prior,ex,read,save
os.chdir(prior/'a4')
sys.path.insert(0,str(prior/'a4'))
os.environ['EXPERIMENTS']=str(ex)
from panels3 import flare_days,kp
out=root/'rare';out.mkdir(exist_ok=True)
base={(r['task'],r['period'],r['name'],r['metric']):int(r['value']) for r in read(ex/'unified/scope/out/scores.csv') if r['path']=='intact'}
A=[];days=[];counts=[];om=[]
for t in [*kp(),*flare_days()]:
 H=t.metrics['H'][0];F=t.metrics['minusF'][0]
 strong=t.events.peak>=21 if t.code=='T1' else np.ones(len(H),bool)
 q=t.core
 a=np.stack([s.v[0,:q] for s in H])
 b=-np.stack([s.v[0,:q] for s in F])
 ref=t.names.index('linear' if t.code=='T1' else 'latest')
 for j,m in enumerate(t.names[:q]):
  assert a[:,j].sum()==base[t.code,t.period,m,'H'] and -b[:,j].sum()==base[t.code,t.period,m,'minusF']
  x=a[strong,j].astype(int);y=a[strong,ref].astype(int)
  counts.append(dict(task=t.code,period=t.period,model=m,ref=t.names[ref],events=len(x),hits=x.sum(),both=(x*y).sum(),only_model=(x*(1-y)).sum(),only_ref=(y*(1-x)).sum(),neither=((1-x)*(1-y)).sum(),false=b[:,j].sum(),ref_false=b[:,ref].sum()))
 if t.code!='T2':continue
 pos={s.label for s in H}
 units=t.metrics['Brier'][0]
 L=-np.stack([s.v[0,:q] for s in units])
 for i,m in enumerate(t.names[:q]):assert -L[:,i].sum()==base[t.code,t.period,m,'Brier']
 for s,z in zip(units,L):days.append((s.label[:10],s.label in pos,z/3e10))
d,y,L=map(np.array,zip(*days))
assert len(set(d))==598 and y.sum()==22
names=t.names[:4]
D=d.astype('datetime64[D]');years=D.astype('datetime64[Y]')
blk=np.unique(years.astype(int)*400+(D-years.astype('datetime64[D]')).astype(int)//28,return_inverse=True)[1].reshape(-1)
rng=np.random.default_rng(20261218)
W=np.zeros((2000,max(blk)+1))
for year in np.unique(years):
 ii=np.unique(blk[years==year]);W[:,ii]=rng.multinomial(len(ii),np.ones(len(ii))/len(ii),2000)
for ref in [0,names.index('ridge')]:
 for i,m in enumerate(names):
  if ref==i:continue
  delta=L[:,i]-L[:,ref]
  for year in ['all','2025','2026']:
   mask=np.ones(len(y),bool) if year=='all' else years==np.datetime64(year)
   for subset,take in [('all',mask),('positive',mask&y),('negative',mask&~y)]:
    den=W@np.bincount(blk[take],minlength=W.shape[1])
    z=W@np.bincount(blk[take],weights=delta[take],minlength=W.shape[1])
    B=z[den>0]/den[den>0]
    lo,hi=np.quantile(B,[.025,.975]) if len(B)>=1900 else ('','')
    A.append(dict(year=year,group=subset,model=m,ref=names[ref],days=sum(take),blocks=len(set(blk[take])),brier=L[take,i].mean(),reference=L[take,ref].mean(),delta=delta[take].mean(),lo=lo,hi=hi,valid=len(B),weighted=delta[take].sum()/mask.sum()))
  # Remove a whole 28-day target-time block containing positives.
  for b0 in np.unique(blk[y]):
   take=blk!=b0
   om.append(dict(model=m,ref=names[ref],first=min(d[~take]),last=max(d[~take]),omitted_positive=sum(y&~take),all_delta=delta[take].mean(),positive_delta=delta[take&y].mean()))
for f,v in [('alerts',counts),('brier',A),('omission',om)]:save(out/(f+'.csv'),v)
print('verified',len(counts),len(A),len(om))
