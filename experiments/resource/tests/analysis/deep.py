import sys;sys.path.insert(0,'prev');from prep import *
import torch as t
from torch import nn
t.set_num_threads(3)
def train(s,typ,seed):
 t.manual_seed(seed)
 a,v,b=s.train,s.val,s.test
 mu=np.nanmean(a.x,0);sd=np.nanstd(a.x,0)
 def features(q):
  x=np.c_[np.nan_to_num((q.x-mu)/np.maximum(sd,.0001)),np.isfinite(q.x)]
  return t.Tensor(x.reshape(len(x),2,24,-1).transpose(0,2,1,3).reshape(len(x),24,-1)[:,::-1].copy())
 X,V,B=map(features,[a,v,b])
 m=a.y.mean();d=a.y.std()
 y=t.Tensor((a.y-m)/d);z=t.Tensor((v.y-m)/d)
 def weights(q):return t.Tensor(q.weight/q.weight.mean())
 w,g=map(weights,[a,v])
 c=X.shape[2]
 class Net(nn.Module):
  def __init__(self):
   super().__init__()
   self.proj=nn.Linear(24 if typ=='channel' else c*4,32)
   n=c if typ=='channel' else 6
   self.pos=nn.Parameter(t.randn(n,32)*.02)
   self.block=nn.TransformerEncoderLayer(32,4,64,.1,'gelu',batch_first=True)
   self.head=nn.Linear(32*n,1)
  def forward(self,x):
   h=x.transpose(1,2) if typ=='channel' else x.reshape(len(x),6,-1)
   return self.head(self.block(self.proj(h)+self.pos).flatten(1)).flatten()
 net=Net();opt=t.optim.AdamW(net.parameters(),lr=.002)
 best=np.inf
 for epoch in range(12 if len(X)>5000 else 40):
  net.train()
  for j in t.randperm(len(X)).split(512 if len(X)>5000 else 64):
   loss=((net(X[j])-y[j]).square()*w[j]).mean()
   opt.zero_grad();loss.backward();opt.step()
  net.eval()
  with t.no_grad():
   score=((net(V)-z).square()*g).mean().item()
   if score<best:
    best=score;pred=t.cat([net(u) for u in B.split(512)]).numpy()*d+m;idx=epoch
 print(s.fold,typ,seed,idx,best)
 return pred
rows=[]
for k in ['D1','D3','D2']:
 ds=load_dataset(k,fit/'local'/k);parts=list(ds.splits())
 P={'classic':np.load('prev/'+k+'.npz')['ridge'].reshape(1,-1)}
 for typ in ['patch','channel']:
  P[typ]=np.stack([np.concatenate([train(s,typ,i) for s in parts]) for i in (17,43,101)])
 np.savez(k+'deep.npz',**P)
 for panel,r in panels(k,ds,parts).items():
  rows.extend(dict(task=k,panel=panel,**u) for u in aggregate(k,r,P))
 save('deep.csv',rows)
