"""Independent audit after sampling. Count multiplicities of each attainable integer margin."""
from r1 import *
from math import gcd
checks=read(out/'r1_stress.csv')
design=read(out/'r1_design.csv')
rows=[];hist=[]
for t in trials:
 y=t.period;k=t.n//20
 for met in ['H','U']:
  coeff,base=p.raw(t,t.metrics[met],len(t.names))
  for name in ['Always_cal','Bulletin']:
   a,b=[t.names.index(z) for z in ['Combined',name]]
   select=[r for r in checks if (r['year'],r['metric'],r['baseline'])==(y,met,name)]
   general,=[r for r in select if r['design']=='up_to_two']
   lo,hi=[int(general[u]) for u in ['low','high']]
   x=np.asarray(coeff[:,:,a]-coeff[:,:,b],np.int64)
   start=int(base[a]-base[b])
   assert start==int(general['intact'])
   # Any prefix with feasible budget can be extended with zero losses, so its score lies in [lo,hi].
   step=max(1,int(np.gcd.reduce(x.flatten())))
   values=np.arange(lo,hi+1,step);S=x.shape[1]
   q=np.zeros((S,k+1,3,len(values)),np.int64)
   q[0,0,0,(start-lo)//step]=1
   assert S>=2 and S&(S-1)==0
   for i in range(t.n):
    u=np.zeros_like(q)
    # A retained file has no loss cost, and deletes the oldest history bit.
    u[::2]=q[:S//2]+q[S//2:]
    for s in range(S):
     v=2*s%S+1;g=int(i in t.cuts or not s%2)
     delta=int(x[i,s]//step)
     if abs(delta)>=len(values):continue
     u[v,1:,g:,max(0,delta):len(values)+min(0,delta)]+=q[s,:k,:3-g,max(0,-delta):len(values)-max(0,delta)]
    q=u
   for r in select:
    tag=r['design']
    v=q.sum((0,1,2)) if tag=='up_to_two' else q[:,k,2].sum(0)
    own=dict(year=y,design=tag,baseline=name,metric=met)
    total=int(v.sum())
    assert total==int(next(d['allowed_masks'] for d in design if d['year']==y and d['design']==tag))
    z=values[v>0]
    assert (min(z),max(z))==(int(r['low']),int(r['high']))
    rank=np.searchsorted(v.cumsum(),[total*.05,total*.95])
    prob=v[values>0].sum()/total
    rows.append(dict(**own,masks=total,intact=start,low=min(z),high=max(z),p05=values[rank[0]],p95=values[rank[1]],mean=v@values/total,positive=prob,tie=v[values==0].sum()/total,negative=v[values<0].sum()/total,mc_positive=float(r['positive']),abs_diff=abs(prob-float(r['positive']))))
    for score,count in zip(values,v):
     if count:hist.append(dict(**own,value=score,count=count))
    print(y,tag,name,met,total,round(prob,6),flush=True)
save('r1_census',rows);save('r1_multiplicities',hist)

