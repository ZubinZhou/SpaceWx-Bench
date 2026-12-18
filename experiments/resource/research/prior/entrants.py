"""One fixed training recipe. Read only prepare exports, never test labels."""
import csv,sys,torch,numpy as np
from pathlib import Path
from torch import nn
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.linear_model import Ridge
torch.set_num_threads(1)
root,out=map(Path,sys.argv[1:])
out.mkdir()
class Residual(nn.Module):
 def __init__(self):
  super().__init__()
  self.f=nn.Sequential(nn.LayerNorm(64),nn.Linear(64,64),nn.SiLU(),nn.Linear(64,64))
 def forward(self,x):return x+self.f(x)
for k in ['T2','T3']:
 flare=k=='T2'
 def data(f):
  with (root/k/(f+'.csv')).open() as h:r=list(csv.DictReader(h))
  if not flare:r=[v for v in r if v['current'] and v['forecast']]
  if flare:
   X=[[float(v['value_'+str(i)] or 0) for i in range(4)]+[float(bool(v['value_'+str(i)])) for i in range(4)]+[float(v['cycle'])] for v in r]
  else:
   X=[[float(v['current']),float(v['forecast'])-float(v['current']),float(v['current'])-float(v['prior'] or v['current']),float(bool(v['prior'])),float(v['lead_h'])] for v in r]
  x=np.array(X)
  off=0 if flare else x[:,0]
  scale=1 if flare else 15
  return x,(np.array([float(v['y']) for v in r])-off)/scale if f!='queries' else [v['id'] for v in r],off,scale
 X,y,_,_=data('train')
 V,z,_,_=data('validation')
 Q,ids,offset,scale=data('queries')
 assert len(ids)==(8869 if flare else 5886) and np.isfinite(y).all()
 print(k,len(y),len(z),len(ids))
 mu=X.mean(0);sd=X.std(0).clip(.000001)
 X,V,Q=[torch.tensor((x-mu)/sd,dtype=torch.float32) for x in (X,V,Q)]
 Y=torch.tensor(y,dtype=torch.float32)
 def save(name,p):
  a=offset+scale*p
  assert np.isfinite(a).all() and min(a)>=0 and max(a)<=(1 if flare else 10000)
  with (out/(k+name+'.csv')).open('x',newline='') as f:
   w=csv.writer(f,lineterminator='\n');w.writerow(['id','p']);w.writerows(zip(ids,map(float,a)))
 if not flare:
  for name,m in [('ridge',Ridge(alpha=1)),('boost',HistGradientBoostingRegressor(max_iter=36,max_depth=2,random_state=17,early_stopping=False))]:
   save(name,m.fit(X,y).predict(Q))
 for name in ['mlp','residual']:
  preds=[]
  for seed in [17,43,101]:
   torch.manual_seed(seed)
   model=nn.Sequential(nn.Linear(X.shape[1],64),nn.SiLU(),*( [Residual(),Residual()] if name=='residual' else [nn.Linear(64,64),nn.SiLU()]),nn.Linear(64,1),nn.Sigmoid() if flare else nn.Identity(),nn.Flatten(0))
   opt=torch.optim.AdamW(model.parameters(),lr=.002)
   best=np.inf
   for epoch in range(1,13):
    for j in torch.randperm(len(X)).split(128):
     loss=(model(X[j])-Y[j]).square().mean()
     opt.zero_grad();loss.backward();opt.step()
    if epoch in (2,6,12):
     with torch.no_grad():
      err=np.abs(model(V).numpy()-z)
      val=np.mean(err**2 if flare else err)
      if val<best:best=val;pred=model(Q).numpy();pick=epoch
   print(k,name,seed,pick,best)
   preds.append(pred)
  save(name,np.mean(preds,axis=0))
print('complete')
