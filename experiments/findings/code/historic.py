from pathlib import Path
import os,sys,math
from functools import lru_cache
here=Path.cwd()
H=here.parent/'archive'
sys.path.insert(0,str(H));os.chdir(H)
from history import panel,response,rd,wr,np,p,tasks,rs
os.chdir(here)
ref=rd(H/'windows.csv')
out=[];events=[]
for key in ['R1','R2']:
 for yr in [*range(2013,2019),2024,2025,2026]:
  src='IEM' if yr<2019 else 'NOAA'
  d=panel(src,yr,key)
  k=key=='R1';off=np.array([24,48] if k else [47.5,35.5,23.5])
  pos=d.y>=(15 if k else 1);neg=(d.y>=0)&~pos
  gs=response.episodes(pos) if k else [np.array([i]) for i in np.flatnonzero(pos)]
  for rule,cap in ([('K5',15)] if k else [('P10',10),('P20',20)]):
   reference,=[v for v in ref if v['task']==key and v['source']==src and v['year']==str(yr) and v['rule']==rule]
   assert reference['calendar']==d.t.calendar and int(reference['positive'])==len(gs)
   avail=d.ids[:,:,0]>=0
   flag=(d.v[:,:,0]>=cap)&avail
   keep=np.array([((flag[g])&(off[None,:]-3*(g-g[0])[:,None]>=12)).any(0) for g in gs],bool).reshape(-1,len(off))
   meta=dict(task=key,year=yr,source=src,rule=rule)
   for hit,g in zip(keep,gs):
    events.append(dict(**meta,date=d.dates[g[0]],peak=d.y[g].max(),flags=' '.join(str(int(v)) for v in hit)))
   for m in range(1,2**len(off)):
    use=[j for j in range(len(off)) if m&(1<<j)]
    h=int(keep[:,use].any(1).sum());f=int(flag[neg][:,use].any(1).sum())*(3 if k else 1)
    if m==(1<<len(off))-1:assert (h,f)==(int(reference['H']),int(reference['F']))
    if m==(1<<(len(off)-1))-1:assert (h,f)==(int(reference['reducedH']),int(reference['reducedF']))
    out.append(dict(**meta,inputs='+'.join(str(off[j]) for j in use),available=avail[:,use].sum(),calls=avail[:,use].size,events=len(gs),negative=neg.sum(),hits=h,false=f,strong_hits=sum(int(hit[use].any()) for hit,g in zip(keep,gs) if k and d.y[g].max()>=21)))
wr('history_splits.csv',out);wr('historical_events.csv',events)
summary=[]
for rule in ['K5','P10','P20']:
 for period,years in [('early',range(2013,2019)),('2024',[2024]),('main',[2025,2026])]:
  rows=[a for a in out if a['year'] in years and a['rule']==rule]
  ids=list(dict.fromkeys(a['inputs'] for a in rows))
  for name in ids:
   rr=[a for a in rows if a['inputs']==name];full=[a for a in rows if a['inputs']==ids[-1]]
   z=dict(rule=rule,period=period,inputs=name,**{v:sum(int(a[v]) for a in rr) for v in ['available','calls','events','negative','hits','false','strong_hits']},years_improved_by_union=sum(a['hits']>b['hits'] for a,b in zip(full,rr)))
   summary.append(z)
wr('history_summary.csv',summary)
@lru_cache(None)
def prob(n,p0):
 return np.array([math.comb(n,i)*p0**i*(1-p0)**(n-i) for i in range(n+1)])
@lru_cache(None)
def power(n,win):
 null=prob(n,.5).cumsum()
 reject=2*np.minimum(null,null[::-1])<=.05
 return prob(n,win)[reject].sum()
orig=rd(H/'intact.csv'); R=rd(H/'roster.csv')
results=[]; evs=[]
import itertools
ds=p.panels();q=tasks.joint_cut(ds[0])
for orig_task,d in zip(tasks.kp(),ds[1:]):
 assert np.array_equal(orig_task.events.st.d.ids,d.ids)
 orig_task.events.st.d=d;orig_task.names=d.models
 t=rs.alerts(orig_task,q,0,False);ev=t.events
 avail=d.ids[:,0]>=0
 flags=ev.alert[np.arange(2*d.t),np.where(avail,0,4)].reshape(2,d.t,d.m)
 delta=np.array([24,48])[:,None,None]-ev.delta[None,:,None]
 hits=(np.maximum.reduceat(np.where(flags[:,ev.idx],delta,-999).max(0),ev.reduce,axis=0)>=12).astype(int)
 for label,a0 in zip(ev.names,hits):evs.append(dict(year=t.period,event=label,**dict(zip(t.names,a0))))
 for i,name in enumerate(t.names):
  line,=[r for r in orig if r['mode']=='standard' and r['year']==t.period and r['name']==name]
  assert int(line['H'])==hits[:,i].sum()
 for i,j in itertools.combinations(range(d.m),2):
  a,b=t.names[i],t.names[j];x=hits[:,i]-hits[:,j];n=int(abs(x).sum())
  row,=[r for r in R if r['year']==t.period and r['mode']=='standard' and r['metric']=='H' and r['notice']=='12' and r['family']=='default' and r['a']==a and r['b']==b]
  assert int(row['intact'])==x.sum()
  strict=int(int(row['low'])>0 or int(row['high'])<0)
  results.append(dict(year=t.period,a=a,b=b,events=len(x),strict=strict,wins=sum(x>0),losses=sum(x<0),discordant=n,pmin=min(1.,2.**(1-n)),**{'power'+str(v):power(n,v/100) for v in [60,70,75,80,90]}))
wr('resolution.csv',results);wr('hit_matrix.csv',evs)
wr('power.csv',[dict(discordant=n,**{'power'+str(p):power(n,p/100) for p in [60,70,75,80,90]}) for n in range(0,201)])
for year in ['2025','2026','all','strict']:
 ss=[v for v in results if v['year']==year or year=='all' or (year=='strict' and v['strict'])]
 print(year,len(ss),np.quantile([v['discordant'] for v in ss],[0,.25,.5,.75,1]),sum(v['pmin']>.05 for v in ss),sum(v['power75']>=.8 for v in ss))
assert len(results)==110 and sum(x['strict'] for x in results)==28
print('first n at .8 for 75:25',next(n for n in range(201) if power(n,0.75)>=.8))
