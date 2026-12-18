from pathlib import Path
import sys,json,csv,numpy as np
p=Path('prev').resolve()
sys.path.insert(0,str(p))
from prep import read,save,fit,prior,load_dataset,aggregate
out=Path(sys.argv[1]);out.mkdir()
metrics=[];choices=[];coverage=[]
def reg(k,s,h,extra):
 def features(X):
  if k=='D6':return X[:,[0,2,1] if extra else [0,2]]
  return X.reshape(len(X),24,-1)[:,:,0][:,::-1]
 def split(a):
  X=features(a.x)
  J=np.isfinite(X[:,0])
  if h:J&=(a.x[:,4]==h)&np.isfinite(a.x[:,1])
  W=a.weight[J]
  return X[J],a.y[J],W/W.sum()
 x,y,w=split(s.train);v,z,g=split(s.val)
 def mean(a):return (a*w[:,None]).sum(0)
 mu=mean(np.nan_to_num(x))/np.maximum(mean(np.isfinite(x)),1e-10)
 def imp(a):return np.c_[np.where(np.isfinite(a),a,mu),np.isfinite(a)]
 b=mean(imp(x));sd=mean((imp(x)-b)**2)**.5;sd[sd<1e-8]=1
 def F(a):return (imp(a)-b)/sd
 A=F(x);base=y@w
 def estimate(lam):
  beta=np.linalg.solve(A.T@(A*w[:,None])+lam*np.eye(A.shape[1]),A.T@(w*(y-base)))
  return lambda X:base+F(features(X))@beta, (np.abs(base+F(v)@beta-z)**(1 if h else 2))@g
 tests=[(a,*estimate(a)) for a in [.001,.1,1.]]
 a,fn,loss=min(tests,key=lambda a:a[-1])
 choices.append(dict(task=k,fold=s.fold,lead=h,bulletin=extra,train=len(y),validation=len(z),penalty=a,loss=loss))
 return fn
for k in ['D1','D2','D3']:
 radio=k=='D6'
 ds=load_dataset(k,None if radio else fit/'local'/k)
 Z=dict(np.load(p/(k+'.npz')))
 P={m:Z[m] for m in ['rule','classic','ridge','bolt','chronos2']}
 if radio:
  for m in ['bolt','chronos2']:P[m]=np.load(p/'aligned'/(m+'.npy'))
 parts=list(ds.splits());X=np.concatenate([s.test.x for s in parts])
 assert np.allclose(X,Z['X'],equal_nan=True)
 for extra in ([False,True] if radio else [False]):
  y=P['rule'].copy();pos=0
  if radio:
   queries=read(prior/'demo/T3/queries.csv')
   q=np.array([[float(r['current']),float(r['forecast']),float(r['prior'] or 'nan'),0,int(r['lead_h'])] for r in queries])
   qq=np.full(len(q),np.nan)
  for s in parts:
   x=s.test.x
   for h in ([21,45,69] if radio else [0]):
    f=reg(k,s,h,extra)
    J=np.isfinite(x[:,0] if radio else x.reshape(len(x),24,-1)[:,-1,0])
    if h:
     J&=x[:,4]==h
     assert np.isfinite(x[J,1]).all()
     Q=q[:,4]==h;qq[Q]=f(q[Q])
    y[0,pos+np.flatnonzero(J)]=f(x[J])
   pos+=len(x)
  tag='with_bulletin' if extra else 'matched'
  P[tag]=y
  if radio:
   assert np.isfinite(qq).all() and min(qq)>=0
   save(out/(tag+'.csv'),[dict(id=r['id'],p=a) for r,a in zip(queries,qq)])
   full={(r['issue_utc'],r['target_utc']):a for r,a in zip(queries,qq) if r['version']=='full'}
   keep=np.array([(i,t) in full for i,t in zip(s.test.issue,s.test.target)])
   assert keep.sum()==2943
   np.testing.assert_allclose(y[0,keep],[full[i,t] for i,t in zip(s.test.issue,s.test.target) if (i,t) in full])
 data=json.loads((p/(k+'.json')).read_text())
 for panel,rows in data.items():
  active=np.isfinite(X[:,0] if radio else X.reshape(len(X),24,-1)[:,-1,0])
  subsets={'all':rows,'direct':[r for r in rows if active[r[0]]]}
  if k=='D2':subsets['storm']=[r for r in rows if float(r[3])<=-100]
  if radio:
   subsets['complete']=[r for r in rows if keep[r[0]]]
   subsets['outside']=[r for r in rows if not keep[r[0]]]
   subsets['change20']=[r for r in rows if active[r[0]] and abs(float(r[3])-X[r[0],0])>=20]
  for subset,R in subsets.items():
   M={m if m!='classic' else 'selected':v for m,v in P.items() if m!='matched'}
   M['matched']=P['matched']
   M['classic']=P['rule']
   for r in aggregate(k,R,M):
    if r['span_days'] in (28,0):
     if subset=='outside':r['lo']=r['hi']=''
     if r['model']=='classic':r['model']='persistence'
     metrics.append(dict(task=k,panel=panel,subset=subset,**r))
  coverage.append(dict(task=k,panel=panel,n=len(rows),direct=len(subsets['direct']),verified=sum(x[3]!='' for x in rows),both=sum(x[3]!='' for x in subsets['direct'])))
 print(k,len(metrics))
save(out/'metrics.csv',metrics);save(out/'choices.csv',choices);save(out/'coverage.csv',coverage)
