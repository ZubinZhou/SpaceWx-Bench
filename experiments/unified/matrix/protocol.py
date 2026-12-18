from pathlib import Path
import sys,os,ctypes as ct,itertools as it,time,csv,hashlib,functools,json
from copy import copy
ex=Path(os.environ.get("EXPERIMENTS","experiments")).resolve()
sys.path.insert(0,str(ex/'reliability'))
from evaluate import panels, comparison, np,rs,ar,read,save,scoring,objective,compile_scores,contrast
import tasks,flare,kp_stress,guarantees
from types import SimpleNamespace as Obj
from time import perf_counter as timer
from itertools import combinations as pairs
assert __debug__ and hashlib.sha256(Path('PLAN.md').read_bytes()).hexdigest()=='ef1aad1964d57595dea12a219ed0ddcae098f7c0e92b844c009415b3254444d5'
def ids(m):return ' '.join(map(str,m))
def manifests(t):
 for i,(f,s) in enumerate(zip(t.files,t.rules['files'])):
  assert f==s[1]
  yield dict(task=t.task,period=t.period,calendar=t.calendar,id=i,file=f,slot=s[0],break_before=int(i in t.cuts))
def header(t):
 return dict(task=t.task,period=t.period,protocol=t.rule,calendar=t.calendar)
