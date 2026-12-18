import sys;sys.path.insert(0,'prev');from prep import *
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler
stats=[]
for k in ('D6','KP'):
 s=controlled_split(k) if k=='KP' else load_dataset(k).split()
 a,v,b=s.train,s.val,s.test
 Q=json.loads((Path('prev')/(k+'.json')).read_bytes())
 print(k,a.columns,list(Q)[:9])
 def history(q,L):
  x=q.x
  d={}
  for u in (a,v,b):
   for i,r in zip(u.issue,u.x):
    assert i not in d or np.isclose(d[i],r[0],equal_nan=True)
    d[i]=r[0]
  return np.array([[d.get((date.fromisoformat(i[:10])-timedelta(days=j)).isoformat()+i[10:],np.nan) for j in range(1,L+1)] for i in q.issue])
 def fitone(X,h,prob):
  A,V,T=X
  def sel(q):
   mask=(q.x[:,-1]==h)
   if not prob:mask &=np.isfinite(q.x[:,0])&np.isfinite(q.x[:,1])
   return mask
  j,l=map(sel,[a,v])
  w=a.weight[j];w=w/w.sum()
  mu=np.nan_to_num(np.nansum(A[j]*w[:,None],0)/np.maximum((np.isfinite(A[j])*w[:,None]).sum(0),1e-12))
  def imp(x):return np.c_[np.where(np.isfinite(x),x,mu),np.isfinite(x)]
  sc=StandardScaler().fit(imp(A[j]),sample_weight=w)
  x,y,z=[sc.transform(imp(t)) for t in (A[j],V[l],T)]
  u=a.y[j];m=w@u
  def test(c):
   if prob:
    f=LogisticRegression(C=c,max_iter=500).fit(x,u,sample_weight=w*len(u))
    fn=lambda t:f.predict_proba(t)[:,1]
   else:
    beta=np.linalg.solve(x.T@(x*w[:,None])+c*np.eye(x.shape[1]),x.T@(w*(u-m)))
    fn=lambda t:m+t@beta
   return np.average(abs(fn(y)-v.y[l])**(2 if prob else 1),weights=v.weight[l]),c,fn
  _,c,fn=min(test(c) for c in ([.01,.1,1] if prob else [.001,.1,1]))
  return fn(z),c
 if k=='D6':
  for L in (0,7,27):
   hist=[history(q,L) for q in (a,v,b)]
   for h in (21,45,69):
    y={i:float(t) for i,_,_,t in Q[str(h)] if t!=''}
    I=np.array([i for i in y if np.isfinite(b.x[i,0]) and np.isfinite(b.x[i,1])])
    print(h,L,len(I),np.isfinite(hist[2][I]).sum()/len(I))
    for extra in (0,1):
     X=[np.c_[q.x[:,[0,2]+[1]*extra],H] for q,H in zip((a,v,b),hist)]
     pred,c=fitone(X,h,False)
     for i in I:stats.append(dict(task=k,lead=h,date=b.issue[i][:10],length=L,model=str(extra),truth=y[i],pred=pred[i],penalty=c))
    if L==27:
     for i in I:
      val=hist[2][i,-1]
      stats.append(dict(task=k,lead=h,date=b.issue[i][:10],length=L,model='rotation',truth=y[i],pred=val if np.isfinite(val) else b.x[i,0],penalty=0))
 else:
  for h in (24,48):
   for name,cols in [('bulletin',[1]),('native',[0]),('both',[1,0])]:
    X=[q.x[:,cols] for q in (a,v,b)]
    pred,c=fitone(X,h,True)
    for label,arr in Q.items():
     if not label.endswith('/header/'+str(h)+'/gfz'):continue
     for i,t,_,y in arr:
      if y!='':
       assert b.x[i,-1]==h
       stats.append(dict(task=k,lead=h,date=t[:10],length=0,model=name,truth=float(y),pred=pred[i],penalty=c))
 save('abl.csv',stats)
