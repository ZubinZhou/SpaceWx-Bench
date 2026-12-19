from studyio import *
os.environ['SCR']=str(here)
os.environ['EXPERIMENTS']=str(ex)
sys.path.insert(0,str(repo/'analysis/primary'))
import gaps
p=gaps.protocol_data.load()
trials=[t for t in gaps.prepare(p) if t.task=='KP']
policy=repo/'analysis/policy/results'
margins=read(repo/'analysis/primary/results/gap_margins.csv')
changes=read(policy/'r1_changes.csv')
names=['Always_cal','Bulletin','Combined']
years=['2025','2026']
def weights(n):
 rng=np.random.default_rng(20261219)
 idx=(rng.integers(n,size=(3000,(n+26)//27))[:,:,None]+np.arange(27))%n
 return np.stack([np.bincount(row,minlength=n) for row in idx.reshape(3000,-1)[:,:n]])
def rel(year,lead,model,y,x):
 edges=np.array([0,.01,.02,.05,.10,.20,.40,.60,.80,1])
 bins=np.searchsorted(edges[1:-1],x,side='right')
 freq=y.mean();random=freq*(1-freq);bs=np.mean((y-x)**2)
 assert np.isin(y,[0,1]).all() and np.isfinite(x).all() and x.min()>=0 and x.max()<=1
 R=S=E=V=C=0.
 for i,(l,h) in enumerate(zip(edges,edges[1:])):
  a=bins==i
  if not a.any():continue
  z=x[a];b=y[a];w=a.mean();m=z.mean();o=b.mean()
  R+=w*(m-o)**2;S+=w*(freq-o)**2;E+=w*abs(m-o)
  V+=w*z.var();C+=w*((z-m)*(b-o)).mean()
  bins_out.append(dict(year=year,lead=lead,model=model,left=l,right=h,n=len(z),pos=int(b.sum()),forecast=m,observed=o))
 equal(random+R-S+V-2*C,bs,1e-12)
 cal.append(dict(year=year,lead=lead,model=model,n=len(y),positives=int(y.sum()),rate=freq,mean_prob=x.mean(),bias=x.mean()-freq,brier=bs,positive_loss=np.mean((1-x[y==1])**2),negative_loss=np.mean(x[y==0]**2),ece=E,reliability=R,resolution=S,uncertainty=random,within=V-2*C))
cal=[];bins_out=[];events=[];stats=[];credits=[];breaks=[];pool=[];checksets=read(policy/'r1_event_sets.csv')
for t in trials:
 d=t.events.st.d;year=t.period
 cols=[t.names.index(k) for k in names]
 q=np.array(t.q)[:,cols];n=d.t
 for j,k in enumerate(names):
  a,=[r for r in read(policy/'r1_calibration.csv') if r['model']==k]
  equal(q[:,j],[float(a['q24']),float(a['q48'])])
 v=d.p[:,0,cols].reshape(2,n,3)
 Y=d.y[:n];assert np.array_equal(Y,d.y[n:]) and np.array_equal(d.target[:n],d.target[n:])
 pool.append((Y,v))
 def diagnostics(tag,y,v):
  for i,name in enumerate(names):
   for h in [0,1,2]:
    rel(tag,[24,48,'both'][h],name,y if h<2 else np.tile(y,2),v[h,:,i] if h<2 else v[:,:,i].ravel())
 diagnostics(year,Y,v)
 A=v>q[:,None,:]
 false=3*A.any(0)*(1-Y)[:,None];err=((v-Y[None,:,None])**2).mean(0)
 lead=np.zeros((n,3),int)
 onsets=np.flatnonzero(Y & ~np.r_[0,Y[:-1]])
 assert len(onsets)==len(t.events.groups)
 anchors={a['onset']:a for a in read(P(os.environ['TM'])/'base/results/r1_events.csv') if a['year']==year and a['scenario']=='available'}
 for i,group in zip(onsets,t.events.groups):
  assert group[0]==i and Y[i-1]==0 and Y[group[-1]+1]==0
  lags=np.array([24,48])[:,None]-3*(group-i)[None]
  lead[i]=np.where((lags>=12)[:,:,None]&A[:,group],lags[:,:,None],0).max((0,1))
  a=anchors[d.target[i]]
  equal(lead[i,1:],[int(a['latest']),int(a['both'])])
  events.append(dict(year=year,onset=str(d.target[i]),bins=len(group),peak_kp_thirds=int(d.kp[group].max()),**dict(zip(names,lead[i]))))
 hit=(lead>0).astype(int)
 for m in range(8):
  pat=np.array([(m>>i)&1 for i in range(3)])
  count=sum(int(r['events']) for r in checksets if r['year']==year and r['scenario']=='available' and [int(r[k]) for k in names]==list(pat))
  assert count==np.all(hit[onsets]==pat,axis=1).sum()
 day,idx=np.unique(d.target[:n].astype('U10'),return_inverse=True)
 w=weights(len(day))
 def boot(x):
  daily=np.zeros((len(day),3));np.add.at(daily,idx,x)
  return w@daily
 hb,fb,eb=boot(hit),boot(false),boot(err)/(w@np.bincount(idx))[:,None]
 for j,k in enumerate(names[:2]):
  inter=(hit[:,j]*hit[:,2]).astype(bool)
  dh=hit[:,2]-hit[:,j];df=false[:,2]-false[:,j]
  bchange=err[:,j]-err[:,2]
  row=dict(year=year,baseline=k,nevents=len(onsets),both=int(inter.sum()),added=int((dh>0).sum()),lost=int((dh<0).sum()),neither=len(onsets)-int(hit.any(axis=1).sum())+int(((hit[:,2]+hit[:,j]==0)&(hit[:,1-j]==1)).sum()),earlier=int((inter&(lead[:,2]>lead[:,j])).sum()),later=int((inter&(lead[:,2]<lead[:,j])).sum()),same=int((inter&(lead[:,2]==lead[:,j])).sum()),positive_contribution=bchange[Y==1].sum()/n,negative_contribution=bchange[Y==0].sum()/n)
  assert sum(row[k] for k in ('both','added','lost','neither'))==len(onsets)
  ref,=[r for r in changes if (r['year'],r['scenario'],r['baseline'],r['compare'])==(year,'available',k,'Combined')]
  hu=hb[:,2]-hb[:,j];fu=fb[:,2]-fb[:,j]
  for name,obs,arr in [('hits',dh.sum(),hu),('false_hours',df.sum(),fu),('u48',48*dh.sum()-df.sum(),48*hu-fu),('brier_gain',bchange.mean(),eb[:,j]-eb[:,2])]:
   row[name]=obs;row[name+'_lo'],row[name+'_hi']=np.quantile(arr,[.025,.975])
   for x in [name,name+'_lo',name+'_hi']:equal(row[x],float(ref[x]))
  for c in (0,12,24,48,72,96,192):
   lo,hi=np.quantile(c*hu-fu,[.025,.975])
   credits.append(dict(year=year,baseline=k,credit=c,delta=c*dh.sum()-df.sum(),lo=lo,hi=hi))
  stats.append(row)
diagnostics('both',np.concatenate([a[0] for a in pool]),np.concatenate([a[1] for a in pool],1))
assert len(events)==104 and len({r['onset'] for r in events})==104 and sum(x['peak_kp_thirds']>=21 for x in events)==10
for k in names[:2]:
 for level in ['all','Kp7+']:
  a=[e for e in events if level=='all' or e['peak_kp_thirds']>=21]
  x=np.array([[int(e[n]>0) for n in (k,'Combined')] for e in a])
  j=[r for r in stats if r['baseline']==k];dh=sum(r['hits'] for r in j);df=sum(r['false_hours'] for r in j)
  summary=dict(baseline=k,scope=level,n=len(a),shared=int(x.prod(1).sum()),added=int((x[:,1]>x[:,0]).sum()),lost=int((x[:,0]>x[:,1]).sum()),neither=int((x.sum(1)==0).sum()),break_even=df/dh if level=='all' and dh else '')
  breaks.append(summary);print(summary)
save('r1_overlap',breaks);save('r1_pairs',stats);save('r1_calibration',cal);save('r1_bins',bins_out);save('r1_utility',credits)
tmp=here/'work'
with (tmp/'event_ledger.csv').open('w',encoding='utf8',newline='') as f:
 w=csv.DictWriter(f,fieldnames=list(events[0]),lineterminator='\n');w.writeheader();w.writerows(events)
print('Rebuilt 104 events, 4 paired results and all original time intervals. Verified exact decomposition.',flush=True)
if __name__=='__main__' and 'stress' in sys.argv:
 from stress import run
 run(p,trials,gaps,margins)