def setup():
 # Per-lead thresholds use the common order-statistic index maximizing the feasible negative budget.
 ds=panels();v=ds[0];neg=v.y[:v.t]==0
 assert np.array_equal(v.y[:v.t],v.y[v.t:]) and np.all(v.lead[:v.t]==24)
 negs=v.p[:,0].reshape(2,v.t,v.m)[:,neg];n=neg.sum()
 ranked=np.sort(negs,axis=1)[:,::-1]
 configs=[('original',5),('joint5',5),('joint1',1),('joint10',10)]
 qmap={}; stats=[];cov=[];tests=[];cals=[]
 for rule,rate in configs:
  budget=n*rate//100
  cut=[];used=[]
  for j in range(v.m):
   sc=negs[:,:,j]; candidates=ranked[:,:,j]
   def count(k):return (sc>candidates[:,k,None]).any(0).sum()
   if rule=='original':k=budget
   else:
    k=0;bad=n
    while bad-k>1:
     mid=(k+bad)//2
     if count(mid)<=budget:k=mid
     else:bad=mid
    assert count(k)<=budget and (k+1==n or count(k+1)>budget)
   cut.append(candidates[:,k]);used.append(k)
  qmap[rule]=q=np.array(cut).T
  if rule=='original':assert np.array_equal(q,comparison.fit(v,5,False))
  for d,y in zip(ds,['2024','2025','2026']):
   neg=d.y[:d.t]==0;assert np.array_equal(d.y[:d.t],d.y[d.t:])
   flags=(d.p[:,0].reshape(2,d.t,d.m)>q[:,None,:])[:,neg]
   covered=(d.ids[:,0].reshape(2,d.t)>=0)[:,neg]
   for j,name in enumerate(d.models):
    a,b=flags[:,:,j];u=int((a|b).sum())
    stats.append(dict(task='KP',period=y,protocol=rule,model=name,q24=q[0,j],q48=q[1,j],negative=int(neg.sum()),alert24=a.sum(),alert48=b.sum(),both=(a&b).sum(),union=u,pct=100*u/neg.sum(),false=3*u,val_index=used[j],val_budget=budget,val_unused=budget-u if y=='2024' and rule!='original' else ''))
    for h in range(2):
     for c in [0,1]:
      sel=covered[h]==c
      cov.append(dict(period=y,protocol=rule,model=name,lead=24*(h+1),covered=c,n=sel.sum(),fp=flags[h,sel,j].sum()))
 for orig,d in zip(tasks.kp(),ds[1:]):
  cals.extend(manifests(orig))
  assert np.array_equal(orig.events.st.d.ids,d.ids)
  orig.events.st.d=d;orig.names=d.models
  for rule,q in qmap.items():
   for join,first in ([(0,False),(0,True),(7,False)] if rule in ('original','joint5') else [(0,False)]):
    tag=rule+('_24h' if join else '_first' if first else '')
    t=rs.alerts(orig,q,join,first);t.rule=tag
    if not join and not first:negatives=scoring(t,True)[1]
    t.metrics={'H':t.units,'U':objective(t.units,negatives,t,'U')}
    t.nt=d.t;t.nobs=t.nt;t.nneg=(d.y[:d.t]==0).sum()
    t.ncalls=2*d.t;t.nuncovered=int((d.ids[:,0]<0).sum())
    t.mode=rule
    t.archive=None
    if tag in ('original','joint5'):
     ix,gaps=ar.calendar(t,t.period[-2:])
     t.archive=[()]+list(kp_stress.rolls(t,ix,tuple(sorted(ix[i] for i in gaps))))
    tests.append(t)
 raw=flare.source()['panels']
 for orig in tasks.days():
  cals.extend(manifests(orig))
  for tag,rate,horizon in [('original',5,3),('joint1',1,3),('joint10',10,3),('early24',5,2)]:
   t=copy(orig);t.rule=t.mode=tag
   def sub(y):return {date:dict(day,rows=day['rows'][:horizon]) for date,day in raw[y].items()}
   val=sub('val');test=sub(t.period)
   t.q=q=flare.thresholds(val,len(t.names),rate)
   if tag=='original':assert np.array_equal(q,orig.q)
   for y,rows in [('2024',val),(t.period,test)]:
    if y=='2024' and t.period=='2026':continue
    scores=np.array([flare.options(day,set(),4) for day in rows.values() if day['y']==0])
    assert scores.shape[1]==horizon
    for j,name in enumerate(t.names):
     a=(scores[:,:,j]>q[j]).any(1);n=len(a)
     stats.append(dict(task='D5',period=y,protocol=tag,model=name,q24=q[j],q48='',negative=n,alert24='',alert48='',both='',union=a.sum(),pct=100*a.mean(),false=a.sum(),val_index='',val_budget=279*rate//100,val_unused=n*rate//100-a.sum() if y=='2024' else ''))
     if y=='2024':assert a.sum()<=n*rate//100
   t.st=flare.Daily(t.period,test,t.names,q)
   t.metrics={'H':[],'minusF':[]}
   for date,day in test.items():
    if day['y']==None:continue
    keys=[t.files.index(k) for _,k in flare.day_links(day)]
    a=np.array([(flare.options(day,{t.files[k] for bit,k in enumerate(keys) if mask>>bit&1},4)>q).any(0) for mask in range(1<<len(keys))],dtype='i8')
    t.metrics['H' if day['y'] else 'minusF'].append(tasks.unit(keys,a if day['y'] else -a,date))
   t.units=t.metrics['H'];t.archive=None
   t.nt=len(test);t.nneg=len(t.metrics['minusF']);t.nobs=t.nneg+len(t.units)
   t.ncalls=t.nt*horizon;t.nuncovered=sum(not l for day in test.values() for _,_,l,_ in day['rows'])
   tests.append(t)
 t=next(tasks.radio());cals.extend(manifests(t));t.rule=t.mode='original';t.archive=None
 t.metrics={'negMAE':t.units};t.nobs=t.nt=t.ncalls=len(t.units);t.nuncovered=0;t.nneg=''
 tests.append(t)
 return tests,stats,cov,cals
def replay(t):
 @functools.lru_cache(2048)
 def call(mask):
  if t.task=='KP':
   z=t.events.replay(mask)
   h,f=np.array([[z[k][name] for k in t.names] for name in ['all','false']])
   return dict(H=h,F=f,U=48*h-f)
  if t.task=='D5':
   z=t.st.replay([t.st.calendar.files.index(t.files[j]) for j in mask if t.files[j] in t.st.calendar.files])
   h,f=np.array([[z[k][name] for k in t.names] for name in ['hits','false']])
   return dict(H=h,F=f,minusF=-f)
  z=t.direct(mask)
  return dict(negMAE=np.array([z[k][0] for k in t.names]))
 return call
def jobs(t):
 if t.rule in ('original','joint5'):
  lim=[2,4,0]+([9] if t.task=='KP' and t.period=='2025' else [])
  for pct in ([5,1] if t.rule=='original' else [5]):
   for R in lim:
    if R<=t.n*pct//100:yield pct,t.n*pct//100,R
  if t.archive:yield 0,len(t.archive[1]),-1
 else:yield 5,t.cap,2
def raw(t,units,m):
 p=compile_scores(t,units)
 S=1<<max(1,max(q.width for q in p.values()))
 assert S<=256 and all(sum(map(abs,q.terms.values()))+abs(q.gain)<2**55 for q in p.values())
 z=np.arange(S);D=np.zeros((t.n,S,m),dtype='i8')
 for j,n in enumerate(t.names[:m]):
  for term,c in p[n].terms.items():
   i=term[-1];mask=sum(1<<(i-k-1) for k in term[:-1])
   D[i,(z&mask)==mask,j]-=c
 return D,np.array([p[n].gain for n in t.names[:m]],dtype='i8')
lib=ct.CDLL(str(Path('engine.dll').resolve()))
ip=ct.c_int;ptr=ct.c_void_p
for func in [lib.minimum,lib.greedy]:
 func.argtypes=[ip]*4+[ptr]*3;func.restype=ct.c_int64
lib.sample.argtypes=[ip]*4+[ptr]*2+[ip]*3+[ptr]
def gaps(t):
 g=np.zeros(t.n,dtype='i4');g[t.cuts]=1;return g
def solve(t,D,K,R,method='minimum'):
 a=np.ascontiguousarray(D,dtype='i8');n,S=a.shape
 assert n==t.n and 0<=R<=K and n*S*(K+1)*(R+1)<2**29
 g=gaps(t);out=np.zeros(n,dtype='i4')
 y=getattr(lib,method)(n,S,K,R,g.ctypes.data,a.ctypes.data,out.ctypes.data)
 mask=tuple(map(int,np.flatnonzero(out)))
 assert y<=0 and len(mask)<=K and (not R or len(kp_stress.shape(mask,t))<=R)
 return y,mask
