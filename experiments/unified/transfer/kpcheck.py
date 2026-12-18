from commoncheck import *
from inputs import view,historical_labels,log_odds
def panel(n):
 return tasks.outcomes(tasks.panel(tasks.BANK,n))
def train():
 d=view('fixed','train');y=(historical_labels(d)>=15).astype(float)
 assert d.stop=='2024-02-01T00:00:00Z' and len(y)==2904
 return d.native.reshape(2,-1),y
def terminal(d,X,y):
 native=view('fixed',d.name.split('-')[1]);assert np.array_equal(native.issue,d.issue) and np.array_equal(native.ids,d.ids)
 out=[]
 for i,(x,z) in enumerate(zip(X,native.native.reshape(2,-1))):
  a=log_odds(x);b=log_odds(z)
  def fit(A,B,pen=1,offset=False):
   def mat(t):return np.column_stack([np.ones(len(t)),(t-A.mean(0))/A.std(0)])
   M=mat(A);N=mat(B);r=np.full(M.shape[1],pen,dtype=float);r[0]=0
   def prob(u):return 1/(1+np.exp(-np.clip(u,-60,60)))
   beta=np.zeros(len(r));beta[0]=log_odds(y.mean())-offset*a.mean()
   def cost(w):
    u=M@w+offset*a
    return (np.logaddexp(0,u)-y*u).sum()+.5*np.dot(w*r,w)
   for step in range(100):
    p=prob(M@beta+offset*a);g=M.T@(p-y)+r*beta
    if abs(g).max()<1e-7:break
    direction=np.linalg.solve((M.T*(p*(1-p)))@M+np.diag(r),g)
    for k in range(35):
     w=beta-direction*2**(-k)
     if cost(w)<=cost(beta)+1e-11:beta=w;break
    else:raise ValueError('no descent')
   assert abs(g).max()<1e-6
   return prob(N@beta+offset*b)
  ref=fit(a[:,None],b[:,None])
  assert np.max(abs(ref-d.p[:,4,-1].reshape(2,-1)[i]))<1e-8
  def spline(u):return np.column_stack([u,np.maximum(0,u[:,None]-np.quantile(a,[.25,.5,.75]))])
  def tanh(u):return np.tanh((u[:,None]-np.quantile(a,np.arange(1,10)/10))/a.std())
  cuts=np.quantile(x,np.arange(1,10)/10)
  ix=np.searchsorted(cuts,x);iz=np.searchsorted(cuts,z)
  bins=(np.bincount(ix,weights=y,minlength=10)+30*y.mean())/(np.bincount(ix,minlength=10)+30)
  out.append(np.column_stack([fit(x[:,None],z[:,None]),fit(spline(a),spline(b),5),bins[iz],fit(tanh(a),tanh(b),5),fit(np.empty((len(x),0)),np.empty((len(z),0)),offset=True)]))
 return np.vstack(out)
def change(d,z,rotation,chain):
 e=copy(d);e.p=d.p.copy()
 if rotation>=0:
  e.p[:,-1,:5]=np.roll(z,rotation,axis=1)
  ii,jj=np.nonzero(d.ids<0);e.p[ii,jj]=e.p[ii,4]
 if not chain:e.p[:,1:4]=e.p[:,4:5]
 assert np.array_equal(e.p[d.ids[:,0]>=0,0],d.p[d.ids[:,0]>=0,0])
 assert np.all(e.p[:,:,5]==d.p[:,:,5])
 return e
def calibrate(d,rule):
 if rule=='per':return comparison.fit(d,5,False)
 s=d.p[:,0].reshape(2,d.t,d.m)[:,d.y[:d.t]==0]
 n=s.shape[1];b=n//20
 ranks=np.sort(s,axis=1)[:,::-1];qs=[]
 for j in range(d.m):
  def loss(k):return (s[:,:,j]>ranks[:,k:k+1,j]).any(0).sum()
  l=0;r=n
  while r>l+1:
   k=(r+l)//2
   if loss(k)<=b:l=k
   else:r=k
  assert loss(l)<=b and (r==n or loss(r)>b)
  qs.append(ranks[:,l,j])
 return np.array(qs).T
