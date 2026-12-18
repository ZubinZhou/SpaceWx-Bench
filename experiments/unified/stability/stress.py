from grid import *
from datetime import datetime,timedelta
from reverse import back
def main():
 scores=[];runs=[];profiles=[];pairsout=[];checks=0
 for t in kp():
  y=t.period;ev=t.events;d=ev.st.d;ix,missing=ar.calendar(t,y[-2:])
  gap=tuple(sorted(ix[x] for x in missing))
  onset=[datetime.fromisoformat(u) for u,p in zip(ev.names,ev.peak) if p>=21]
  strong=tuple(sorted(j for dt,j in ix.items() if any(timedelta(hours=24)<x-dt<=timedelta(hours=48) for x in onset)))
  assert (len(onset),len(gap))==((6,27) if y=='2025' else (4,5))
  def decode(flags):
   f=3*(flags.any(0)&(d.y[:d.t,None]==0)).sum(0)
   h=np.logical_or.reduceat((flags[:,ev.idx]&(np.array([24,48])[:,None,None]-ev.delta[None,:,None]>=12)).any(0),ev.reduce,axis=0)
   return dict(H=h.sum(0),S=h[ev.peak>=21].sum(0),F=f,U=48*h.sum(0)-f)
  def store(typ,key,flag,ranks,offset=0,changed='',unmatched=''):
   v=decode(flag)
   for j,name in enumerate(t.names[:len(v['H'])]):
    scores.append(dict(year=y,family=typ,path=key,offset=offset,model=name,backup=(ranks>0).sum(),base=(ranks==4).sum(),changed=changed,unmatched=unmatched,**{k:a[j] for k,a in v.items()}))
   return v
  itime=np.array(d.issue,dtype='datetime64[s]') if not str(d.issue[0]).endswith('Z') else np.array([str(w)[:-1] for w in d.issue],dtype='datetime64[s]')
  slots=np.array([str(w)[:19] for w in d.slots],dtype='datetime64[s]')
  def simulate(mask,hours=None):
   valid=d.ids>=0
   blocked=np.isin(d.ids,mask)
   if hours!=None:blocked&=itime[:,None]<slots[d.ids]+np.timedelta64(hours,'h')
   ranks=np.where(valid&~blocked,np.arange(4),4).min(1)
   return ev.alert[np.arange(len(ranks)),ranks].reshape(2,d.t,d.m),ranks
  intact=store('control','intact',*simulate(()))
  for suff in ['-modified','-wmo']:
   z=ar.outcomes(ar.panel(ar.BANK,d.name+suff))
   assert np.array_equal(d.issue,z.issue) and np.array_equal(d.y,z.y) and t.names[:6]==z.models
   e=ar.Events(ar.Study(z,np.array(t.q)[:,:6]),0,False)
   h,f,r=ar.score(e,(),True)
   v=store('control',suff[1:],e.alert[np.arange(len(r)),r].reshape(2,d.t,6),r)
   assert np.array_equal(h.sum(0),v['H']) and np.array_equal(f,v['F'])
  look={(i,z.slots[k]):j for (i,j),k in np.ndenumerate(z.ids) if k>=0}
  for typ,mask in [('archive',gap),('strong',strong)]:
   K=len(mask);shape=kp_stress.shape(mask,t);R=len(shape)
   print(y,typ,K,shape,flush=True)
   for lag in (6,12,24,48):
    flag,r=simulate(mask,lag)
    store(typ,'delay'+str(lag),flag,r,changed=int((r!=simulate(mask)[1]).sum()))
   if typ=='archive':
    flags,r=simulate(mask);cf=flags[:,:,:6].copy();changed=unmatched=0
    for i,j in enumerate(r):
     if j==4:continue
     k=look.get((i,d.slots[d.ids[i,j]]))
     if k==None:unmatched+=1;continue
     new=e.alert[i,k]
     changed+=int((new!=ev.alert[i,j,:6]).any())
     cf[i//d.t,i%d.t]=new
    store(typ,'matched_copy',cf,r,changed=changed,unmatched=unmatched)
   patterns=kp_stress.rolls(t,ix,mask);values=[]
   for l,off in patterns.items():
    flags,r=simulate(l)
    v=store(typ,'delete',flags,r,off)
    h,f,r2=ar.score(ev,l,True)
    assert np.array_equal(r2,r) and np.array_equal(h.sum(0),v['H']) and np.array_equal(v['F'],f)
    values.append(v)
    profiles.append(dict(year=y,family=typ,offset=off,n=t.n,files=K,runs=R,over5=int(K>t.cap),over2=int(R>2),ids=ids(l)))
   for metric in ['H','U']:
    arr=np.array([v[metric] for v in values]);m=11
    def record(kind,limit,L,hi):
     assert (L<=hi).all()
     runs.append(dict(year=y,family=typ,metric=metric,files=K,runs=limit,layout=kind,strict=sum(L[i,j]>0 or hi[i,j]<0 for i,j in pairs(range(m),2)),flip=sum(L[i,j]<0<hi[i,j] for i,j in pairs(range(m),2))))
     for i,j in pairs(range(m),2):pairsout.append(dict(year=y,family=typ,metric=metric,files=K,runs=limit,layout=kind,a=t.names[i],b=t.names[j],low=L[i,j],high=hi[i,j]))
    M=(arr[:,:,None]-arr[:,None,:]).min(0)
    record('rotations',R,M,-M.T)
    u=t.metrics[metric]
    for rmax in [max(R,4),0]:
     dp=back(t,u,rmax,max(K,t.cap))
     for r0 in (sorted({2,4,R}) if rmax else [0]):
      if r0>K:continue
      v=dp[:r0+1,K,2*m:].min(0).reshape(m,m)
      if r0==R:
       w=dp[R,K,2*m:].reshape(m,m)
       assert (w<=M).all() and (v<=w).all()
       record('exact_runs',R,w,-w.T)
      if r0 and r0>=R or not r0:assert (v<=M).all()
      record('fixed_count',r0 or 'free',v,-v.T)
      if typ=='archive':
       for k in sorted(set([K,t.cap])):
        a=dp[:r0+1,:k+1,2*m:].min((0,1)).reshape(m,m)
        if k==K:assert (a<=v).all()
        if k==t.cap:
         old=[x for x in read(ex/'unified/matrix/out/pairs.csv') if x['period']==y and x['protocol']=='joint5' and x['metric']==metric and x['runs']==str(r0 or 'free') and x['pct']=='5']
         assert len(old)==55
         for x in old:
          i,j=t.names.index(x['a']),t.names.index(x['b'])
          assert (a[i,j],-a[j,i])==(int(x['low']),int(x['high']));checks+=1
        runs.append(dict(year=y,family=typ,metric=metric,files=k,runs=r0 or 'free',layout='up_to',strict=sum(a[i,j]>0 or a[j,i]>0 for i,j in pairs(range(m),2)),flip=sum(a[i,j]<0 and a[j,i]<0 for i,j in pairs(range(m),2))))
 for name,rows in [('scenarios',scores),('layouts',runs),('shifts',profiles),('layout_pairs',pairsout)]:save(out/(name+'.csv'),rows)
 print('prior checks',checks)
if __name__=='__main__':main()
