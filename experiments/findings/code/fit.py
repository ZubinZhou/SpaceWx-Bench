import torch, numpy as np, csv, json, hashlib, copy, sys, time
from torch import nn
from pathlib import Path
torch.set_num_threads(2)
torch.use_deterministic_algorithms(True)
F=Path('../models')
def sha(f):return hashlib.sha256(f.read_bytes()).hexdigest()
class Forecast(nn.Module):
 def __init__(self,name,n):
  super().__init__();self.name=name
  if name=='DLinear':
   self.s,self.t=nn.Linear(24,1),nn.Linear(24,1)
   for a in (self.s,self.t):nn.init.constant_(a.weight,1/24);nn.init.zeros_(a.bias)
  elif name=='LSTM':
   self.r=nn.LSTM(n*2,32,batch_first=True);self.out=nn.Linear(32,1)
  else:
   patch=name=='PatchTST'
   self.embed=nn.Linear(6 if patch else 24,32)
   if patch:self.pos=nn.Parameter(.02*torch.randn(1,8,32))
   self.net=nn.Sequential(*[nn.TransformerEncoderLayer(32,4,64,.1,'gelu',batch_first=True) for _ in range(2)])
   self.out=nn.Linear(256 if patch else 32,1)
 def forward(self,a):
  x,m=a.chunk(2,-1);z=x[:,:,0]
  if self.name=='DLinear':
   trend=nn.functional.avg_pool1d(nn.functional.pad(z[:,None],(3,3),'replicate'),7,1)[:,0]
   return (self.t(trend)+self.s(z-trend)).flatten()
  if self.name=='LSTM':return self.out(self.r(a)[0][:,-1]).flatten()
  mu=x.mean(1,keepdim=True);sd=(x.var(1,keepdim=True,unbiased=False)+1e-5).sqrt()
  u=(x-mu)/sd
  if self.name=='PatchTST':
   patches=nn.functional.pad(u[:,:,0].unsqueeze(1),(0,3),'replicate')[:,0].unfold(1,6,3)
   h=self.net(self.embed(patches)+self.pos).flatten(1)
  else:
   h=self.net(self.embed(torch.cat([u,m],-1).transpose(1,2)))[:,0]
  return self.out(h).flatten()*sd[:,0,0]+mu[:,0,0]
def inputs(d,t):
 def shape(x):
  z=x.reshape(len(x),24,-1)
  if t=='LSTM':
   v,n,bz=z[:,:,1],z[:,:,2],z[:,:,3]
   z=np.concatenate([z,(v*np.maximum(0,-bz))[...,None],(n*v*v)[...,None]],axis=2)
  return z
 a=shape(d['x'])
 mu=np.nanmean(a,axis=(0,1));sd=np.maximum(1.e-6,np.nanstd(a,axis=(0,1)))
 def tensor(k):
  b=shape(d[k]);m=~np.isfinite(b)
  return torch.tensor(np.concatenate([np.where(m,0,(b-mu)/sd),m],axis=2),dtype=torch.float)
 return tensor('x'),tensor('V'),tensor('T'),mu[0],sd[0]
def fit(name,task,seed,path,prefix):
 tick=time.monotonic()
 d=np.load(path);torch.manual_seed(seed)
 assert d['columns'][0].endswith('lag25') and d['columns'][-1].endswith('lag2')
 x,v,t,mu,sd=inputs(d,name)
 y=torch.tensor((d['y']-mu)/sd,dtype=torch.float);w=torch.tensor(d['w']*len(y),dtype=torch.float)
 Y,W=d['Y'],d['W']
 net=Forecast(name,x.shape[2]//2)
 opt=torch.optim.AdamW(net.parameters(),lr=.003 if name in ['DLinear','LSTM'] else .001,weight_decay=.01)
 best=np.inf;log=[]
 @torch.no_grad()
 def predict(A):
  net.eval()
  return np.concatenate([net(b).numpy().astype('f8') for b in A.split(512)])*sd+mu
 epochs=[4,8,12] if task=='D2' else [10,20,40]
 for epoch in range(1,max(epochs)+1):
  net.train()
  for i in torch.randperm(len(y)).split(512 if task=='D2' else 64):
   loss=((net(x[i])-y[i]).square()*w[i]).mean()
   opt.zero_grad();loss.backward();torch.nn.utils.clip_grad_norm_(net.parameters(),1.,error_if_nonfinite=True);opt.step()
  if epoch in epochs:
   score=W@((predict(v)-Y)**2);assert np.isfinite(score);log.append([epoch,score])
   if score<best:best=score;state=copy.deepcopy(net.state_dict());pick=epoch
 net.load_state_dict(state);z=predict(t)
 assert np.all(np.isfinite(z))
 np.savez(prefix.with_suffix('.npz'),pred=z,**{k:v.numpy() for k,v in state.items()})
 info=dict(model=name,seed=seed,source=sha(path),pack=sha(prefix.with_suffix('.npz')),pick=pick,validation=log,params=sum(a.numel() for a in net.parameters()),seconds=round(time.monotonic()-tick,2))
 prefix.with_suffix('.json').write_text(json.dumps(info));print(prefix,pick,info['seconds'],flush=True)
if __name__=='__main__':
 Path('runs').mkdir(exist_ok=True)
 for name in sys.argv[1:]:
  for row in csv.DictReader(open(F/'splits.csv')):
   k=row['task'];p=row['prefix']
   if k not in ['D1','D2','D3'] or (name=='LSTM' and k!='D2'):continue
   for seed in (17,43):
    base=Path('runs')/f'{p}_{name}_{seed}'
    if not base.with_suffix('.json').exists():fit(name,k,seed,F/'private'/(p+'.npz'),base)
