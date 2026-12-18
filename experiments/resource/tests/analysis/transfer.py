import sys,json,hashlib
from pathlib import Path
import numpy as np
sys.path.insert(0,'prev')
from prep import *
code=Path('ref/matched.py').read_text()
exec(code[code.index('def reg'):code.index("for k in ['D1'")])
choices=[];audit=[];geo=[]
for m,h in [('chronos2','ddcda3c7508bf2528087723e98a20707cc04b7f370ae275a9fd88078ddba4f42'),('chronos','75068728d376d2bec670379eeef4bfb4d24c0cfe24d957451f8d19b447030a32')]:
 f=Path('weights')/(m+'_public')/'model.safetensors'
 assert hashlib.sha256(f.read_bytes()).hexdigest()==h
 print(m,h)
for k in ['D3','D1','D2','D6']:
 ds=load_dataset(k,None if k=='D6' else fit/'local'/k)
 Z=dict(np.load('prev/'+k+'.npz'))
 X=Z['X'];issue=Z['issue'].astype(str)
 P={m:Z[m].flatten() for m in ['rule','bolt','chronos2','ridge']}
 if k=='D6':
  for m in ['bolt','chronos2']:P[m]=np.load('prev/aligned/'+m+'.npy').flatten()
 P['matched']=P['rule'].copy();pos=0
 direct=np.isfinite(X[:,0] if k=='D6' else X.reshape(len(X),24,-1)[:,-1,0])
 for s in ds.splits():
  x=s.test.x;assert np.allclose(X[pos:pos+len(x)],x,equal_nan=True)
  for h in ([21,45,69] if k=='D6' else [0]):
   f=reg(k,s,h,False);j=direct[pos:pos+len(x)].copy()
   if h:j &= x[:,4]==h
   P['matched'][pos+np.flatnonzero(j)]=f(x[j])
  pos+=len(x)
 assert pos==len(X)
 panels=json.loads(Path('prev/'+k+'.json').read_bytes())
 if k=='D3':
  radius={(r['orbit'],r['target_utc']):float(r['radius_au']) for r in read(fit/'local/D3/input-grid/d3/ledger.csv') if r['in_domain']=='1'}
  groups=[[radius[g,t] for i,t,g,y in a if y!=''] for a in panels.values()]
  lo=max(map(min,groups));hi=min(map(max,groups));print('support',lo,hi)
 for label,rows in panels.items():
  I,t,g,y=map(np.array,zip(*[(i,t,g,float(y)) for i,t,g,y in rows if y!='']))
  def score(j):
   ans={}
   for m,p in P.items():
    e=np.abs(y[j]-p[I[j]])
    if k=='D6':a=e.mean()
    elif k=='D3':a=np.mean([np.mean(e[g[j]==o]**2) for o in set(g[j])])**.5
    else:a=np.mean(e**2)**.5
    ans[m]=a
   return ans
  ok=np.ones(len(I),bool)
  base=score(ok)
  for m in ['matched','bolt','chronos2']:
   b,=[r for r in read('ref/model/metrics.csv') if r['task']==k and r['panel']==label and r['model']==m and r['subset']=='all' and r['span_days'] in ('0','28')]
   assert abs(float(b['loss'])-base[m])<1e-6,(b,base)
  for name,cut in [('all','2000-01-01'),('bolt','2024-11-29'),('chronos2','2025-10-31')]:
   j=issue[I]>=cut
   audit.append(dict(task=k,panel=label,after=name,n=sum(j),direct=sum(j&direct[I]),**(score(j) if j.any() else {m:'' for m in P})))
  if k=='D3':
   rad=np.array([radius[o,u] for o,u in zip(g,t)])
   common=(rad>=lo)&(rad<=hi)
   for mode,j in [('all',ok),('direct',direct[I]),('fallback',~direct[I]),('shared',common),('shared_direct',common&direct[I])]+[('omit_'+o,g!=o) for o in sorted(set(g))]:
    geo.append(dict(panel=label,mode=mode,n=sum(j),orbits=len(set(g[j])),**(score(j) if j.any() else {m:'' for m in P})))
 save('cut.csv',audit);save('geo.csv',geo)
 print(k,'verified')