def build(d,q,chain=True):
 groups=comparison.episodes(d.y[:d.t]);g=[list(map(int,u)) for u in groups]
 c=tasks.Study(d,q).calendar
 t=tasks.finish('KP',d.target[0][:4],d.models,c.files,c.slots,c.cuts,[],None)
 alerts=d.p>np.repeat(q,d.t,axis=0)[:,None,:]
 t.events=Obj(st=Obj(d=d),groups=g,names=[d.target[a[0]] for a in g],alert=alerts,peak=[max(d.kp[a]) for a in g])
 # Original tables use the full chain. With direct fallback the first input alone matters.
 t.units=[]
 if chain:
  for a,label in zip(g,t.events.names):
   use=[i+o for i in a for o,h in [(0,24),(d.t,48)] if h-3*(i-a[0])>=12]
   keys=sorted(set(map(int,d.ids[use].flat))-{-1})
   rank=np.full((1<<len(keys),len(use)),4)
   for k in range(3,-1,-1):
    for j,i in enumerate(use):
     if d.ids[i,k]>=0:rank[(np.arange(len(rank))&(1<<keys.index(d.ids[i,k])))==0,j]=k
   t.units.append(tasks.unit(keys,alerts[use,rank].any(1),label))
 hits,neg=scoring(t,chain)
 @functools.lru_cache(2048)
 def play(mask):
  ok=(d.ids>=0)&~np.isin(d.ids,mask)
  if not chain:ok[:,1:]=False
  pos=np.where(ok.any(1),ok.argmax(1),4)
  flags=alerts[np.arange(len(pos)),pos].reshape(2,d.t,d.m)
  F=3*(flags.any(0)&(d.y[:d.t,None]==0)).sum(0)
  H=np.zeros(d.m,dtype=int)
  for a in g:H+=flags[0,a[:5]].any(0)|flags[1,a[:13]].any(0)
  return dict(H=H,U=48*H-F,F=F,terminal=int((pos==4).sum()),backup=int(((pos>0)&(pos<4)).sum()))
 return t,dict(H=hits,U=objective(hits,neg,t,'U')),play
def counts(d,chain,t):
 units=[]
 for row in d.ids:
  keys=sorted(int(k) for k in (row if chain else row[:1]) if k>=0)
  a=np.zeros((1<<len(keys),1),int);a[-1]=-1
  units.append(tasks.unit(keys,a,'count'))
 obj=copy(t);obj.names=['count'];D,b=raw(obj,units,1)
 a,mask=solve(obj,D[:,:,0],t.cap,2)
 return int(-a-b[0]),mask
def compute(d,q,meta,chain,short=False):
 t,us,play=build(d,q,chain);z=play(())
 edges=[];sums=[];items=[]
 for metric,units in us.items():
  if short and metric=='U':continue
  rows=verify(t,units,play,metric,meta,True);edges+=rows
  sums.append(summary(t,rows,meta))
 for j,n in enumerate(d.models):
  items.append(dict(**meta,model=n,q24=q[0,j],q48=q[1,j],calls=2*d.t,terminal=z['terminal'],events=len(us['H']),H=z['H'][j],F=z['F'][j],U=z['U'][j],negative=(d.y[:d.t]==0).sum(),union_pct=100*z['F'][j]/(3*(d.y[:d.t]==0).sum())))
 return t,edges,sums,items,play
def run():
 ds=[panel(n) for n in ['fixed-valid24','fixed-year25','fixed-year26']]
 X,y=train();alts=[terminal(d,X,y) for d in ds]
 pairs0=[];sums=[];items=[];exposure=[];cross=[];cal=[]
 for i in [1,2]:
  d=ds[i]
  runs={}
  for chain in [True,False]:
   for rot in [-1,0,1,2,3,4]:
    v=change(ds[0],alts[0],rot,chain);e=change(d,alts[i],rot,chain)
    for cut in ['per','joint_locked','joint_refit']:
     if rot>0 and cut=='joint_locked':continue
     q=calibrate(v if cut=='joint_refit' else ds[0],cut)
     if cut=='joint_refit':
      assert np.all((v.p[:,0].reshape(2,v.t,v.m)[:,v.y[:v.t]==0]>q[:,None,:]).any(0).mean(0)<=.05)
     meta=dict(period=str(2024+i),policy='chain' if chain else 'direct',rotation=rot,cut=cut)
     t,p,s,w,play=compute(e,q,meta,chain,rot>0);pairs0+=p;sums+=s;items+=w
     if rot<=0:runs[chain,rot,cut]=(p,play)
     if rot==-1 and cut=='per':
      maxc,m=counts(e,chain,t);assert play(m)['terminal']==maxc
      exposure.append(dict(period=t.period,policy=meta['policy'],calls=2*d.t,initial=play(())['terminal'],maximum=maxc,extra=maxc-play(())['terminal'],files=ids(m)))
      if chain:cal.extend(manifests(t))
    print(i,chain,rot,len(pairs0),flush=True)
  for (chain,rot,cut),(p,play) in runs.items():
    for r in p:
     j,k=map(d.models.index,[r['a'],r['b']])
     for key in ['min_ids','max_ids']:
      m=tuple(map(int,r[key].split()))
      for cc,rr in it.product([True,False],[-1,0]):
       v=runs[cc,rr,cut][1](m);sc=v[r['metric']]
       cross.append(dict(**{k:r[k] for k in ('period','policy','cut','metric','a','b')},source=rot,side=key,test_policy='chain' if cc else 'direct',rotation=rr,margin=sc[j]-sc[k],terminal=v['terminal'],backup=v['backup'],files=ids(m)))
 for n,x in [('kp_pairs',pairs0),('kp_summary',sums),('kp_services',items),('kp_terminal',exposure),('kp_cross',cross),('kp_calendar',cal)]:write(n,x)
if __name__=='__main__':run()
