"""Univariate 28-day ridge control, comparison intervals relative to this control."""
from pathlib import Path
from datetime import datetime,timedelta
import numpy as np,sys
from spacewx import load_dataset
from compare import aggregate,panels,write
root=Path(sys.argv[1])
ds=load_dataset('D6')
s=ds.split()
def lag(part):
 times=[datetime.fromisoformat(str(i)[:19]) for i in part.issue]
 d=dict(zip(times,part.x[:,0]))
 x=np.array([[d.get(t-timedelta(days=i),np.nan) for i in range(27,-1,-1)] for t in times])
 assert np.allclose(x[:,-1],part.x[:,0],equal_nan=True)
 return x
X,V,Q=map(lag,[s.train,s.val,s.test])
def features(x):
 delta=x-x[:,[-1]]
 return np.c_[np.nan_to_num(delta),np.isnan(x).astype(float)]
y=s.train.y-X[:,-1]
p=np.where(np.isfinite(Q[:,-1]),Q[:,-1],s.test.x[:,3])
for h in (21,45,69):
 tr,val,test=[(u.x[:,4]==h)&np.isfinite(u.x[:,0]) for u in (s.train,s.val,s.test)]
 F=features(X[tr])
 mu=F.mean(0);sd=F.std(0).clip(1e-7)
 design=lambda x:(features(x)-mu)/sd
 A=design(X[tr]);b=y[tr].mean()
 def estimate(alpha):
  beta=np.linalg.solve(A.T@A+alpha*np.eye(A.shape[1]),A.T@(y[tr]-b))
  return lambda x:x[:,-1]+b+design(x)@beta
 fn=min(map(estimate,[.1,10.,1000.]),key=lambda g:np.mean(abs(g(V[val])-s.val.y[val])))
 p[test]=fn(Q[test])
P={m:np.load(root/(m+'.npy')) for m in ['chronos2','bolt']}
P['classic']=p[None,:]
stats=[]
for panel,rows in sorted(panels('D6',ds,[s]).items()):
 stats.extend(dict(task='D6',panel=panel,**r) for r in aggregate('D6',rows,P))
write(root/'lag.csv',stats)
